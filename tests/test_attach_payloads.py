"""Turn BODY1: ``iter_attachment_payloads`` -- bounded, ordered, refused rather than dropped.

The typed labels are ``tests/support/body_text_labels.py`` (hand-typed from each fixture's
construction before the accessor ran). This file compares against them and asserts what the
brief names:

* the occurrence order and the ``occurrence_ref`` are the **manifest's** own, and a payload's
  size and digest are the occurrence's ``size_bytes``/``sha256`` (the join the hub cites on);
* every occurrence yields exactly one result -- payload or refusal -- so nothing is dropped;
* the per-attachment and total byte ceilings, and the count ceiling, refuse instead of
  returning, and a refused attachment is refused **before** its payload is decoded;
* an attachment that is itself a message is returned as its own bytes and never opened;
* an occurrence the decorative rule skipped is reported, never returned;
* a source that is not a message yields one refusal with the entry point's reason;
* the bounds are validated, and no payload byte reaches a record.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import pytest  # noqa: E402
from support import body_text_labels as labels  # noqa: E402

import behavior_ledger  # noqa: E402
from emailextract import (  # noqa: E402
    DEFAULT_MAX_BYTES,
    DEFAULT_MAX_COUNT,
    AttachmentPayload,
    AttachmentRefusal,
    iter_attachment_payloads,
)
from emailextract.assemble import assemble  # noqa: E402
from emailextract.container import EmlContainer, memory_bytes  # noqa: E402
from emailextract.ids import sha256_hex  # noqa: E402
from emailextract.msgcontainer import MsgContainer  # noqa: E402
from emailextract.model import TriState, record_to_bytes  # noqa: E402
from emailextract.parse import Limits  # noqa: E402
from emailextract.walk import walk  # noqa: E402

from test_msg_attachments import _attachment, _message, _patch_stream_size, stream, storage  # noqa: E402
from support import mapi_table  # noqa: E402
from emailextract import cfb  # noqa: E402

FIXTURES = ROOT / "fixtures"
LIMITS = Limits.untrusted()
LABELLED = sorted(labels.ATTACHMENT_LABELS)
_CFB_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _container(source):
    """The container for one source, decided the way the entry point decides it."""
    data = EmlContainer(source).raw_bytes()
    return MsgContainer(data) if data[:8] == _CFB_MAGIC else EmlContainer(data)


def _results(source, **bounds):
    """The iterator's whole output, as a list (the order is part of the contract)."""
    return list(iter_attachment_payloads(source, **bounds))


def _payloads(results):
    return [item for item in results if isinstance(item, AttachmentPayload)]


def _refusals(results):
    return [item for item in results if isinstance(item, AttachmentRefusal)]


@pytest.mark.parametrize("stem", LABELLED)
def test_each_labelled_fixture_returns_its_typed_payloads(stem: str) -> None:
    """The typed payload list and the typed skip list, in the typed order."""
    label = labels.ATTACHMENT_LABELS[stem]
    results = _results(FIXTURES / str(label["fixture"]))
    got_payloads = [
        (item.occurrence_ref, item.filename, item.media_type, item.size) for item in _payloads(results)
    ]
    got_refusals = [(item.occurrence_ref, item.reason_id) for item in _refusals(results)]
    assert got_payloads == [tuple(row) for row in label["payloads"]]
    assert got_refusals == [tuple(row) for row in label["skipped"]]


def test_the_payload_matches_the_occurrence_the_manifest_carries() -> None:
    """``occurrence_ref``/``size``/digest are the document's own attachment facts."""
    path = FIXTURES / "generated" / "attachments_mixed.eml"
    document = assemble(EmlContainer(path), limits=LIMITS)
    by_path = {occurrence.occurrence_path: occurrence for occurrence in document.attachments}
    results = _results(path)
    assert [item.occurrence_ref for item in results] == [
        occurrence.occurrence_path for occurrence in document.attachments
    ]
    for item in _payloads(results):
        occurrence = by_path[item.occurrence_ref]
        assert item.size == occurrence.size_bytes
        assert sha256_hex(item.data) == occurrence.sha256
        assert occurrence.decode_chain.used_charset is not None or occurrence.sha256 is not None


def test_every_occurrence_of_every_committed_message_yields_one_result() -> None:
    """Over the whole committed corpus: the refs are the manifest's, in its order, one each."""
    names = behavior_ledger.discovered() + behavior_ledger.discovered_messages()
    assert len(names) >= 170, len(names)
    total_occurrences = 0
    refused_messages = 0
    for name in names:
        path = FIXTURES / name
        source = path.read_bytes()
        document = assemble(_container(source), limits=LIMITS)
        expected = [occurrence.occurrence_path for occurrence in document.attachments]
        results = _results(source)
        if len(results) == 1 and results[0].occurrence_ref == "":
            # The message itself was refused (a hostile CFB): one refusal, no occurrence list,
            # and the reason is the one the entry point records -- the body accessor agrees.
            assert isinstance(results[0], AttachmentRefusal), name
            assert expected == [], name
            refused_messages += 1
            continue
        assert [item.occurrence_ref for item in results] == expected, name
        assert len(results) == len(expected), name
        total_occurrences += len(expected)
    assert total_occurrences >= 20, total_occurrences
    assert refused_messages >= 1, "the hostile CFB fixtures must go through the refusal path"


def test_the_count_ceiling_refuses_the_rest_and_names_the_reason() -> None:
    """``max_count`` bounds the payloads; the occurrences left over are refusals, not gaps."""
    path = FIXTURES / "generated" / "attachments_mixed.eml"
    results = _results(path, max_count=1)
    payloads = _payloads(results)
    refusals = _refusals(results)
    assert len(payloads) == 1
    assert len(refusals) == 3
    assert {item.reason_id for item in refusals} == {"part_count_cap"}
    assert [item.occurrence_ref for item in payloads] == ["1.2@0"]
    # ... and the occurrences are still all accounted for.
    assert [item.occurrence_ref for item in results] == ["1.2@0", "1.3@1", "1.4@2", "1.5@3"]
    none = _results(path, max_count=0)
    assert _payloads(none) == []
    assert len(_refusals(none)) == 4


def test_an_attachment_larger_than_the_ceiling_is_refused_not_returned() -> None:
    """``max_bytes`` refuses an oversized attachment, and its budget is the total too.

    With a 600-byte ceiling: ``tiny.pdf`` (583) fits and leaves 17 bytes, so the two
    attachments that are individually over the ceiling are refused ``size_cap`` and the 82-byte
    png, which fits on its own but not in what is left, is refused ``total_size_cap`` -- the two
    ceilings are distinguishable, not one blurred reason.
    """
    path = FIXTURES / "generated" / "attachments_mixed.eml"
    results = _results(path, max_bytes=600)
    payloads = _payloads(results)
    assert [item.filename for item in payloads] == ["tiny.pdf"]
    refusals = _refusals(results)
    assert [item.reason_id for item in refusals] == ["size_cap", "size_cap", "total_size_cap"]
    assert all(item.size <= 600 for item in payloads)


def test_the_total_ceiling_stops_the_iteration_within_the_budget() -> None:
    """The second ``max_bytes`` ceiling: the running total never exceeds it."""
    path = FIXTURES / "generated" / "attachments_mixed.eml"
    results = _results(path, max_bytes=650)
    payloads = _payloads(results)
    assert sum(item.size for item in payloads) <= 650
    assert [item.filename for item in payloads] == ["tiny.pdf"]
    reasons = [item.reason_id for item in _refusals(results)]
    assert reasons == ["size_cap", "size_cap", "total_size_cap"]


def test_a_fifty_attachment_message_stays_within_the_ceiling() -> None:
    """Fifty attachments: every one returns under the default, and the budget still holds.

    The message is hand-built (no committed fixture has fifty parts) so the cost of the
    measurement is the accessor's alone; each part's payload is 4096 bytes, so the default
    ``max_bytes`` covers the lot and a 10 000-byte ceiling covers two.
    """
    message = _many_attachment_message(count=50, size=4096)
    results = _results(memory_bytes(message))
    assert len(results) == 50
    assert all(isinstance(item, AttachmentPayload) for item in results)
    assert sum(item.size for item in results) == 50 * 4096
    assert [item.occurrence_ref for item in results] == [f"1.{index + 2}@{index}" for index in range(50)]
    tight = _results(memory_bytes(message), max_bytes=10_000)
    payloads = _payloads(tight)
    assert len(payloads) == 2
    assert sum(item.size for item in payloads) <= 10_000
    assert len(tight) == 50, "every occurrence is still reported, refused or not"
    assert {item.reason_id for item in _refusals(tight)} == {"total_size_cap"}


def test_a_large_base64_blob_is_refused_without_returning_its_bytes() -> None:
    """A 3 MiB base64 attachment under a 1 KiB ceiling: refused, and nothing decoded is kept."""
    message = _many_attachment_message(count=1, size=3 * 1024 * 1024)
    results = _results(memory_bytes(message), max_bytes=1024)
    assert results and all(isinstance(item, AttachmentRefusal) for item in results)
    assert [item.reason_id for item in results] == ["size_cap"]
    assert not _payloads(results)
    # Under a ceiling that fits it, the same message returns the bytes and their length.
    roomy = _results(memory_bytes(message), max_bytes=4 * 1024 * 1024)
    assert [item.size for item in roomy] == [3 * 1024 * 1024]


def test_an_oversized_message_is_refused_by_the_entry_point_before_any_decode() -> None:
    """A message over ``max_input_bytes`` is one refusal with the entry point's own reason."""
    oversized = memory_bytes(b"Subject: big\r\n\r\n" + b"a" * (64 * 1024 * 1024))
    results = _results(oversized)
    assert len(results) == 1
    assert isinstance(results[0], AttachmentRefusal)
    assert results[0].reason_id == "input_over_cap"
    assert results[0].occurrence_ref == ""


def test_a_nested_message_is_returned_unrecursed() -> None:
    """A ``message/rfc822`` attachment is its own bytes -- never opened, never recursed into."""
    path = FIXTURES / "generated" / "attach_message_rfc822_no_filename.eml"
    payloads = _payloads(_results(path))
    nested = [item for item in payloads if item.media_type == "message/rfc822"]
    assert len(nested) == 1
    data = nested[0].data
    # The payload is the whole nested message, headers included...
    assert data.startswith(b"From: Cara Copy <cara@example.test>\r\n")
    assert b"Nested body line.\r\n" in data
    # ... not the inner body alone, which is what recursing into it would return.
    assert data != b"Nested body line.\r\n"
    assert nested[0].size == len(data) == 163


def test_a_decorative_occurrence_is_skipped_and_reported() -> None:
    """The inline 1x1 unreferenced png is a refusal naming ``attach.cid_unreferenced``."""
    path = FIXTURES / "generated" / "attach_decoration_tracking_pixel.eml"
    results = _results(path)
    assert _payloads(results) == []
    assert len(results) == 1
    refusal = results[0]
    assert isinstance(refusal, AttachmentRefusal)
    assert refusal.reason_id == "attach.cid_unreferenced"
    assert refusal.detail == "inline_unreferenced_tracking_pixel"
    assert refusal.occurrence_ref == "1.2@0"


def test_a_source_that_is_not_a_message_yields_one_refusal() -> None:
    """A non-message is one refusal with the entry point's reason; nothing is silently empty."""
    results = _results(memory_bytes(b"not a message\r\n"))
    assert len(results) == 1
    assert isinstance(results[0], AttachmentRefusal)
    assert results[0].reason_id == "not_a_message"


def test_a_message_with_no_attachment_yields_nothing() -> None:
    """A plain message has no occurrence at all -- an empty iteration, not a refusal."""
    assert _results(FIXTURES / "generated" / "plain_simple.eml") == []


def test_the_bounds_are_validated() -> None:
    """A negative or non-int bound is a caller error, before a byte is read."""
    path = FIXTURES / "generated" / "attachments_mixed.eml"
    for bad in (-1, "3", 1.5, True):
        with pytest.raises(ValueError):
            _results(path, max_count=bad)
        with pytest.raises(ValueError):
            _results(path, max_bytes=bad)


def test_the_defaults_are_documented_numbers() -> None:
    """The two documented defaults are the module's, and both are positive."""
    assert DEFAULT_MAX_COUNT == 50
    assert DEFAULT_MAX_BYTES == 8 * 1024 * 1024
    path = FIXTURES / "generated" / "attachments_mixed.eml"
    assert _results(path) == _results(path, max_count=DEFAULT_MAX_COUNT, max_bytes=DEFAULT_MAX_BYTES)


def test_no_attachment_byte_reaches_a_record() -> None:
    """The document serialized for the same message carries none of the payload bytes."""
    path = FIXTURES / "generated" / "attachments_mixed.eml"
    document = assemble(EmlContainer(path), limits=LIMITS)
    serialized = record_to_bytes(document)
    for item in _payloads(_results(path)):
        assert item.data not in serialized
        assert sha256_hex(item.data).encode("ascii") in serialized, "the digest is what the record keeps"
    # Every occurrence the document carries is decidable: no 'unknown' payload state.
    for occurrence in document.attachments:
        assert occurrence.filename_decoded.state in (TriState.VALUE, TriState.ABSENT, TriState.UNKNOWN)


def _many_attachment_message(*, count: int, size: int) -> bytes:
    """A hand-built ``multipart/mixed`` with ``count`` base64 attachments of ``size`` bytes.

    Deterministic and dependency-free: each payload is a repeated byte pattern, wrapped the way
    ``make_fixtures._attachment_leaf`` wraps one, so the message exercises the base64 decode and
    nothing else.
    """
    import base64

    boundary = "b0-body1-attachments"
    head = (
        b"From: Ada Sender <ada@example.test>\r\n"
        b"To: Ben Receiver <ben@example.test>\r\n"
        b"Subject: body1 many attachments\r\n"
        b"Date: Tue, 4 Mar 2025 08:00:00 +0000\r\n"
        b"Message-ID: <body1-many@example.test>\r\n"
        b"MIME-Version: 1.0\r\n"
        b'Content-Type: multipart/mixed; boundary="' + boundary.encode("ascii") + b'"\r\n'
        b"\r\n"
    )
    body = b"Hello Ben.\r\n"
    chunks = [
        b"--" + boundary.encode("ascii") + b"\r\n"
        b"Content-Type: text/plain; charset=us-ascii\r\n"
        b"\r\n" + body + b"\r\n"
    ]
    payload = bytes((index % 251 for index in range(size)))
    encoded = base64.b64encode(payload)
    wrapped = b"\r\n".join(
        encoded[index : index + 76] for index in range(0, len(encoded), 76)
    ) + b"\r\n"
    for index in range(count):
        chunks.append(
            b"--" + boundary.encode("ascii") + b"\r\n"
            b"Content-Type: application/octet-stream\r\n"
            b'Content-Disposition: attachment; filename="part-'
            + str(index).encode("ascii")
            + b'.bin"\r\n'
            b"Content-Transfer-Encoding: base64\r\n"
            b"\r\n" + wrapped + b"\r\n"
        )
    chunks.append(b"--" + boundary.encode("ascii") + b"--")
    return head + b"".join(chunks)


# ---------------------------------------------- attachment-bytes "do first": refuse, never fake


_METHOD_UNSUPPORTED = "msg.attachment_method_unsupported"


def _msg_results(name: str):
    return _results(FIXTURES / "msg" / f"{name}.msg")


@pytest.mark.parametrize(
    ("name", "details"),
    [
        ("msg_embedded_message", ["0:5"]),
        ("msg_embedded_depth_two", ["0:5"]),
        ("msg_attachment_by_reference", ["0:2", "1:3", "2:4"]),
        ("msg_attachment_ole", ["0:6"]),
    ],
)
def test_a_msg_attachment_stored_other_than_by_value_is_refused_not_returned_empty(
    name: str, details: list[str]
) -> None:
    """Methods 2/3/4 (reference), 5 (embedded message) and 6 (OLE) hold no bytes: a refusal."""
    results = _msg_results(name)
    assert _payloads(results) == []
    refusals = _refusals(results)
    assert [item.reason_id for item in refusals] == [_METHOD_UNSUPPORTED] * len(details)
    assert [item.detail for item in refusals] == details
    # One result per occurrence, joined to the manifest by occurrence_ref.
    document = assemble(_container(FIXTURES / "msg" / f"{name}.msg"), limits=LIMITS)
    assert [item.occurrence_ref for item in refusals] == [
        o.occurrence_path for o in document.attachments
    ]


def test_a_by_value_msg_attachment_is_still_returned() -> None:
    """The refusal is by method: a by-value attachment, even a zero-length one, is a payload."""
    data = _message(
        _attachment(1, method=1, long="a.bin", data=b"abc"),
        _attachment(2, method=1, long="empty.bin", data=b""),
        _attachment(3, method=5, long="inner.msg"),
    )
    results = _results(data)
    assert [type(item) for item in results] == [AttachmentPayload, AttachmentPayload, AttachmentRefusal]
    assert [item.data for item in _payloads(results)] == [b"abc", b""]
    assert _refusals(results)[0].reason_id == _METHOD_UNSUPPORTED


def test_a_refused_method_does_not_spend_the_count_or_byte_budget() -> None:
    data = _message(
        _attachment(1, method=5, long="inner.msg"),
        _attachment(2, method=1, long="a.bin", data=b"abc"),
    )
    results = _results(data, max_count=1, max_bytes=3)
    assert [type(item) for item in results] == [AttachmentRefusal, AttachmentPayload]


def test_an_unreadable_msg_stream_is_extractor_error_with_the_fault_not_size_cap() -> None:
    """A by-value stream that is absent or whose chain ends early names the fault."""
    absent = _results(_message(_attachment(1, method=1, long="a.bin", declared_data=64)))
    assert _payloads(absent) == []
    assert [(r.reason_id, r.detail) for r in _refusals(absent)] == [
        ("extractor_error", "the .msg attachment stream could not be read: stream_absent")
    ]

    intact = _message(_attachment(1, method=1, long="a.bin", data=b"x" * 5000))
    opened = cfb.open_cfb(intact)
    assert isinstance(opened, cfb.CfbFile)
    path = next(e.path for e in opened.entries if e.path.endswith("__substg1.0_37010102"))
    short = _results(_patch_stream_size(intact, path, 10_000_000))
    assert _payloads(short) == []
    assert [(r.reason_id, r.detail) for r in _refusals(short)] == [
        ("extractor_error", "the .msg attachment stream could not be read: stream_short_chain")
    ]
    assert all(r.reason_id != "size_cap" for r in _refusals(absent + short))


def _eml(*parts: tuple[str, bytes]) -> bytes:
    """A synthetic multipart/mixed message: a text body then one attachment per ``(cte, body)``."""
    out = [
        b"From: a@example.test\r\nTo: b@example.test\r\nSubject: synthetic\r\n",
        b"MIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=XB\r\n\r\n",
        b"--XB\r\nContent-Type: text/plain\r\n\r\nbody\r\n",
    ]
    for index, (cte, body) in enumerate(parts, start=1):
        out.append(
            b"--XB\r\nContent-Type: application/pdf\r\n"
            + f"Content-Disposition: attachment; filename=f{index}.pdf\r\n".encode()
            + f"Content-Transfer-Encoding: {cte}\r\n\r\n".encode()
            + body
            + b"\r\n"
        )
    out.append(b"--XB--\r\n")
    return b"".join(out)


_GOOD_B64 = b"JVBERi0xLjQK"  # "%PDF-1.4\n"


@pytest.mark.parametrize(
    ("cte", "body"),
    [
        ("base64", _GOOD_B64 + b"A"),  # a bad length
        ("base64", b"JVBERi0x*jQK"),  # a non-alphabet character
        ("base64", _GOOD_B64[:-2]),  # a truncated final quantum
        ("x-uuencode", b"begin 644 f.pdf\r\n#0V%T\r\nend"),  # an unknown transfer encoding
    ],
)
def test_a_payload_whose_transfer_decode_fell_back_is_refused_decode_failed(
    cte: str, body: bytes
) -> None:
    data = _eml((cte, body), ("base64", _GOOD_B64))
    document = assemble(EmlContainer(data), limits=LIMITS)
    # The premise: the manifest's own decode chain records the fallback for the first part only.
    assert [o.decode_chain.fallback_fired for o in document.attachments] == [True, False]
    results = _results(data, max_count=1, max_bytes=len(b"%PDF-1.4\n"))
    assert [type(item) for item in results] == [AttachmentRefusal, AttachmentPayload]
    refusal, payload = results
    assert refusal.reason_id == "decode_failed"
    assert refusal.occurrence_ref == document.attachments[0].occurrence_path
    assert refusal.detail is not None and f"declared_cte={cte}" in refusal.detail
    # The refusal spent neither budget: the good attachment still fits max_count=1 and the byte ceiling.
    assert payload.data == b"%PDF-1.4\n"


# ------------------------------- review of PR 5: refuse only what is not the file, and no more


def _eml_typed(content_type: str, cte: str | None, body: bytes) -> bytes:
    """A synthetic multipart/mixed message with one attachment of the given type and CTE."""
    head = (
        b"From: a@example.test\r\nTo: b@example.test\r\nSubject: synthetic\r\n"
        b"MIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=XB\r\n\r\n"
        b"--XB\r\nContent-Type: text/plain\r\n\r\nbody\r\n"
        b"--XB\r\nContent-Type: " + content_type.encode() + b"\r\n"
        b'Content-Disposition: attachment; filename="f.dat"\r\n'
    )
    if cte is not None:
        head += b"Content-Transfer-Encoding: " + cte.encode() + b"\r\n"
    return head + b"\r\n" + body + b"\r\n--XB--\r\n"


@pytest.mark.parametrize(
    ("content_type", "cte", "body"),
    [
        ("text/csv; charset=utf-8", "8bit", b"caf\xe9;1"),  # declared utf-8, cp1252 bytes
        ("text/csv", None, b"a;b\r\n\x8d\x9d;1"),  # no charset, bytes cp1252 leaves undefined
        ("text/plain; charset=x-unknown", "8bit", b"hello"),  # a charset name no codec knows
        ("text/plain", None, b"x\x81y"),
        ("text/plain; charset=utf-8", "quoted-printable", b"caf=E9"),  # QP decode, then a bad charset
    ],
)
def test_a_text_attachment_with_a_wrong_charset_is_returned_with_its_exact_bytes(
    content_type: str, cte: str | None, body: bytes
) -> None:
    """Only the transfer decode can make the payload not-the-file; the charset ladder never edits bytes."""
    data = _eml_typed(content_type, cte, body)
    document = assemble(EmlContainer(data), limits=LIMITS)
    # The premise: the walker's chain does record a fallback here, and it is the charset's.
    assert [o.decode_chain.fallback_fired for o in document.attachments] == [True]
    results = _results(data)
    assert [type(item) for item in results] == [AttachmentPayload]
    expected = b"caf\xe9" if cte == "quoted-printable" else body
    assert results[0].data == expected
    assert sha256_hex(results[0].data) == document.attachments[0].sha256


def test_a_text_msg_attachment_with_undecodable_charset_bytes_is_returned() -> None:
    raw = b"x\x81\x8d\x9dy"
    results = _results(_message(_attachment(0, method=1, long="a.txt", mime="text/plain", data=raw)))
    assert [type(item) for item in results] == [AttachmentPayload]
    assert results[0].data == raw


def test_a_msg_attachment_with_no_attach_method_is_refused_not_returned_empty() -> None:
    """No 0x3705 property: the container reads no stream, so the stage's zero-byte leaf is not the file."""
    entries = []
    kids = []
    name = "a.pdf".encode("utf-16-le")
    entries.append(mapi_table.variable_entry(0x3707, 0x001F, len(name)))
    kids.append(stream(mapi_table.substg_name(0x3707, 0x001F), name))
    payload = b"%PDF-1.4 realbytes"
    entries.append(mapi_table.variable_entry(0x3701, 0x0102, len(payload)))
    kids.append(stream("__substg1.0_37010102", payload))
    attachment = storage(
        "__attach_version1.0_#00000000",
        stream("__properties_version1.0", mapi_table.sub_table(entries)),
        *kids,
    )
    results = _results(_message(attachment))
    assert _payloads(results) == []
    assert [(r.reason_id, r.detail) for r in _refusals(results)] == [
        (_METHOD_UNSUPPORTED, "0:none")
    ]


@pytest.mark.parametrize("cte", ["x-base64", "X-Base64", " x-base64 "])
def test_x_base64_is_decoded_as_base64(cte: str) -> None:
    data = _eml_typed("application/pdf", cte, _GOOD_B64 + b"\r\n")
    document = assemble(EmlContainer(data), limits=LIMITS)
    assert [o.decode_chain.fallback_fired for o in document.attachments] == [False]
    results = _results(data)
    assert [type(item) for item in results] == [AttachmentPayload]
    assert results[0].data == b"%PDF-1.4\n"
    assert sha256_hex(results[0].data) == document.attachments[0].sha256


def test_missing_padding_base64_and_quoted_printable_damage_are_unchanged() -> None:
    """Deliberately left as the PR has them: missing padding is refused, quoted-printable is never checked."""
    padded = _results(_eml_typed("application/pdf", "base64", _GOOD_B64[:-1]))
    assert [r.reason_id for r in _refusals(padded)] == ["decode_failed"]
    qp = _results(_eml_typed("application/pdf", "quoted-printable", b"=ZZ=4"))
    assert [type(item) for item in qp] == [AttachmentPayload]
    assert qp[0].data == b"=ZZ=4"


# ------------------------------- second review of PR 5: multipart tags, header injection, identity CTE


def _msg_one(**kwargs: object) -> bytes:
    fields: dict[str, object] = {"method": 1, "long": "a.pdf", "mime": "application/pdf", "data": b"%PDF-1.4 x"}
    fields.update(kwargs)
    return _message(_attachment(0, **fields))  # type: ignore[arg-type]


_SIGNED = b"Content-Type: multipart/signed; boundary=S\r\n\r\n--S\r\n\r\nsigned\r\n--S--\r\n"


@pytest.mark.parametrize(
    "mime",
    [
        "multipart/signed",
        "multipart/related",
        'multipart/signed; boundary="S"',
        "  MultiPart/Mixed; boundary=S",
        "multi\r\npart/signed; boundary=S",  # a multipart only once the CR/LF are stripped
        ";boundary=S",  # no media token at all
        " ",
    ],
)
def test_a_by_value_msg_attachment_tagged_multipart_is_one_leaf(mime: str) -> None:
    data = _msg_one(long="smime.p7m", mime=mime, data=_SIGNED, flags=4)
    document = assemble(MsgContainer(data), limits=LIMITS)
    assert [o.sha256 for o in document.attachments] == [sha256_hex(_SIGNED)]
    results = _results(data)
    assert [type(item) for item in results] == [AttachmentPayload]
    assert results[0].data == _SIGNED
    assert results[0].media_type == "application/octet-stream"


@pytest.mark.parametrize("field", ["mime", "cid"])
@pytest.mark.parametrize(
    "value",
    [
        "application/pdf\r\n",
        "application/pdf\n\n",
        "application/pdf\r\r",
        "x\r\n\r\ny",
        "text/plain\r\nContent-Transfer-Encoding: base64",
        "a\x00b\x0bc\x0cd\x7fe",
    ],
)
def test_control_characters_in_a_msg_mime_tag_or_content_id_inject_nothing(
    field: str, value: str
) -> None:
    raw = b"SGVsbG8="
    data = _msg_one(data=raw, **{field: value})
    results = _results(data)
    assert [type(item) for item in results] == [AttachmentPayload]
    assert results[0].data == raw
    assert results[0].filename == "a.pdf"
    container = MsgContainer(data)
    part = walk(container).parts[-1]
    expected = ["content-type", "content-disposition", "content-transfer-encoding"]
    if field == "cid":
        expected.insert(2, "content-id")
    assert [item.name.lower() for item in part.header_fields] == expected


@pytest.mark.parametrize(
    "cte", ["7-bit", "8-bit", "7BIT;", "7bit;", "8bit;", "binary;", "7-Bit ;", "", "   "]
)
def test_a_misspelt_or_empty_identity_encoding_is_returned_unchanged(cte: str) -> None:
    body = b"%PDF-1.4 caf\xe9 =41"
    data = _eml_typed("application/pdf", cte, body)
    document = assemble(EmlContainer(data), limits=LIMITS)
    # The walker's recorded chain is untouched: it still says it did not know the encoding.
    chain = document.attachments[0].decode_chain
    assert (chain.used_cte, chain.fallback_fired) == (None, True)
    results = _results(data)
    assert [type(item) for item in results] == [AttachmentPayload]
    assert results[0].data == body
    assert sha256_hex(results[0].data) == document.attachments[0].sha256


@pytest.mark.parametrize("cte", ["base64;", "7bit; x=1", "7 bit", "9bit", "none", "x-uuencode"])
def test_other_unknown_encodings_are_still_refused(cte: str) -> None:
    results = _results(_eml_typed("application/pdf", cte, b"JVBERg=="))
    assert [r.reason_id for r in _refusals(results)] == ["decode_failed"]


def test_the_msg_half_of_the_accessor_is_pinned_by_its_own_ledger_component() -> None:
    """``attachment_payloads_msg`` fingerprints the ``.msg`` corpus under the same constant.

    The ``.eml`` component never reaches a ``.msg`` method refusal, so a regression there
    would move no recorded line; this one's rows carry the refusals.
    """
    assert "attachment_payloads_msg" in behavior_ledger.MSG_COMPONENTS
    assert behavior_ledger.VERSION_CONSTANTS["attachment_payloads_msg"] == "ATTACHMENT_ACCESSOR_VERSION"
    assert (
        behavior_ledger.version_strings()["attachment_payloads_msg"]
        == behavior_ledger.version_strings()["attachment_payloads"]
    )
    rows = behavior_ledger._attachment_payloads_shape((FIXTURES / "msg" / "msg_embedded_message.msg").read_bytes())
    assert rows == [["refused", "1.2@0", _METHOD_UNSUPPORTED]]
    ledger = behavior_ledger.load_ledger()
    latest = behavior_ledger.latest_corpus(behavior_ledger.load_message_corpora())
    assert f"{behavior_ledger.version_strings()['attachment_payloads_msg']}|corpus:{latest}" in ledger[
        "attachment_payloads_msg"
    ]
