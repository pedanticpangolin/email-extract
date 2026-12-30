"""Hostile and awkward inputs: one test per fix (``docs/input-robustness-fixes.md``).

Every input is synthetic and built here. One test reads a clock, with a bound far from both
sides: the boundary search's cost is in C and no counter sees it.
"""

from __future__ import annotations

import os
import struct
import subprocess
import sys
import time
import tracemalloc
from dataclasses import replace
from pathlib import Path

import pytest

import emailextract as ee
from emailextract import attach, cfb, ingest, msgcontainer, walk
from emailextract.container import EmlContainer
from emailextract.evals import gates
from emailextract.msgcontainer import MsgContainer
from emailextract.parse import Limits
from emailextract.quote import text_rules
from emailextract.walk import iter_lines
from tests.support import legacy_walk
from tools.cfb_writer import build_cfb, storage, stream

LIMITS = Limits.untrusted()


def msg(*headers: bytes, body: bytes = b"hi\r\n") -> bytes:
    return b"\r\n".join((b"From: a@b.example",) + headers) + b"\r\n\r\n" + body


def doc(data: bytes, limits: Limits = LIMITS):
    return ee.assemble(EmlContainer(data), limits=limits)


def att_msg(disposition: bytes) -> bytes:
    body = (
        b"--B\r\n\r\nhello\r\n--B\r\nContent-Type: application/pdf\r\n"
        b"Content-Disposition: " + disposition + b"\r\n\r\ndata\r\n--B--\r\n"
    )
    return msg(b"Content-Type: multipart/mixed; boundary=B", body=body)


# ------------------------------------------------------------------ 1: surrogates, one row


@pytest.mark.parametrize(
    "header",
    [
        b"Subject: =?utf-7?q?+2AA-?=",
        b"Subject: =?raw_unicode_escape?q?=5Cudfff?=",
        b"Content-Type: application/pdf\r\nContent-Disposition: attachment; filename*=utf-7''+2AA-",
    ],
)
def test_a_surrogate_charset_does_not_stop_a_directory_ingest(header, tmp_path) -> None:
    source = tmp_path / "in"
    source.mkdir()
    (source / "0.eml").write_bytes(msg(header))
    (source / "1.eml").write_bytes(msg())
    manifest = ee.ingest_path(source, ee.document_store(tmp_path / "s"), limits=LIMITS)
    assert [row.outcome for row in manifest.rows] == ["written", "written"]


def test_one_file_that_cannot_be_stored_is_a_row_not_the_end_of_the_run(
    tmp_path, monkeypatch
) -> None:
    source = tmp_path / "in"
    source.mkdir()
    (source / "0.eml").write_bytes(msg(b"Subject: boom"))
    (source / "1.eml").write_bytes(msg())
    real = ingest.store_document

    def failing(container, store, *, limits):
        if b"boom" in container.raw_bytes():
            raise UnicodeEncodeError("utf-8", "\udfff", 0, 1, "surrogate")
        return real(container, store, limits=limits)

    monkeypatch.setattr(ingest, "store_document", failing)
    manifest = ee.ingest_path(source, ee.document_store(tmp_path / "s"), limits=LIMITS)
    assert [(row.outcome, row.reason_id) for row in manifest.rows] == [
        ("skipped", "extractor_error"),
        ("written", None),
    ]


def test_utf7_surrogate_body_text_is_encodable_and_keeps_the_bytes() -> None:
    text = ee.body_text(msg(b"Content-Type: text/plain; charset=utf-7", body=b"+2AA-\r\n")).text
    assert text.encode("utf-8") == b"+2AA-\r\n"


def test_ordinary_utf7_still_decodes() -> None:
    body = "caf\u00e9\r\n".encode("utf-7")
    assert ee.body_text(msg(b"Content-Type: text/plain; charset=utf-7", body=body)).text == (
        "caf\u00e9\r\n"
    )


# ------------------------------------------------------------------ 2: quote boundaries


@pytest.mark.parametrize("line", [b"-- \r\n", b"On x wrote:\r\n"])
def test_overlapping_quote_boundaries_are_capped_and_the_cap_is_recorded(line) -> None:
    document = doc(msg(body=line * 6000))
    assert document.status.status.value == "parsed"
    boundaries = document.quote_boundaries
    assert len(boundaries) <= text_rules.MAX_BOUNDARIES
    assert sum(len(b.prefix_depth) for b in boundaries) <= text_rules.MAX_BOUNDARY_LINES
    assert {c.cap_id for c in document.run_record.caps} & {"part_count_cap", "total_size_cap"}
    assert len(ee.body_text(msg(body=line * 6000)).text) == len(line) * 6000


def test_the_boundary_budget_is_one_per_message_not_per_part() -> None:
    part = b"--B\r\n\r\n" + b"-- \r\n" * 1500 + b"\r\n"
    document = doc(msg(b"Content-Type: multipart/mixed; boundary=B", body=part * 3 + b"--B--\r\n"))
    covered = sum(len(b.prefix_depth) for b in document.quote_boundaries)
    assert covered <= text_rules.MAX_BOUNDARY_LINES


# ------------------------------------------------------------------ 3: continuation index


def test_a_huge_continuation_index_allocates_nothing_like_it() -> None:
    data = msg(
        b"Content-Type: application/pdf",
        b"Content-Disposition: attachment; filename*0=a; filename*3000000=b",
    )
    tracemalloc.start()
    try:
        document = doc(data)
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 20 * 1024 * 1024
    assert document.status.status.value == "parsed"


# ------------------------------------------------------------------ 4: HTML text


@pytest.mark.parametrize(
    "html",
    [
        b"<p>Invoice.</p>" + b"<div>" * 17 + b"send to the NEW account" + b"</div>" * 17,
        b"<br>" * 1001 + b"send to the NEW account",
        b"<div>" * 600 + b"send to the NEW account" + b"</div>" * 600,
    ],
)
def test_deep_or_long_html_is_never_cut_from_the_text(html) -> None:
    body = ee.body_text(msg(b"Content-Type: text/html", body=html))
    assert "send to the NEW account" in body.text


def test_the_html_element_cap_keeps_the_text_and_is_recorded() -> None:
    limits = Limits(**{**LIMITS.__dict__, "max_parts": 2})  # 400 HTML elements
    data = msg(
        b"Content-Type: text/html",
        body=b"<br>" * 500 + b"<style>p{}</style><p>after the cap</p>",
    )
    document = doc(data, limits)
    assert [(c.cap_id, c.cap_value_bytes) for c in document.run_record.caps] == [
        ("part_count_cap", 400)
    ]
    from emailextract.htmltext import project

    projected = project(data.split(b"\r\n\r\n", 1)[1].decode(), max_depth=512, max_elements=400)
    assert projected.text == "after the cap"


def test_deep_html_quote_container_is_still_a_boundary() -> None:
    html = b"<div>" * 20 + b"<blockquote type=cite>old</blockquote>" + b"</div>" * 20
    document = doc(msg(b"Content-Type: text/html", body=html))
    assert [b.rule_id for b in document.quote_boundaries] == ["blockquote_type_cite"]


# ------------------------------------------------------------------ 5: line scanning


class _Counting(bytes):
    scanned = 0

    def find(self, sub, start=0, end=None):
        end = len(self) if end is None else end
        found = super().find(sub, start, end)
        _Counting.scanned += (end if found == -1 else found + 1) - start
        return found


@pytest.mark.parametrize("terminator", [b"\n", b"\r"])
def test_line_scanning_is_linear_with_one_kind_of_terminator(terminator) -> None:
    raw = _Counting(terminator * 4000)
    _Counting.scanned = 0
    assert sum(1 for _ in iter_lines(raw, 0, len(raw))) == 4000
    assert _Counting.scanned <= 2 * len(raw)


# ------------------------------------------------------------------ 6: .msg amplification

_PROPS = struct.pack("<IIIIII", 0, 0, 0, 0, 0, 0) + b"\0" * 8
_BY_VALUE = b"\0" * 8 + struct.pack("<HHIII", 3, 0x3705, 0, 1, 0)


def _many(count: int, size: int) -> bytes:
    return build_cfb(
        storage(
            "Root Entry",
            stream("__properties_version1.0", _PROPS),
            *[
                storage(
                    "__attach_version1.0_#%08X" % i,
                    stream("__properties_version1.0", _BY_VALUE),
                    stream("__substg1.0_37010102", b"A" * (size if i == 0 else 4096)),
                )
                for i in range(count)
            ],
        )
    )


def _shared(data: bytes) -> bytes:
    """Point every attachment stream at the largest one's start sector and size."""
    out = bytearray(data)
    name = "__substg1.0_37010102".encode("utf-16-le")
    offsets, found = [], out.find(name)
    while found != -1:
        if (found - 512) % 128 == 0:
            offsets.append(found)
        found = out.find(name, found + 2)
    big = max(offsets, key=lambda o: struct.unpack_from("<Q", out, o + 120)[0])
    for offset in offsets:
        out[offset + 116 : offset + 128] = out[big + 116 : big + 128]
    return bytes(out)


def test_streams_sharing_sectors_are_faulted_not_copied() -> None:
    data = _shared(_many(20, 1 << 20))
    container = MsgContainer(data)
    assert len(container.raw_bytes()) < 2 * len(data)
    document = ee.assemble(container, limits=LIMITS)
    assert document.status.status.value == "truncated"
    assert any(g.gap_id == "msg.stream_truncated" for g in container.container_gaps)
    results = list(ee.iter_attachment_payloads(data))
    assert len(results) == 20
    assert sum(1 for r in results if hasattr(r, "data")) == 1


def test_the_root_mini_stream_is_built_once(monkeypatch) -> None:
    calls = []
    real = cfb._root_mini_bytes

    def counting(*args):
        calls.append(1)
        return real(*args)

    monkeypatch.setattr(cfb, "_root_mini_bytes", counting)
    MsgContainer(_many(40, 100))
    assert len(calls) == 1


def test_attachments_past_the_cap_are_recorded(monkeypatch) -> None:
    monkeypatch.setattr(msgcontainer, "MAX_ATTACHMENTS", 2)
    container = MsgContainer(_many(5, 100))
    assert len(container.attachment_facts) == 2
    assert container.container_facts()["attachments_over_cap"] == "3"
    document = ee.assemble(container, limits=LIMITS)
    assert (document.status.status.value, document.status.reason) == ("skipped", "part_count_cap")


# ------------------------------------------------------------------ 7: charsets


@pytest.mark.parametrize("charset", [b"punycode", b"idna", b"unicode_escape"])
def test_a_codec_that_is_not_a_mail_charset_is_not_run(charset) -> None:
    data = msg(b"Content-Type: text/plain; charset=" + charset, body=b"bcher-kva\r\n")
    chain = doc(data).parts[0].decode_chain
    assert (chain.used_charset, chain.fallback_fired) == ("us-ascii", True)
    assert ee.body_text(data).text == "bcher-kva\r\n"


# ------------------------------------------------------------------ 8: filenames


@pytest.mark.parametrize(
    "disposition",
    [
        b'attachment; filename=""',
        b"attachment; filename*=utf-8''",
        b"attachment; filename*0=a; filename*2=b",
        b"attachment; filename*0=a; filename*0=b",
        b"attachment; filename*" + b"9" * 5000 + b"=b",
    ],
)
def test_an_odd_filename_does_not_fail_the_document(disposition) -> None:
    document = doc(att_msg(disposition))
    assert document.status.status.value == "parsed"
    assert len(document.parts) == 3
    assert len(document.attachments) == 1
    (payload,) = ee.iter_attachment_payloads(att_msg(disposition))
    assert payload.data == b"data"


# ------------------------------------------------------------------ 9: unterminated headers


def _transport(headers: str, name: str, payload: bytes) -> bytes:
    return build_cfb(
        storage(
            "Root Entry",
            stream("__properties_version1.0", _PROPS),
            stream("__substg1.0_007D001F", headers.encode("utf-16-le")),
            stream(name, payload),
        )
    )


@pytest.mark.parametrize(
    "name, payload, expected",
    [
        ("__substg1.0_10130102", b"<p>hello</p>", "hello"),
        ("__substg1.0_10130102", b"<p>caf\xe9</p>", "caf\u00e9"),
        ("__substg1.0_1000001F", "hello".encode("utf-16-le"), "hello"),
    ],
)
def test_unterminated_transport_headers_keep_the_body(name, payload, expected) -> None:
    data = _transport("Subject: hi", name, payload)
    assert ee.body_text(data).text == expected
    document = ee.assemble(MsgContainer(data), limits=LIMITS)
    assert document.status.status.value == "parsed"
    assert [h.name for h in document.headers] == ["Subject"]


# ------------------------------------------------------ 8: one attachment's failure is its own


def two_attachments() -> bytes:
    part = (
        b"--B\r\nContent-Type: application/pdf\r\n"
        b"Content-Disposition: attachment; filename=%s\r\n\r\ndata\r\n"
    )
    body = b"--B\r\n\r\nhello\r\n" + part % b"bad.pdf" + part % b"good.pdf" + b"--B--\r\n"
    return msg(b"Content-Type: multipart/mixed; boundary=B", body=body)


@pytest.mark.parametrize("step", ["_filename", "_magic_verdict", "_occurrence"])
def test_a_failing_attachment_does_not_fail_the_message_or_its_neighbours(
    step, monkeypatch
) -> None:
    real = getattr(attach, step)
    calls = []

    def failing(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:  # the first attachment only
            raise ValueError("boom")
        return real(*args, **kwargs)

    data = two_attachments()
    monkeypatch.setattr(attach, step, failing)
    document = doc(data)
    assert document.status.status.value == "parsed"
    assert [(p.status.status.value, p.status.reason) for p in document.parts if p.role == "attachment"] == [
        ("failed", "extractor_error"),
        ("parsed", None),
    ]
    assert len(document.attachments) == 2

    calls.clear()
    first, second = ee.iter_attachment_payloads(data)
    assert (first.occurrence_ref, first.reason_id) == ("1.2@0", "extractor_error")
    assert (second.filename, second.data) == ("good.pdf", b"data")


# ------------------------------------------------------------ 10: file-system oddities


def ingest_rows(source, tmp_path, limits: Limits = LIMITS):
    manifest = ee.ingest_path(source, ee.document_store(tmp_path / "s"), limits=limits)
    return [(row.path, row.outcome, row.reason_id) for row in manifest.rows]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot create these names")
def test_a_name_a_row_cannot_hold_is_skipped_and_the_run_goes_on(tmp_path) -> None:
    source = tmp_path / "in"
    source.mkdir()
    (source / "a\\b.eml").write_bytes(msg())
    (source / "z.eml").write_bytes(msg())
    assert ingest_rows(source, tmp_path) == [
        ("a%5Cb.eml", "skipped", "file_unreadable"),
        ("z.eml", "written", None),
    ]


@pytest.mark.skipif(sys.platform in ("win32", "darwin"), reason="needs byte file names")
def test_a_name_that_is_not_utf8_is_skipped_and_the_run_goes_on(tmp_path) -> None:
    source = tmp_path / "in"
    source.mkdir()
    with open(os.fsencode(source) + b"/caf\xe9.eml", "wb") as handle:
        handle.write(msg())
    (source / "z.eml").write_bytes(msg())
    assert ingest_rows(source, tmp_path) == [
        ("caf%E9.eml", "skipped", "file_unreadable"),
        ("z.eml", "written", None),
    ]


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs a FIFO")
def test_a_fifo_is_skipped_and_never_opened_for_reading(tmp_path) -> None:
    source = tmp_path / "in"
    source.mkdir()
    os.mkfifo(source / "a.eml")
    (source / "z.eml").write_bytes(msg())
    # In a child process: without the fix the read blocks for ever.
    code = (
        "import sys, emailextract as ee\n"
        "from emailextract.parse import Limits\n"
        "m = ee.ingest_path(sys.argv[1], ee.document_store(sys.argv[2]), limits=Limits.untrusted())\n"
        "print([(r.path, r.reason_id) for r in m.rows])\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code, str(source), str(tmp_path / "s")],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.stdout.strip() == "[('a.eml', 'file_unreadable'), ('z.eml', None)]", done.stderr


@pytest.mark.skipif(not os.path.exists("/dev/null"), reason="needs a device file")
def test_a_link_to_a_device_is_skipped(tmp_path) -> None:
    # /dev/null stands for /dev/zero: the same kind of file, without the endless read.
    source = tmp_path / "in"
    source.mkdir()
    (source / "a.eml").symlink_to("/dev/null")
    assert ingest_rows(source, tmp_path) == [("a.eml", "skipped", "file_unreadable")]


def test_a_file_longer_than_its_stated_size_is_read_only_to_the_cap(tmp_path) -> None:
    path = tmp_path / "a.eml"
    path.write_bytes(b"x" * 5000)
    assert len(ingest._read_regular(path, 100)) == 101


@pytest.mark.skipif(not hasattr(os, "symlink") or sys.platform == "win32", reason="needs symlinks")
def test_a_symlink_loop_is_a_row_not_the_end_of_the_run(tmp_path) -> None:
    source = tmp_path / "in"
    source.mkdir()
    (source / "a.eml").symlink_to("a.eml")
    (source / "z.eml").write_bytes(msg())
    assert ingest_rows(source, tmp_path) == [
        ("a.eml", "skipped", "file_unreadable"),
        ("z.eml", "written", None),
    ]


# ------------------------------------------------------------ 11: memory per line


def test_a_multipart_of_empty_lines_does_not_cost_hundreds_of_times_its_size() -> None:
    data = msg(
        b"Content-Type: multipart/mixed; boundary=B",
        body=b"--B\r\n\r\n" + b"\r\n" * 100_000 + b"--B--\r\n",
    )
    tracemalloc.start()
    try:
        document = doc(data)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert document.status.status.value == "parsed"
    assert peak < 60 * len(data), peak  # about 40 times now; over 140 before


def test_the_line_table_reads_like_the_lines_it_replaced() -> None:
    table = text_rules.LineTable("> a\r\n\r\n")
    table.append(0, 3, 5, 1)
    table.append(5, 5, 7, 0)
    assert len(table) == 2
    assert [(line.index, line.text, line.depth, line.blank) for line in table] == [
        (0, "> a", 1, False),
        (1, "", 0, True),
    ]
    assert table[-1] == table[1] and table[0:2] == (table[0], table[1])
    with pytest.raises(IndexError):
        table[2]


# ------------------------------------------------------------ 12: lone surrogates


def test_body_text_is_encodable_whatever_the_projection_returns(monkeypatch) -> None:
    assemble = sys.modules["emailextract.assemble"]  # the root name is the function
    real = assemble.display_text

    def surrogate(raw, result):
        return {path: "a\udc80b" for path in real(raw, result)}

    monkeypatch.setattr(assemble, "display_text", surrogate)
    data = msg(b"Content-Type: text/plain")
    assert ee.body_text(data).text == "a\ufffdb"
    assert doc(data).status.status.value == "parsed"


# ------------------------------------------------------------ 13: attachment filenames


@pytest.mark.parametrize(
    "name, expected",
    [
        ("report.pdf", "report.pdf"),
        ("r\u00e9sum\u00e9 (1).pdf", "r\u00e9sum\u00e9 (1).pdf"),
        ("../../etc/passwd", "passwd"),
        ("/etc/cron.d/x", "x"),
        ("C:\\Windows\\win.ini", "win.ini"),
        ("a\x00.txt\r\n", "a.txt"),
        ("\u202efdp.exe", "fdp.exe"),
        ("file.txt:stream", "file.txt_stream"),
        ("..", None),
        ("dir/", None),
        ("", None),
        (None, None),
        ("CON.txt", "_CON.txt"),
        (".hidden. ", "hidden"),
    ],
)
def test_safe_filename_gives_a_basename_or_nothing(name, expected) -> None:
    assert ee.safe_filename(name) == expected


def test_safe_filename_fits_a_file_system() -> None:
    kept = ee.safe_filename("\u00e9" * 400 + ".pdf")
    assert len(kept.encode("utf-8")) <= 255 and kept.endswith(".pdf")


# ------------------------------------------------------------ 14: error text


def test_a_refusal_does_not_repeat_a_long_transfer_encoding() -> None:
    data = att_msg(b"attachment\r\nContent-Transfer-Encoding: SECRET-" + b"A" * 100_000)
    (refusal,) = ee.iter_attachment_payloads(data)
    assert refusal.reason_id == "decode_failed"
    assert len(refusal.detail) < 200


def test_a_bad_manifest_path_is_not_repeated_in_the_error() -> None:
    with pytest.raises(ValueError) as caught:
        ingest.ManifestRow(path="secret\\name", container_hash="x", outcome="written")
    assert "secret" not in str(caught.value)


@pytest.mark.parametrize(
    "read", [ee.body_text, lambda path: list(ee.iter_attachment_payloads(path))]
)
def test_a_missing_path_is_not_repeated_in_the_error(read, tmp_path) -> None:
    with pytest.raises(FileNotFoundError) as caught:
        read(tmp_path / "secret-name.eml")
    assert "secret-name" not in str(caught.value)


# ------------------------------------------------------------ the .msg boundary search


def test_choosing_a_msg_boundary_is_linear_in_the_body() -> None:
    body = " ".join(f"=_msg_alt_{n}" for n in range(40_000)).encode()
    container = MsgContainer.__new__(MsgContainer)
    started = time.perf_counter()
    assert container._choose_boundary(body, b"") == b"=_msg_alt_40000"
    assert time.perf_counter() - started < 2.0  # about 0.05 s now; several seconds before


@pytest.mark.parametrize(
    "parts",
    [
        (b"", b""),
        (b"=_msg_alt_0", b"x"),
        (b"=_msg_alt_10",),  # 1 is taken by 10
        (b"=_msg_alt_0 =_msg_alt_1", b"=_msg_alt_2 =_msg_alt_4"),
        (b"=_msg_alt_01 =_msg_alt_x =_msg_alt_=_msg_alt_0",),
        (b"=_msg_alt_0" + b"9" * 50,),
    ],
)
def test_the_msg_boundary_is_the_one_the_old_search_chose(parts) -> None:
    n = 0
    while any(b"=_msg_alt_%d" % n in part for part in parts):
        n += 1
    assert MsgContainer.__new__(MsgContainer)._choose_boundary(*parts) == b"=_msg_alt_%d" % n


# ------------------------------------------------------------------ delimiter lines

_MIXED = b"Content-Type: multipart/mixed; boundary=B"


def _peak(call):
    tracemalloc.start()
    try:
        result = call()
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, peak


def test_a_message_of_boundary_lines_is_memory_bounded_and_the_fold_is_recorded() -> None:
    data = msg(_MIXED, body=b"--B\r\n" * 100_000)
    document, peak = _peak(lambda: doc(data))
    # About 4 MB on CPython 3.13; one object per delimiter line was about 95 MB.
    assert peak < 20 * 1024 * 1024
    assert document.status.status.value == "parsed"
    assert len(document.parts) == LIMITS.max_parts
    caps = document.run_record.caps
    # The root takes one part, 999 children the rest; 1,000 more are listed, one row folds the rest.
    assert [c.cap_id for c in caps] == ["part_count_cap"] * (walk.MAX_UNREAD_PARTS + 1)
    walked = walk.walk(EmlContainer(data), limits=LIMITS)
    assert gates.holes(walked.regions, len(data)) == []
    folded = [r for r in walked.regions if r.path.endswith("+")]
    assert [(r.kind, r.path) for r in folded] == [("part_count_cap", "1.2000+")]
    assert folded[0].span.end == len(data)
    assert caps[-1].declared_size_bytes == folded[0].span.length
    assert walked.unknown_sections[-1].section == "1.2000+"


@pytest.mark.parametrize("children, folds", [(1999, 0), (2000, 1)])
def test_parts_are_listed_one_by_one_until_too_many_are_unread(children, folds) -> None:
    data = msg(_MIXED, body=b"--B\r\n\r\nx\r\n" * children + b"--B--\r\nafter\r\n")
    walked = walk.walk(EmlContainer(data), limits=LIMITS)
    reference = legacy_walk.walk(EmlContainer(data), limits=LIMITS)
    assert sum(r.path.endswith("+") for r in walked.regions) == folds
    assert (walked.regions == reference.regions) is (folds == 0)
    assert walked.parts == reference.parts
    # The close delimiter and the epilogue are accounted as before, after the fold.
    assert walked.regions[-2:] == reference.regions[-2:]
    assert gates.holes(walked.regions, len(data)) == []


def test_parts_too_deep_to_read_fold_as_a_depth_cap() -> None:
    inner = b"--B\r\nContent-Type: multipart/mixed; boundary=C\r\n\r\n" + b"--C\r\n" * 5000
    data = msg(_MIXED, body=inner + b"--C--\r\n--B\r\n\r\nlast\r\n--B--\r\n")
    limits = replace(LIMITS, max_depth=2)
    walked = walk.walk(EmlContainer(data), limits=limits)
    folded = [r for r in walked.regions if r.path.endswith("+")]
    assert [(r.kind, r.path) for r in folded] == [("depth_cap", "1.1.1001+")]
    assert [p.path for p in walked.parts] == ["1", "1.1", "1.2"]  # the sibling is still read
    assert gates.holes(walked.regions, len(data)) == []


def test_delimiter_lines_after_the_close_are_not_held() -> None:
    data = msg(_MIXED, body=b"--B--\r\n" * 100_000)
    document, peak = _peak(lambda: doc(data))
    assert peak < 10 * 1024 * 1024
    assert len(document.parts) == 1


def test_an_over_cap_header_region_is_not_parsed_into_fields() -> None:
    data = b"--B\r\n" * 100_000  # no empty line: the whole message is one header region
    document, peak = _peak(lambda: doc(data))
    assert peak < 10 * 1024 * 1024
    assert (document.status.status.value, document.status.reason) == ("skipped", "header_bytes_cap")
    assert [(c.cap_id, c.declared_size_bytes) for c in document.run_record.caps] == [
        ("header_bytes_cap", len(data))
    ]
