"""Turn 1b.5: the A'' projection -- a ``.msg`` opened as a container the one walker reads.

``MsgContainer`` is the first *real* producer of Turn 1b.1's provenance shapes. It opens
an ``.msg`` through :mod:`emailextract.cfb`, reads its MAPI layer through
:mod:`emailextract.mapi`, and builds a deterministic **virtual RFC 822 byte string** --
the projection -- plus a :class:`~emailextract.container.SpanRow` table saying which CFB
stream every region came from. The one existing walker then measures that virtual string
exactly as it measures an ``.eml``, and the assembler fills the records' provenance from
the span table (contract section 8, points 1-8).

Layout of the virtual message (D1), in this order:

1. the projection's own **structural header lines** -- ``MIME-Version``, ``Content-Type``
   with the chosen ``charset``, ``Content-Transfer-Encoding``, or a synthetic
   ``multipart/alternative`` with a synthetic boundary -- each a ``SYNTHETIC`` row;
2. the ``0x007D`` transport-header text, re-encoded to UTF-8, as one ``REENCODED`` row per
   header line, so each :class:`~emailextract.model.HeaderField` carries its own source
   range (contract section 8, point 1);
3. one synthetic blank line (a ``SYNTHETIC`` row), then the body leaves -- a pass-through
   ``0x1013`` HTML leaf (``STREAM``), a re-encoded ``0x1000`` plain leaf (``REENCODED``),
   or both as a ``multipart/alternative`` whose delimiters are ``SYNTHETIC`` rows.

**Why the synthetic structure goes first.** The transport headers' ``Content-Type``
describes the *original* MIME message, never the ``.msg``'s own structure (build spec,
"Measured facts"); constraint C1 says the ``.msg``'s own streams decide the structure. The
walker's header reader (and every consumer that reads a field by name) takes the **first**
``Content-Type``/``Content-Transfer-Encoding``/``MIME-Version``, so the projection's own
lines go first and win; the original's structural lines stay verbatim afterwards, as
ordinary header fields about the original.

**Structure comes from the streams, not the property table (C1).** A body stream and the
transport-header stream are found by name in the directory, never through a property
entry: a real message's ``0x007D`` may or may not carry a table entry, and the ``.msg``'s
own streams are the truth about its structure.

**headers is evidence only (D2).** The ``HeaderField`` records are the fields of the
``0x007D`` text; the synthetic structural lines are scaffolding, not evidence, and do not
appear in ``headers`` (C6). A ``.msg`` with no ``0x007D`` has ``headers == []``.

Class outcomes (D7). A ``not_ipm_note`` or ``signed_or_encrypted`` class opens nothing
past the class: the document is ``UNSUPPORTED`` (through ``status_outcome``), the class is
verbatim in ``container_facts``, and the virtual message is empty. A ``class_absent`` (or
``class_unreadable``) message has no class to stop on, so it is projected and parsed --
the owner's suggested reading, reported in the turn's outcome note.

Nothing here raises on input: :func:`cfb.open_cfb` returns a refusal, :func:`mapi.read_message`
returns a message, and a value that cannot be decoded is a recorded fault, never a repaired
string. The container publishes only what it read; every fact value is a ``str``.
"""

from __future__ import annotations

import datetime
import hashlib
import re
import struct
from dataclasses import replace
from typing import Mapping, NamedTuple, Sequence

from . import cfb, mapi, rtf
from .container import CharsetOrigin, SpanRow
from .ids import sha256_hex
from .model import (
    ContainerKind,
    ContainerStreamAxis,
    EmbeddedSummary,
    EncodingSource,
    Status,
    StatusOutcome,
)

__all__ = [
    "AttachmentFact",
    "ContainerGap",
    "LABEL_BY_CODEPAGE",
    "LABEL_BY_RUNG",
    "MessageFacts",
    "MsgContainer",
    "PROJECTION",
    "RecipientFact",
    "SenderFact",
    "SubjectFact",
    "TimeFact",
]

#: The projection's own name in ``container_facts`` (D6).
PROJECTION = "virtual_rfc822"

#: The code page number -> the charset label the virtual bytes declare (D4).
LABEL_BY_CODEPAGE: Mapping[int, str] = {
    1252: "windows-1252",
    20127: "us-ascii",
    28591: "iso-8859-1",
    65001: "utf-8",
}
#: The ``mapi`` ladder rungs 3-5 -> their label (D4).
LABEL_BY_RUNG: Mapping[str, str] = {
    "ascii": "us-ascii",
    "utf8_strict": "utf-8",
    "windows_1252": "windows-1252",
}
#: ``mapi``'s ``encoding_source`` strings -> the record's own enum.
_ENCODING_SOURCES: Mapping[str, EncodingSource] = {
    "internet_cpid": EncodingSource.INTERNET_CPID,
    "message_cpid": EncodingSource.MESSAGE_CPID,
    "ascii": EncodingSource.ASCII,
    "utf8_strict": EncodingSource.UTF8_STRICT,
    "windows_1252": EncodingSource.WINDOWS_1252,
}

#: The property tags this turn reads out of the container.
TRANSPORT_HEADERS = 0x007D
BODY_PLAIN = 0x1000
BODY_RTF = 0x1009
BODY_HTML = 0x1013
PROP_SUBJECT = 0x0037

#: The MAPI-side message facts (Turn 1b.6, D3-D5/D7): the sender tags, the recipient's
#: own email/SMTP tags, and the time tags (ascending, the order the facts are published).
PROP_SENDER_NAME = 0x0C1A
PROP_SENDER_ADDRESS_TYPE = 0x0C1E
PROP_SENDER_EMAIL = 0x0C1F
PROP_SENDER_SMTP = 0x5D01
PROP_RECIPIENT_EMAIL = 0x3003
PROP_RECIPIENT_SMTP = 0x39FE
TIME_TAGS = (0x0039, 0x0E06, 0x3007, 0x3008)

#: The FILETIME epoch: 1601-01-01T00:00:00Z, one tick per 100 ns (D7).
FILETIME_EPOCH = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)
#: The rendering for a FILETIME the year range cannot express (D7): never a raise.
UNREPRESENTABLE = "unrepresentable"

#: The registered document-level gaps this container can record.
GAP_TRANSPORT_HEADERS_ABSENT = "msg.transport_headers_absent"
GAP_MAPI_HEADER_PROPERTY_DISAGREE = "headers.mapi_header_property_disagree"
GAP_STREAM_TRUNCATED = "msg.stream_truncated"
GAP_ATTACHMENT_METHOD_UNSUPPORTED = "msg.attachment_method_unsupported"
GAP_EMBEDDED_DEPTH_CAP = "msg.embedded_depth_cap"
#: Turn 1b.8: the registered gap a present ``0x1009`` stream raises (O2, no body view).
GAP_RTF_TO_TEXT_UNSUPPORTED = "msg.rtf_to_text_unsupported"

#: The attachment storage prefix and its embedded-message storage name (D2/D4).
ATTACH_PREFIX = "__attach_version1.0_#"
EMBEDDED_STORAGE_NAME = "__substg1.0_3701000D"
#: The attachment's own ``__properties_version1.0`` stream (an 8-byte-header table).
PROPERTIES_STREAM = "__properties_version1.0"
#: The by-value data stream name (``0x3701`` ``PT_BINARY``), relative to the storage.
BY_VALUE_STREAM = "__substg1.0_37010102"
#: D4: the embedded leaf and the reference/OLE leaves carry no readable bytes.
OCTET_STREAM = "application/octet-stream"
#: The most attachment storages projected: the number [MS-OXMSG] lets one message carry.
MAX_ATTACHMENTS = 2048

#: A stream fault's mapped ``Status.TRUNCATED`` reason (contract section 2): a cycle is a
#: declared-length mismatch, everything else ended the stream early. A decode fault (a body
#: stream whose bytes cannot be decoded) is not a chain fault and reads as ``stream_ended_early``.
_FAULT_REASONS: Mapping[str, str] = {
    mapi.FAULT_STREAM_CYCLE: "declared_length_mismatch",
    mapi.FAULT_STREAM_OUT_OF_RANGE: "stream_ended_early",
    mapi.FAULT_STREAM_SHORT_CHAIN: "stream_ended_early",
}


def _fault_reason(fault: str) -> str:
    return _FAULT_REASONS.get(fault, "stream_ended_early")


#: Turn 1b.8: each RTF decoder fault's mapped ``Status.TRUNCATED`` reason (D5, contract
#: section 2). The size/comptype faults read as a declared-length mismatch; a bad CRC, a
#: short input and a dictionary underrun ended the stream early. This mapping is the
#: reviewer's choice, not a measured fact -- listed as an owner question in the note.
_RTF_FAULT_REASONS: Mapping[str, str] = {
    rtf.FAULT_HEADER_SHORT: "declared_length_mismatch",
    rtf.FAULT_COMPTYPE_UNKNOWN: "declared_length_mismatch",
    rtf.FAULT_COMPSIZE_MISMATCH: "declared_length_mismatch",
    rtf.FAULT_RAWSIZE_MISMATCH: "declared_length_mismatch",
    rtf.FAULT_CRC_MISMATCH: "stream_ended_early",
    rtf.FAULT_DATA_SHORT: "stream_ended_early",
    rtf.FAULT_DICTIONARY_UNDERRUN: "stream_ended_early",
}


def _rtf_reason(fault: str) -> str:
    """The reason for an RTF fault, or a CFB stream fault mapped the D0.1 way."""
    return _RTF_FAULT_REASONS.get(fault, _fault_reason(fault))


_SUB = "__substg1.0_"
#: The synthetic boundary's alphabet: a boundary must not occur in any body, so it is built
#: from a counter until it is absent -- deterministic, so the same bytes give the same one.
_BOUNDARY_BASE = b"=_msg_alt_"
#: An occurrence of the base and the digits after it. Twenty digits is far past any counter
#: the search can reach, and keeps a long digit run from costing its length squared.
_BOUNDARY_USE = re.compile(re.escape(_BOUNDARY_BASE) + rb"([0-9]{1,20})")
_BLANK = b"\r\n"


class ContainerGap(NamedTuple):
    """One document-level gap the container recorded: its id and its detail.

    Producer-internal, like :class:`~emailextract.container.SpanRow`: the L1 layer reads it
    (Turn 1b.10) and no record a consumer cites carries it. ``detail`` is ``""`` when the
    gap has none, and the property text verbatim where D8 says to record it.
    """

    gap_id: str
    detail: str = ""


class SubjectFact(NamedTuple):
    """The message's subject, as three separate records (D3).

    ``property_text`` is the ``0x0037`` text verbatim (``None`` if absent or faulted),
    ``header_text`` the ``0x007D`` ``Subject:`` field text verbatim (``None`` when there
    is no such field). ``canonical``/``value_source`` are ``"transport_header"`` when a
    header text exists, else ``"mapi_property"`` when only the property exists, else
    ``None``. Neither text is stripped, folded or repaired.
    """

    property_text: "str | None"
    property_fault: "str | None"
    header_text: "str | None"
    canonical: "str | None"
    value_source: "str | None"


class SenderFact(NamedTuple):
    """The message's sender, kept raw and never compared with ``From`` (D4).

    ``address`` is ``0x0C1F`` as stored (an Exchange sender keeps its ``/O=`` form);
    ``smtp_address`` is only ever the ``0x5D01`` value, never derived from ``address``.
    """

    name: "str | None"
    address_type: "str | None"
    address: "str | None"
    smtp_address: "str | None"
    value_source: str


class RecipientFact(NamedTuple):
    """One recipient directory row, in index order, duplicates kept (D5).

    ``address`` is ``0x3003`` as stored; ``smtp_address`` is ``0x39FE`` when present.
    Both are distinct from the header stage's address rows.
    """

    kind: str
    kind_raw: "int | None"
    display_name: "str | None"
    address: "str | None"
    address_type: str
    address_type_raw: "str | None"
    smtp_address: "str | None"
    fault: "str | None"
    value_source: str


class TimeFact(NamedTuple):
    """One MAPI time property as raw evidence (D7); never a ``TimeEvent``.

    ``filetime_hex`` is the 16-digit lowercase hex of the raw ``u64`` (lossless, the
    compared value); ``utc`` is a convenience rendering, or :data:`UNREPRESENTABLE`.
    """

    tag_hex: str
    filetime_hex: str
    utc: str


class MessageFacts(NamedTuple):
    """The MAPI-side facts about one message, beside the headers and never merged (D1).

    All-``str``/``int``/``None``/tuple: no ``Property`` or ``TextValue`` object is
    published. ``None``/empty for a message whose class gate stopped (nothing past the
    class was opened).
    """

    subject: "SubjectFact | None"
    sender: "SenderFact | None"
    recipients: "tuple[RecipientFact, ...]"
    times: "tuple[TimeFact, ...]"


class _Body(NamedTuple):
    """One body stream's reading: whether it is present, its text, and its fault."""

    present: bool
    text: "str | None"
    fault: "str | None"


class AttachmentFact(NamedTuple):
    """One attachment storage, as plain data (D6); no ``Property`` object is published.

    ``filename_raw`` is the property text exactly as stored; the attach stage derives the
    decoded name from the projected header (D3). ``size``/``sha256`` are the by-value data
    stream's own, ``None`` for the synthetic leaves. ``source_stream`` is the span row's
    ``source_stream`` (the CFB path that joins the record to its span).
    """

    index: int
    method: "int | None"
    filename_raw: "str | None"
    filename_source: str
    mime_tag: "str | None"
    cid: "str | None"
    hidden: bool
    inline: bool
    size: "int | None"
    sha256: "str | None"
    embedded_summary: "EmbeddedSummary | None"
    storage_tree_sha256: "str | None"
    fault: "str | None"
    source_stream: str


def _filename_parameter(name: str) -> str:
    """The ``Content-Disposition`` filename parameter that recovers ``name`` byte-for-byte (D3).

    A name that is printable ASCII outside ``"`` ``\\`` ``/`` ``;`` is a plain quoted string;
    anything else (a control character, NUL, a path separator, a quote) is RFC 2231's
    ``filename*=utf-8''<percent-encoded>`` form. The name is **data**: no ``Path``/``open``/
    ``os.*`` call touches it.
    """
    if all(0x20 <= ord(ch) <= 0x7E for ch in name) and not any(ch in '"\\/;' for ch in name):
        return f'filename="{name}"'
    from urllib.parse import quote

    return "filename*=utf-8''" + quote(name, safe="")


#: C0 controls and DEL, tab excepted: none may reach a synthetic header line.
_HEADER_CONTROLS = {code: None for code in (*range(9), *range(10, 32), 127)}


def _header_text_of(value: str) -> str:
    """``value`` with every control character but tab removed, so it stays on its own line."""
    return value.translate(_HEADER_CONTROLS)


def _leaf_media_type(mime_tag: "str | None") -> str:
    """The ``Content-Type`` for a by-value attachment leaf: never one that stops it being a leaf.

    The stored bytes are the file whatever the tag says. A ``multipart/*`` tag would make the
    walker split them into parts (or the attachment stage drop the part as a container), and a
    tag with no media token would make it a body view; both are written as ``OCTET_STREAM``.
    """
    media = _header_text_of(mime_tag or "")
    token = media.split(";", 1)[0].strip().lower()
    if not token or token.startswith("multipart/"):
        return OCTET_STREAM
    return media


def _storage_tree_sha256(cfb_file: "cfb.CfbFile", storage: str) -> "str | None":
    """The canonical digest over every entry under ``storage`` (D4).

    The entries (not the storage entry itself) are sorted ascending by their full relative
    path as UTF-8 bytes; for each entry the walk appends ``b"S"`` (storage) or ``b"T"``
    (stream), the path's length as 4-byte big-endian, the path UTF-8, and for a stream the
    stream size as 8-byte big-endian (0 for a storage) and its bytes. A stream that faults
    publishes no digest.
    """
    marker = f"{storage}/"
    under: list[tuple[str, cfb.CfbEntry]] = [
        (entry.path[len(marker):], entry)
        for entry in cfb.subtree_entries(cfb_file.entries, storage)
    ]
    under.sort(key=lambda pair: pair[0].encode("utf-8"))
    digest = hashlib.sha256()
    for relative, entry in under:
        name = relative.encode("utf-8")
        if entry.is_stream:
            payload, status = cfb.read_stream(cfb_file, entry)
            if status != cfb.FAULT_OK:
                return None
            digest.update(b"T")
            digest.update(struct.pack(">I", len(name)))
            digest.update(name)
            digest.update(struct.pack(">Q", entry.size))
            digest.update(payload)
        else:
            digest.update(b"S")
            digest.update(struct.pack(">I", len(name)))
            digest.update(name)
            digest.update(struct.pack(">Q", 0))
    return digest.hexdigest()


def _stream_name(tag: int, prop_type: int) -> str:
    return f"{_SUB}{tag:04X}{prop_type:04X}"


def _strip_one_trailing_blank(text: str) -> str:
    """Drop one trailing blank line (``\\r\\n\\r\\n`` or ``\\n\\n``) from header text.

    The projection owns the blank line that ends its header block, so the transport text's
    own trailing blank line is removed and replaced by the synthetic separator (D1). One
    only: a body cannot begin here, so a second blank line is kept verbatim.
    """
    if text.endswith("\r\n\r\n"):
        return text[:-2]
    if text.endswith("\n\n"):
        return text[:-1]
    return text


def _line_spans(text: str) -> list[tuple[int, str]]:
    """``(char offset, line including its terminator)`` for each line of ``text``."""
    spans: list[tuple[int, str]] = []
    start = 0
    length = len(text)
    while start < length:
        newline = text.find("\n", start)
        if newline == -1:
            spans.append((start, text[start:]))
            break
        spans.append((start, text[start : newline + 1]))
        start = newline + 1
    return spans


def _byte_lines(raw: bytes) -> list[tuple[int, int]]:
    """``(byte offset, byte length)`` for each ``LF``-terminated line of ``raw``."""
    spans: list[tuple[int, int]] = []
    start = 0
    length = len(raw)
    while start < length:
        newline = raw.find(b"\n", start)
        if newline == -1:
            spans.append((start, length - start))
            break
        spans.append((start, newline + 1 - start))
        start = newline + 1
    return spans


def _filetime_utc(ticks: int) -> str:
    """A FILETIME's whole seconds as ISO-8601 UTC with a ``Z`` (D7), never raising.

    Truncated (not rounded) from 100 ns ticks; a rendering beyond the year range is
    :data:`UNREPRESENTABLE` rather than a raise or a clamp.
    """
    seconds, _remainder = divmod(ticks, 10_000_000)
    try:
        moment = FILETIME_EPOCH + datetime.timedelta(seconds=seconds)
    except OverflowError:
        return UNREPRESENTABLE
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _label_of(text: "mapi.TextValue") -> tuple[str, EncodingSource]:
    """The charset label and ``EncodingSource`` for one HTML leaf (D4)."""
    if text.text is None:
        return "windows-1252", EncodingSource.FALLBACK
    if text.encoding_source in ("internet_cpid", "message_cpid"):
        label = LABEL_BY_CODEPAGE.get(text.declared_cp or -1, "windows-1252")
        return label, _ENCODING_SOURCES[text.encoding_source]
    if text.encoding_source in LABEL_BY_RUNG:
        return LABEL_BY_RUNG[text.encoding_source], _ENCODING_SOURCES[text.encoding_source]
    return "utf-8", EncodingSource.DECLARED_CHARSET


class MsgContainer:
    """A ``.msg`` projected into a virtual RFC 822 message the one walker reads.

    ``container_hash()`` addresses the **CFB file** (D14: the file, not the projection);
    ``raw_bytes()`` is the virtual message. ``span_provenance``, ``charset_sources``,
    ``sector_accounting``, ``cap_observations`` and ``container_gaps`` are the producer
    channels; ``cap_observation`` carries the CFB cap that stopped the open, and
    ``status_outcome`` is the document status the container already knows (a non-``IPM.Note``
    class is ``UNSUPPORTED``; a CFB cap is ``SKIPPED``) -- both ``None`` for an ordinary
    message, so the assembler's default is exactly its current expression.
    """

    kind = ContainerKind.CFB_MSG
    #: The virtual header bytes are UTF-8, so the header stage reads them as such (D1).
    value_codec = "utf-8"

    def __init__(
        self,
        data: bytes,
        *,
        cfb_limits: cfb.CfbLimits = cfb.DEFAULT_CFB_LIMITS,
        framing: int = 0,
    ) -> None:
        if not isinstance(data, bytes):
            raise TypeError(f"msgcontainer takes bytes, got {type(data).__name__}")
        self._data = data
        self._framing = framing if isinstance(framing, int) and framing > 0 else 0
        self._cfb: "cfb.CfbFile | None" = None
        self._message: "mapi.MapiMessage | None" = None
        self.cap_observation: "cfb.CapObservation | None" = None
        self.status_outcome: "StatusOutcome | None" = None
        self.container_gaps: tuple[ContainerGap, ...] = ()
        self.message_facts: MessageFacts = MessageFacts(None, None, (), ())
        self.attachment_facts: tuple[AttachmentFact, ...] = ()
        #: Turn 1b.8: the ``0x1009`` stream's reading, or ``None`` when there is no such
        #: stream. Nothing consumes it until Turn 1b.10; it never becomes a body view (D7).
        self.rtf_facts: "rtf.RtfResult | None" = None
        self._attachment_rows: tuple["mapi.AttachmentRow", ...] = ()
        self._depth_cap_gaps: tuple[ContainerGap, ...] = ()
        self.span_provenance: tuple[SpanRow, ...] = ()
        self.charset_sources: Mapping[str, CharsetOrigin] = {}
        self.cap_observations: Mapping[str, int] = {}
        self.sector_accounting: Mapping[str, int] = {}
        #: Turn 1b.10a: the 8-bit string ladder's rows, read-only, for the ``msg.codepage_ladder``
        #: measurer. ``(surface, source_kind, declared_cp, encoding_source)`` -- ``surface`` is
        #: ``headers``, a body's locator (``1``/``1.1``/``1.2``) or ``prop:<tag hex>`` (a string
        #: property). Empty for a class-gated or refused file (nothing was decoded).
        self.codepage_ladder: "tuple[tuple[str, str, int | None, str], ...]" = ()
        self._raw = b""
        self._facts: dict[str, str] = {"adapter": "cfb_msg", "projection": PROJECTION}

        opened = cfb.open_cfb(data, limits=cfb_limits)
        if isinstance(opened, cfb.CfbFile):
            self._cfb = opened
            self._message = mapi.read_message(opened)
            self.sector_accounting = {
                f"sectors.{name}": value for name, value in opened.accounting
            }
            self._project()
            if opened.faults:
                # A per-stream chain fault (D7): the document is TRUNCATED with the mapped
                # reason, and the registered gap names the faulted stream and its fault. The
                # projection may already have recorded the same `(id, detail)` for a body or
                # transport stream (D0.1), so the pair is not repeated.
                if self.status_outcome is None:
                    _ignored, _ignored, reason = opened.faults[0]
                    self.status_outcome = StatusOutcome(status=Status.TRUNCATED, reason=reason)
                path, fault, _ignored = opened.faults[0]
                detail = f"{path}:{fault}"
                covered = any(
                    gap.gap_id == GAP_STREAM_TRUNCATED
                    and gap.detail.split(":", 1)[0] == path
                    for gap in self.container_gaps
                )
                if not covered:
                    self.container_gaps = self.container_gaps + (
                        ContainerGap(GAP_STREAM_TRUNCATED, detail),
                    )
        else:
            self.cap_observation = opened.observation
            self._facts["refusal"] = opened.reason
            if opened.observation is not None:
                self.status_outcome = StatusOutcome(
                    status=Status.SKIPPED, reason=opened.observation.cap_id
                )
                self.cap_observations = {
                    opened.observation.cap_id: opened.observation.observed
                }

    # ------------------------------------------------------- the Container Protocol

    def container_hash(self) -> str:
        return sha256_hex(self._data)

    def raw_bytes(self) -> bytes:
        return self._raw

    def container_facts(self) -> dict[str, str]:
        return dict(self._facts)

    #: Turn 1b.10a: the opened CFB file (read-only), or ``None`` when the open refused (a
    #: ``cfb.CfbRefusal``) -- the ``msg.container_layout``/``msg.sector_accounting`` measurers
    #: read the header and the eight-class accounting through it. No behaviour changes: it is
    #: the same object ``_project`` already holds.
    @property
    def cfb_file(self) -> "cfb.CfbFile | None":
        return self._cfb

    #: Turn 1b.10a: the per-stream chain faults, shaped exactly like ``msg.stream_faults``
    #: (``(stream, fault, reason)``), read-only. Empty when nothing opened or nothing faulted.
    @property
    def stream_faults(self) -> "tuple[tuple[str, str, str], ...]":
        return tuple(self._cfb.faults) if self._cfb is not None else ()

    # --------------------------------------------------------------------- the build

    def _project(self) -> None:
        """Build the virtual message, the span table, the charset map and the facts."""
        assert self._cfb is not None and self._message is not None
        message = self._message
        self._facts.update(self._layout_facts())
        self._facts.update(
            {
                "message_class": message.message_class or "absent",
                "named_property_count": str(len(message.named_tags)),
                "internet_codepage": (
                    "absent" if message.internet_cp is None else str(message.internet_cp)
                ),
                "message_codepage": (
                    "absent" if message.message_cp is None else str(message.message_cp)
                ),
                "body_streams": "none",
                "has_transport_headers": "false",
            }
        )
        self._facts.update({key: str(value) for key, value in self.sector_accounting.items()})

        if message.class_verdict in (mapi.CLASS_NOT_IPM_NOTE, mapi.CLASS_SIGNED):
            # Nothing past the class is opened (D7): the class is verbatim in the facts, and
            # the gate's own registered gap rides with it. ``msg.class_absent`` /
            # ``msg.class_unreadable`` are *not* gaps here: nothing stopped, so the message is
            # projected and parsed (the owner's suggested reading, in the outcome note).
            if mapi.MSG_CLASS_NOT_IPM_NOTE in message.observations:
                self.container_gaps = (
                    ContainerGap(mapi.MSG_CLASS_NOT_IPM_NOTE, message.message_class),
                )
            self.status_outcome = StatusOutcome(status=Status.UNSUPPORTED)
            return

        plain = self._read_body(BODY_PLAIN)
        html, html_fault = self._binary_body(BODY_HTML)
        rtf_present = self._has_stream(((BODY_RTF, mapi.PT_BINARY),))
        rtf_facts, rtf_stream_fault = self._read_rtf() if rtf_present else (None, None)
        self.rtf_facts = rtf_facts
        transport = self._read_transport()
        transport_text = transport.text if transport.present else None
        gaps: list[ContainerGap] = []
        # A body or transport stream that could not be read (D0.1) is the registered
        # `msg.stream_truncated`, the stream and fault in the detail -- never the bare fault
        # name as a gap id. The document is TRUNCATED (contract section 2).
        for stream_name, fault in (
            (self._stream_name_for(BODY_PLAIN), plain.fault),
            (_stream_name(BODY_HTML, mapi.PT_BINARY), html_fault),
            (self._stream_name_for(TRANSPORT_HEADERS), transport.fault),
        ):
            if fault is None:
                continue
            detail = f"{stream_name}:{fault}"
            if any(
                gap.gap_id == GAP_STREAM_TRUNCATED and gap.detail == detail for gap in gaps
            ):
                continue
            gaps.append(ContainerGap(GAP_STREAM_TRUNCATED, detail))
            if self.status_outcome is None:
                self.status_outcome = StatusOutcome(
                    status=Status.TRUNCATED, reason=_fault_reason(fault)
                )

        if rtf_present:
            # Turn 1b.8: a damaged `0x1009` stream -- a CFB chain fault or a decoder fault --
            # is the same registered `msg.stream_truncated`, detail `0x1009:<fault>` (D5). The
            # gap is the only signal, because no body view derives from RTF (O2).
            rtf_fault = rtf_stream_fault or (rtf_facts.fault if rtf_facts is not None else None)
            if rtf_fault is not None:
                detail = f"{_stream_name(BODY_RTF, mapi.PT_BINARY)}:{rtf_fault}"
                if not any(
                    gap.gap_id == GAP_STREAM_TRUNCATED and gap.detail == detail for gap in gaps
                ):
                    gaps.append(ContainerGap(GAP_STREAM_TRUNCATED, detail))
                if self.status_outcome is None:
                    self.status_outcome = StatusOutcome(
                        status=Status.TRUNCATED, reason=_rtf_reason(rtf_fault)
                    )
            # `msg.rtf_to_text_unsupported` is emitted whenever a `0x1009` stream is present,
            # faulted or not: it says the body is not converted (D5).
            gaps.append(ContainerGap(GAP_RTF_TO_TEXT_UNSUPPORTED))

        self.attachment_facts, attachment_payloads = self._build_attachment_facts()
        declared_attachments = sum(
            1
            for entry in cfb.child_entries(self._cfb.entries, "")
            if entry.path.upper().startswith(ATTACH_PREFIX.upper())
        )
        if declared_attachments > MAX_ATTACHMENTS:
            # Attachments past the cap are not read, and the document says so.
            self._facts["attachments_over_cap"] = str(declared_attachments - MAX_ATTACHMENTS)
            if self.status_outcome is None:
                self.status_outcome = StatusOutcome(status=Status.SKIPPED, reason="part_count_cap")
        gaps.extend(self._attachment_gaps())

        chunks: list[bytes] = []
        size = 0
        rows: list[SpanRow] = []

        def emit_segments(row: SpanRow, *segments: bytes) -> None:
            """Append ``segments`` as one virtual region (D3's offsets are over the sum).

            Big source bytes are appended by reference and concatenated once, by
            ``raw_bytes``: a per-part ``header + body`` copy would double a large leaf
            (D10's memory budget).
            """
            nonlocal size
            length = sum(len(segment) for segment in segments)
            rows.append(replace(row, virtual_offset=size, virtual_len=length))
            chunks.extend(segments)
            size += length

        def emit(chunk: bytes, row: SpanRow) -> None:
            emit_segments(row, chunk)

        def synthetic(role: str, ordinal: int, chunk: bytes) -> None:
            emit(
                chunk,
                SpanRow(
                    axis=ContainerStreamAxis.SYNTHETIC,
                    source_stream=f"synthetic:{role}:{ordinal}",
                    source_byte_offset=None,
                    source_byte_len=None,
                    source_sha256=None,
                    virtual_offset=0,
                    virtual_len=0,
                ),
            )

        body_parts = ((plain.text or "").encode("utf-8"), html or b"")
        boundary = self._choose_boundary(*body_parts)
        mixed = bool(self.attachment_facts)
        payload_parts = tuple(payload for payload in attachment_payloads if payload is not None)
        mixed_boundary = (
            self._choose_boundary(*body_parts, *payload_parts) if mixed else b""
        )
        ordinal = 0
        if transport_text is not None and transport_text.startswith("\ufeff"):
            # A UTF-8 BOM at the head of the transport-header text is the tolerated leading
            # prelude the header scan already knows (E6); it is projected first, as its own
            # region, so ``headers.leading_bom`` fires exactly as it does for an ``.eml``.
            synthetic("prelude", 1, "\ufeff".encode("utf-8"))
            transport_text = transport_text[1:]
        for line in self._structural_lines(
            plain.present, html is not None, boundary, html, mixed=mixed, mixed_boundary=mixed_boundary
        ):
            ordinal += 1
            synthetic("structure", ordinal, line)
        if self._framing:
            # The C2 seam: a synthetic pad line lengthens the virtual framing without
            # changing a single source byte (the fake's ``X-Pad`` idea), so a test can
            # require identical ``part_id``s at two framing lengths.
            synthetic("pad", 1, b"X-Pad: " + b"P" * self._framing + b"\r\n")

        if transport_text is None and transport.fault is None:
            gaps.append(ContainerGap(GAP_TRANSPORT_HEADERS_ABSENT))
        elif transport_text is not None:
            # The transport text's own trailing blank line is replaced by the projection's
            # synthetic separator, so the header region ends at exactly one blank line and
            # the body leaf begins at its first byte.
            header_text = _strip_one_trailing_blank(transport_text)
            for chunk, row in self._transport_rows(header_text):
                emit(chunk, row)
            if header_text and not header_text.endswith(("\n", "\r")):
                # An unterminated last line: end it, so the separator below is a blank
                # line and the body is not read as headers.
                synthetic("separator", 0, _BLANK)
        synthetic("separator", 1, _BLANK)

        charset_sources: dict[str, CharsetOrigin] = {}
        delimiter = 0

        def delimit(chunk: bytes) -> None:
            nonlocal delimiter
            delimiter += 1
            synthetic("delimiter", delimiter, chunk)

        def emit_body_child() -> None:
            """The body as the multipart/mixed's first child, carrying its own leaf headers."""
            if plain.present and html is not None:
                synthetic(
                    "structure",
                    ordinal + 1,
                    b'Content-Type: multipart/alternative; boundary="' + boundary + b'"\r\n\r\n',
                )
                delimit(b"--" + boundary + b"\r\n")
                emit(
                    b"Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: 8bit\r\n\r\n"
                    + (plain.text or "").encode("utf-8"),
                    self._reencoded_row(
                        self._stream_name_for(BODY_PLAIN), decoded=plain.text or ""
                    ),
                )
                charset_sources["1.1"] = self._plain_origin()
                delimit(b"\r\n--" + boundary + b"\r\n")
                emit_segments(
                    self._stream_row(self._stream_name_for(BODY_HTML), exact=True, payload=html),
                    self._html_leaf_header(html),
                    html,
                )
                charset_sources["1.2"] = self._html_origin(html)
                delimit(b"\r\n--" + boundary + b"--\r\n")
            elif html is not None:
                emit_segments(
                    self._stream_row(self._stream_name_for(BODY_HTML), exact=True, payload=html),
                    self._html_leaf_header(html),
                    html,
                )
                charset_sources["1"] = self._html_origin(html)
            elif plain.present:
                emit(
                    b"Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: 8bit\r\n\r\n"
                    + (plain.text or "").encode("utf-8"),
                    self._reencoded_row(
                        self._stream_name_for(BODY_PLAIN), decoded=plain.text or ""
                    ),
                )
                charset_sources["1"] = self._plain_origin()
            else:
                synthetic(
                    "leaf",
                    1,
                    b"Content-Type: text/plain; charset=us-ascii\r\n"
                    b"Content-Transfer-Encoding: 7bit\r\n\r\n",
                )

        if mixed:
            delimit(b"--" + mixed_boundary + b"\r\n")
            emit_body_child()
            for fact in self.attachment_facts:
                delimit(b"\r\n--" + mixed_boundary + b"\r\n")
                payload = attachment_payloads[fact.index]
                headers = self._attachment_headers(fact)
                if payload is not None:
                    # The leaf header lines fold into the STREAM row (as the HTML leaf of
                    # Turn 1b.5 does), so the record's span-table join, stream_ref and the
                    # pass-through size/digest all come from one row.
                    emit_segments(
                        self._stream_row(fact.source_stream, exact=True, payload=payload),
                        headers,
                        payload,
                    )
                else:
                    synthetic("attachment", fact.index + 1, headers)
            delimit(b"\r\n--" + mixed_boundary + b"--\r\n")
        elif plain.present and html is not None:
            delimit(b"--" + boundary + b"\r\n")
            emit(
                b"Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: 8bit\r\n\r\n"
                + (plain.text or "").encode("utf-8"),
                self._reencoded_row(self._stream_name_for(BODY_PLAIN), decoded=plain.text or ""),
            )
            charset_sources["1.1"] = self._plain_origin()
            delimit(b"\r\n--" + boundary + b"\r\n")
            emit_segments(
                self._stream_row(self._stream_name_for(BODY_HTML), exact=True, payload=html),
                self._html_leaf_header(html),
                html,
            )
            charset_sources["1.2"] = self._html_origin(html)
            delimit(b"\r\n--" + boundary + b"--\r\n")
        elif html is not None:
            emit(
                html,
                self._stream_row(self._stream_name_for(BODY_HTML), exact=True, payload=html),
            )
            charset_sources["1"] = self._html_origin(html)
        elif plain.present:
            emit(
                (plain.text or "").encode("utf-8"),
                self._reencoded_row(self._stream_name_for(BODY_PLAIN), decoded=plain.text or ""),
            )
            charset_sources["1"] = self._plain_origin()

        rows.insert(
            0,
            SpanRow(
                axis=ContainerStreamAxis.SYNTHETIC,
                source_stream="synthetic:root:1",
                source_byte_offset=None,
                source_byte_len=None,
                source_sha256=None,
                virtual_offset=0,
                virtual_len=size,
            ),
        )

        self._raw = b"".join(chunks)
        self.span_provenance = tuple(rows)
        self.charset_sources = charset_sources
        self._facts["body_streams"] = "+".join(
            name
            for name, present in (
                ("plain", plain.present),
                ("html", html is not None),
                ("rtf", rtf_present),
            )
            if present
        ) or "none"
        self._facts["has_transport_headers"] = "true" if transport.present else "false"
        conflict = self._header_conflict(
            _strip_one_trailing_blank(transport_text) if transport_text is not None else None
        )
        if conflict is not None:
            gaps.append(ContainerGap(GAP_MAPI_HEADER_PROPERTY_DISAGREE, conflict))
        self.message_facts = self._message_facts(transport_text)
        self._publish_message_facts()
        gaps.extend(self._observation_gaps())
        self.container_gaps = tuple(gaps)
        self.codepage_ladder = self._build_codepage_ladder(plain.present, html)

    def _build_codepage_ladder(
        self, plain_present: bool, html: "bytes | None"
    ) -> "tuple[tuple[str, str, int | None, str], ...]":
        """Turn 1b.10a: the 8-bit surfaces' ladder rows (``mapi.TextValue`` is the projection).

        One row per decoded **8-bit** surface, in a fixed order: the transport-header stream
        (``headers``), the body leaves in the projection's locator order, then the 8-bit string
        properties (the third surface form, ``prop:<tag hex>``). A ``001F`` value has no ladder
        (``encoding_source`` is ``None``) and is skipped, so only the rungs a real ladder fired
        are recorded -- exactly the ``source_kind``/``declared_cp``/``encoding_source`` triple the
        value's own :class:`~emailextract.mapi.TextValue` carries.
        """
        assert self._message is not None and self._cfb is not None
        rows: list[tuple[str, str, "int | None", str]] = []

        def add(surface: str, text: "mapi.TextValue | None") -> None:
            if text is not None and text.encoding_source is not None:
                rows.append((surface, text.source_kind or "none", text.declared_cp, text.encoding_source))

        for prop_type in (mapi.PT_UNICODE, mapi.PT_STRING8):
            name = _stream_name(TRANSPORT_HEADERS, prop_type)
            if cfb.lookup_entry(self._cfb.entries, name) is None:
                continue
            payload, status = cfb.read_stream(self._cfb, name)
            if status == cfb.FAULT_OK:
                add("headers", self._decode(payload, prop_type))
            break

        plain = self._property(BODY_PLAIN)
        if plain_present and plain is not None:
            add("1.1" if html is not None else "1", plain.text)
        if html is not None:
            add(
                "1.2" if plain_present else "1",
                mapi.decode_string8(
                    html,
                    internet_codepage=self._message.internet_cp,
                    message_codepage=self._message.message_cp,
                ),
            )

        body_tags = (TRANSPORT_HEADERS, BODY_PLAIN, BODY_RTF, BODY_HTML)
        for prop in self._message.properties:
            if prop.tag in body_tags:
                continue
            add(f"prop:{prop.tag_hex}", prop.text)
            for value in prop.texts:
                add(f"prop:{prop.tag_hex}", value)
        return tuple(rows)

    # ------------------------------------------------------------------- the pieces

    def _layout_facts(self) -> dict[str, str]:
        assert self._cfb is not None
        opened = self._cfb
        return {
            "cfb_version": str(opened.version),
            "sector_size": str(opened.sector_size),
            "mini_sector_size": str(opened.mini_sector_size),
            "mini_cutoff": str(opened.mini_cutoff),
            "sector_count": str(opened.sector_count),
            "directory_entries": str(opened.directory_entries),
        }

    def _property(self, tag: int) -> "mapi.Property | None":
        assert self._message is not None
        for prop in self._message.properties:
            if prop.tag == tag:
                return prop
        return None

    def _stream_name_for(self, tag: int) -> str:
        """The stream name of the present stream for ``tag`` (001F before 001E)."""
        candidates = (
            (tag, mapi.PT_UNICODE),
            (tag, mapi.PT_STRING8),
        ) if tag in (TRANSPORT_HEADERS, BODY_PLAIN) else ((tag, mapi.PT_BINARY),)
        for candidate in candidates:
            name = _stream_name(*candidate)
            assert self._cfb is not None
            if cfb.lookup_entry(self._cfb.entries, name) is not None:
                return name
        return _stream_name(*candidates[0])

    def _has_stream(self, candidates: Sequence[tuple[int, int]]) -> bool:
        assert self._cfb is not None
        return any(
            cfb.lookup_entry(self._cfb.entries, _stream_name(tag, prop_type)) is not None
            for tag, prop_type in candidates
        )

    def _read_body(self, tag: int) -> "_Body":
        """One ``001F``/``001E`` string stream decoded, or absent (never raised).

        A UTF-8 BOM heading an 8-bit stream is re-attached as ``U+FEFF`` in the text, so
        the projection can reinstate it as the tolerated leading prelude (E6).
        """
        assert self._cfb is not None
        for prop_type in (mapi.PT_UNICODE, mapi.PT_STRING8):
            name = _stream_name(tag, prop_type)
            if cfb.lookup_entry(self._cfb.entries, name) is None:
                continue
            payload, status = cfb.read_stream(self._cfb, name)
            if status != cfb.FAULT_OK:
                return _Body(False, None, mapi.STREAM_FAULTS.get(status))
            prefix = ""
            if prop_type == mapi.PT_STRING8 and payload[:3] == b"\xef\xbb\xbf":
                payload, prefix = payload[3:], "\ufeff"
            text = self._decode(payload, prop_type)
            if text.text is None:
                return _Body(False, None, text.fault)
            return _Body(True, prefix + text.text, None)
        return _Body(False, None, None)

    def _read_transport(self) -> "_Body":
        return self._read_body(TRANSPORT_HEADERS)

    def _binary_body(self, tag: int) -> "tuple[bytes | None, str | None]":
        assert self._cfb is not None
        name = _stream_name(tag, mapi.PT_BINARY)
        if cfb.lookup_entry(self._cfb.entries, name) is None:
            return None, None
        payload, status = cfb.read_stream(self._cfb, name)
        if status != cfb.FAULT_OK:
            return None, mapi.STREAM_FAULTS.get(status)
        return payload, None

    def _read_rtf(self) -> "tuple[rtf.RtfResult, str | None]":
        """Turn 1b.8: read the ``0x1009`` stream and decode it (never raises).

        Returns the decode result and, separately, the CFB *chain* fault of the stream when
        there is one (the decode runs over whatever bytes the chain yielded). The container's
        own work counter is charged per output byte (D4).
        """
        assert self._cfb is not None
        name = _stream_name(BODY_RTF, mapi.PT_BINARY)
        payload, status = cfb.read_stream(self._cfb, name)
        result = rtf.decode(payload, work=self._cfb.work)
        fault = None if status == cfb.FAULT_OK else mapi.STREAM_FAULTS.get(
            status, mapi.FAULT_STREAM_OUT_OF_RANGE
        )
        return result, fault

    def _decode(self, payload: bytes, prop_type: int) -> "mapi.TextValue":
        assert self._message is not None
        if prop_type == mapi.PT_UNICODE:
            return mapi.decode_unicode(payload)
        return mapi.decode_string8(
            payload,
            internet_codepage=self._message.internet_cp,
            message_codepage=self._message.message_cp,
        )

    # --------------------------------------------------------- the structural lines

    def _structural_lines(
        self,
        plain: bool,
        html: bool,
        boundary: bytes,
        html_bytes: "bytes | None",
        *,
        mixed: bool = False,
        mixed_boundary: bytes = b"",
    ) -> list[bytes]:
        if mixed:
            # D1: a message with at least one attachment is a multipart/mixed whose first
            # child is the body. The top-level Content-Type line is still first (first-wins).
            return [
                b"MIME-Version: 1.0\r\n",
                b'Content-Type: multipart/mixed; boundary="' + mixed_boundary + b'"\r\n',
            ]
        if plain and html:
            return [
                b"MIME-Version: 1.0\r\n",
                b'Content-Type: multipart/alternative; boundary="' + boundary + b'"\r\n',
            ]
        if html:
            label = self._html_origin(html_bytes or b"").declared_charset
            return [
                b"MIME-Version: 1.0\r\n",
                f"Content-Type: text/html; charset={label}\r\n".encode("utf-8"),
                b"Content-Transfer-Encoding: binary\r\n",
            ]
        if plain:
            return [
                b"MIME-Version: 1.0\r\n",
                b"Content-Type: text/plain; charset=utf-8\r\n",
                b"Content-Transfer-Encoding: 8bit\r\n",
            ]
        return [
            b"MIME-Version: 1.0\r\n",
            b"Content-Type: text/plain; charset=us-ascii\r\n",
            b"Content-Transfer-Encoding: 7bit\r\n",
        ]

    def _html_leaf_header(self, html_bytes: bytes) -> bytes:
        label = self._html_origin(html_bytes).declared_charset
        return (
            f"Content-Type: text/html; charset={label}\r\n"
            "Content-Transfer-Encoding: binary\r\n\r\n"
        ).encode("utf-8")

    def _choose_boundary(self, *parts: bytes) -> bytes:
        """A deterministic boundary that occurs in none of ``parts`` (D5).

        Compared against each part separately: concatenating them would copy a large body
        for no reason (D10's memory budget).
        """
        # One pass over each part collects every number already taken, so the cost does not
        # grow with the number of candidates tried. ``candidate(n)`` occurs in a part exactly
        # when ``str(n)`` is a prefix of the digits following some occurrence of the base.
        taken: set[bytes] = set()
        for part in parts:
            for match in _BOUNDARY_USE.finditer(part):
                digits = match.group(1)
                taken.update(digits[:length] for length in range(1, len(digits) + 1))
        counter = 0
        while str(counter).encode("ascii") in taken:
            counter += 1
        return _BOUNDARY_BASE + str(counter).encode("ascii")

    # ------------------------------------------------------------ the transport rows

    def _transport_rows(self, text: str) -> list[tuple[bytes, SpanRow]]:
        assert self._cfb is not None
        name = self._stream_name_for(TRANSPORT_HEADERS)
        prop_type = mapi.PT_UNICODE if name.endswith("001F") else mapi.PT_STRING8
        raw, status = cfb.read_stream(self._cfb, name)
        if status != cfb.FAULT_OK:
            return []
        digest = sha256_hex(raw)
        utf16 = prop_type == mapi.PT_UNICODE
        # A UTF-8 BOM heads the *8-bit* transport stream when the fixture carries one; it
        # is projected as the leading prelude, so the rows that follow start after it.
        bom = 3 if (not utf16 and raw[:3] == b"\xef\xbb\xbf") else 0
        body = raw[bom:]
        stripped = self._decode(body, prop_type).trailing_nul
        payload = body[: len(body) - (2 if utf16 else 1)] if stripped else body
        byte_lines = _byte_lines(payload)
        rows: list[tuple[bytes, SpanRow]] = []
        utf16_cursor = 0
        for index, (char_offset, line) in enumerate(_line_spans(text)):
            if utf16:
                # Turn 1b.9 defect fix: the source is UTF-16LE, where a **non-BMP** code
                # point is two code units, so the byte span is the encoded line's length.
                # ``2 * len(line)`` is two bytes short per astral character and shifts every
                # later line's ``source_byte_offset`` (exposed by ``msg_non_bmp_text``).
                source_offset = utf16_cursor
                source_len = len(line.encode("utf-16-le"))
                utf16_cursor += source_len
            elif index < len(byte_lines):
                source_offset, source_len = byte_lines[index]
            else:  # pragma: no cover - the two splits always agree on LF
                source_offset, source_len = 0, len(payload)
            rows.append(
                (
                    line.encode("utf-8"),
                    SpanRow(
                        axis=ContainerStreamAxis.REENCODED,
                        source_stream=name,
                        source_byte_offset=bom + source_offset,
                        source_byte_len=source_len,
                        source_sha256=digest,
                        virtual_offset=0,
                        virtual_len=0,
                        decoded_char_offset=char_offset,
                        decoded_char_len=len(line),
                    ),
                )
            )
        return rows

    # ------------------------------------------------------------------- the rows

    def _stream_row(
        self, name: str, *, exact: bool, payload: bytes | None = None
    ) -> SpanRow:
        """A row for a CFB stream, keyed by its ``__substg1.0_...`` name (D3).

        ``payload`` lets a caller that has already read the stream hand the bytes over
        instead of reading them a second time (D10's memory budget).
        """
        assert self._cfb is not None
        if payload is None:
            payload, _status = cfb.read_stream(self._cfb, name)
        return SpanRow(
            axis=ContainerStreamAxis.STREAM,
            source_stream=name,
            source_byte_offset=0,
            source_byte_len=len(payload),
            source_sha256=sha256_hex(payload),
            virtual_offset=0,
            virtual_len=0,
            exact=exact,
        )

    def _reencoded_row(self, name: str, *, decoded: str) -> SpanRow:
        assert self._cfb is not None
        payload, _status = cfb.read_stream(self._cfb, name)
        return SpanRow(
            axis=ContainerStreamAxis.REENCODED,
            source_stream=name,
            source_byte_offset=0,
            source_byte_len=len(payload),
            source_sha256=sha256_hex(payload),
            virtual_offset=0,
            virtual_len=0,
            decoded_char_offset=0,
            decoded_char_len=len(decoded),
        )

    # -------------------------------------------------------------- the charsets

    def _html_origin(self, html_bytes: bytes) -> CharsetOrigin:
        assert self._message is not None
        text = mapi.decode_string8(
            html_bytes,
            internet_codepage=self._message.internet_cp,
            message_codepage=self._message.message_cp,
        )
        label, source = _label_of(text)
        return CharsetOrigin(used_charset=label, declared_charset=label, encoding_source=source)

    def _plain_origin(self) -> CharsetOrigin:
        prop = self._property(BODY_PLAIN)
        text = prop.text if prop is not None else None
        if text is not None and text.encoding_source in _ENCODING_SOURCES:
            source = _ENCODING_SOURCES[text.encoding_source]
        else:
            source = EncodingSource.DECLARED_CHARSET
        return CharsetOrigin(used_charset="utf-8", declared_charset="utf-8", encoding_source=source)

    # --------------------------------------------------------------- the attachments

    @staticmethod
    def _filename_ladder(row: "mapi.AttachmentRow") -> "tuple[str | None, str]":
        """D3's ladder: the long name over the short name over the display name.

        The first value that is present and non-empty wins; its rung (``long``/``short``/
        ``display``/``none``) is recorded. The property text is kept verbatim.
        """
        for rung, value in (
            ("long", row.filename_long),
            ("short", row.filename_short),
            ("display", row.filename_display),
        ):
            if value is not None and value.text:
                return value.text, rung
        return None, "none"

    def _build_attachment_facts(
        self,
    ) -> "tuple[tuple[AttachmentFact, ...], list[bytes | None]]":
        """Read every attachment row and build its fact (D2-D6); returns the payloads too."""
        assert self._cfb is not None and self._message is not None
        rows = mapi.read_attachments(
            self._cfb,
            internet_codepage=self._message.internet_cp,
            message_codepage=self._message.message_cp,
            max_rows=MAX_ATTACHMENTS,
        )
        self._attachment_rows = rows
        facts: list[AttachmentFact] = []
        payloads: "list[bytes | None]" = []
        depth_gaps: list[ContainerGap] = []
        for position, row in enumerate(rows):
            raw, source = self._filename_ladder(row)
            size: "int | None" = None
            digest: "str | None" = None
            fault = row.fault
            leaf_stream = f"synthetic:attachment:{position + 1}"
            payload: "bytes | None" = None
            if row.method == mapi.METHOD_BY_VALUE:
                if row.data_stream is None:
                    fault = fault or mapi.FAULT_STREAM_ABSENT
                else:
                    leaf_stream = f"{row.name}/{row.data_stream}"
                    payload, status = cfb.read_stream(self._cfb, leaf_stream)
                    if status == cfb.FAULT_OK:
                        size = len(payload)
                        digest = sha256_hex(payload)
                    else:
                        payload = None
                        fault = fault or mapi.STREAM_FAULTS.get(
                            status, mapi.FAULT_STREAM_OUT_OF_RANGE
                        )
            summary: "EmbeddedSummary | None" = None
            tree: "str | None" = None
            if row.method == mapi.METHOD_EMBEDDED_MESSAGE and row.embedded is not None:
                summary = EmbeddedSummary(
                    message_class=row.embedded.message_class or "absent",
                    has_transport_headers=row.embedded.has_transport_headers,
                    subject=row.embedded.subject,
                    recipient_count=row.embedded.recipient_count,
                    attachment_count=row.embedded.attachment_count,
                )
                tree = _storage_tree_sha256(self._cfb, f"{row.name}/{EMBEDDED_STORAGE_NAME}")
                nested = row.embedded.nested_embedded_index
                if nested is not None:
                    depth_gaps.append(
                        ContainerGap(GAP_EMBEDDED_DEPTH_CAP, f"{position + 2}>{nested}")
                    )
            facts.append(
                AttachmentFact(
                    index=position,
                    method=row.method,
                    filename_raw=raw,
                    filename_source=source,
                    mime_tag=row.mime_tag.text if row.mime_tag is not None else None,
                    cid=row.cid.text if row.cid is not None else None,
                    hidden=row.hidden,
                    inline=row.inline,
                    size=size,
                    sha256=digest,
                    embedded_summary=summary,
                    storage_tree_sha256=tree,
                    fault=fault,
                    source_stream=leaf_stream,
                )
            )
            payloads.append(payload)
        self._depth_cap_gaps = tuple(depth_gaps)
        return tuple(facts), payloads

    def _attachment_headers(self, fact: AttachmentFact) -> bytes:
        """The synthetic ``Content-*`` line block for one attachment leaf (D2/D3/D4)."""
        media = _leaf_media_type(fact.mime_tag)
        lines = [f"Content-Type: {media}\r\n"]
        disposition = "inline" if fact.inline else "attachment"
        if fact.filename_raw is not None:
            lines.append(
                f"Content-Disposition: {disposition}; {_filename_parameter(fact.filename_raw)}\r\n"
            )
        else:
            lines.append(f"Content-Disposition: {disposition}\r\n")
        if fact.cid is not None:
            cid = _header_text_of(fact.cid)
            if not (cid.startswith("<") and cid.endswith(">")):
                cid = f"<{cid}>"
            lines.append(f"Content-ID: {cid}\r\n")
        lines.append("Content-Transfer-Encoding: binary\r\n")
        lines.append("\r\n")
        return "".join(lines).encode("utf-8")

    def _attachment_gaps(self) -> "list[ContainerGap]":
        """The attachment-level gaps (D4/D5): the unsupported methods, the faults, the cap."""
        gaps: list[ContainerGap] = []
        for fact in self.attachment_facts:
            method = fact.method
            if method is not None and method not in (
                mapi.METHOD_BY_VALUE,
                mapi.METHOD_EMBEDDED_MESSAGE,
                mapi.METHOD_OLE,
            ):
                gaps.append(
                    ContainerGap(GAP_ATTACHMENT_METHOD_UNSUPPORTED, f"{fact.index}:{method}")
                )
            if fact.fault is not None:
                gaps.append(
                    ContainerGap(GAP_STREAM_TRUNCATED, f"attach:{fact.index}:{fact.fault}")
                )
                if self.status_outcome is None:
                    self.status_outcome = StatusOutcome(
                        status=Status.TRUNCATED, reason=_fault_reason(fact.fault)
                    )
        gaps.extend(self._depth_cap_gaps)
        return gaps

    # ---------------------------------------------------------- the D8 conflict

    def _header_conflict(self, transport_text: "str | None") -> "str | None":
        """The ``0x0037`` property against the ``0x007D`` ``Subject`` field (D8), or ``None``."""
        if transport_text is None:
            return None
        subject = self._property(PROP_SUBJECT)
        if subject is None or subject.text is None or subject.text.text is None:
            return None
        header_subject: "str | None" = None
        for line in transport_text.split("\n"):
            if line.lower().startswith("subject:"):
                header_subject = line[len("subject:") :].rstrip("\r").lstrip(" \t")
                break
        if header_subject is None or header_subject == subject.text.text:
            return None
        return subject.text.text

    # ---------------------------------------------------- the message facts (D1/D3-D5)

    def _message_facts(self, transport_text: "str | None") -> MessageFacts:
        """The MAPI-side facts about the message, beside the headers (D1)."""
        assert self._message is not None
        return MessageFacts(
            subject=self._subject_fact(transport_text),
            sender=self._sender_fact(),
            recipients=tuple(
                self._recipient_fact(row) for row in self._message.recipients
            ),
            times=self._time_facts(),
        )

    @staticmethod
    def _text_of(tag: int, properties: "Sequence[mapi.Property]") -> "str | None":
        """The decoded text of the first property with ``tag``, or ``None`` (D3-D5)."""
        for prop in properties:
            if prop.tag == tag:
                return prop.text.text if prop.text is not None else None
        return None

    def _subject_fact(self, transport_text: "str | None") -> SubjectFact:
        prop = self._property(PROP_SUBJECT)
        property_text = prop.text.text if prop is not None and prop.text is not None else None
        property_fault = prop.fault if prop is not None else None
        header_text = self._header_subject(transport_text)
        if header_text is not None:
            canonical = "transport_header"
        elif property_text is not None:
            canonical = "mapi_property"
        else:
            canonical = None
        return SubjectFact(property_text, property_fault, header_text, canonical, canonical)

    @staticmethod
    def _header_subject(transport_text: "str | None") -> "str | None":
        """The ``0x007D`` ``Subject:`` field text verbatim (D3), or ``None``."""
        if transport_text is None:
            return None
        for line in transport_text.split("\n"):
            if line.lower().startswith("subject:"):
                return line[len("subject:") :].rstrip("\r")
        return None

    def _sender_fact(self) -> SenderFact:
        assert self._message is not None
        properties = self._message.properties
        return SenderFact(
            name=self._text_of(PROP_SENDER_NAME, properties),
            address_type=self._text_of(PROP_SENDER_ADDRESS_TYPE, properties),
            address=self._text_of(PROP_SENDER_EMAIL, properties),
            smtp_address=self._text_of(PROP_SENDER_SMTP, properties),
            value_source="mapi_property",
        )

    def _recipient_fact(self, row: "mapi.RecipientRow") -> RecipientFact:
        return RecipientFact(
            kind=row.kind,
            kind_raw=row.kind_raw,
            display_name=row.display_name.text if row.display_name is not None else None,
            address=self._text_of(PROP_RECIPIENT_EMAIL, row.properties),
            address_type=row.address_type,
            address_type_raw=row.address_type_raw,
            smtp_address=self._text_of(PROP_RECIPIENT_SMTP, row.properties),
            fault=row.fault,
            value_source="mapi_property",
        )

    def _time_facts(self) -> "tuple[TimeFact, ...]":
        """The present ``PT_SYSTIME`` time properties, in ascending tag order (D7)."""
        rows: list[TimeFact] = []
        for tag in TIME_TAGS:
            prop = self._property(tag)
            if prop is None or prop.prop_type != mapi.PT_SYSTIME or prop.fault is not None:
                continue
            if not isinstance(prop.value, int) or prop.value_hex is None:
                continue
            rows.append(TimeFact(f"{tag:04x}", prop.value_hex, _filetime_utc(prop.value)))
        return tuple(rows)

    def _publish_message_facts(self) -> None:
        """The two flat key families in ``container_facts`` (D6/D7)."""
        facts = self.message_facts
        if facts.recipients:
            self._facts["recipient_count"] = str(len(facts.recipients))
        if self.attachment_facts:
            self._facts["attachment_count"] = str(len(self.attachment_facts))
        for row in facts.times:
            self._facts[f"time.{row.tag_hex}.filetime_hex"] = row.filetime_hex
            self._facts[f"time.{row.tag_hex}.utc"] = row.utc

    # ------------------------------------------------- the four D8 observations

    def _observation_gaps(self) -> "list[ContainerGap]":
        """``mapi``'s message-level observations as gaps, in ``OBSERVATION_IDS`` order."""
        assert self._message is not None
        message = self._message
        attachment_unknown = tuple(
            sorted({pair for row in self._attachment_rows for pair in row.unknown_tags})
        )
        gaps: list[ContainerGap] = []
        for observation in mapi.OBSERVATION_IDS:
            if observation == mapi.MSG_PROPERTY_TAG_UNKNOWN:
                if observation not in message.observations and not attachment_unknown:
                    continue
            elif observation not in message.observations:
                continue
            if observation == mapi.MSG_CLASS_NOT_IPM_NOTE:
                continue  # the class gate's own, emitted where the gate stops (1b.5)
            if observation == mapi.MSG_PROPERTY_TAG_UNKNOWN:
                detail = ",".join(sorted(set(message.unknown_tags) | set(attachment_unknown)))
            elif observation == mapi.MSG_NAMED_PROPERTY_UNRESOLVED:
                detail = ",".join(message.named_tags)
            elif observation == mapi.MSG_CODEPAGE_UNRESOLVED_LADDER_USED:
                detail = ""
            else:
                detail = self._recipient_table_detail(message)
            gaps.append(ContainerGap(observation, detail))
        return gaps

    @staticmethod
    def _recipient_table_detail(message: "mapi.MapiMessage") -> str:
        """``declared=<n> rows=<n>`` for a count disagreement, else the row/table fault."""
        declared = message.declared_recipient_count
        rows = message.recipients
        if declared is not None and declared != len(rows):
            return f"declared={declared} rows={len(rows)}"
        for row in rows:
            if row.fault is not None:
                return row.fault
        return ""
