"""Turn 0.2 skeleton walker over the container interface (build spec, Turn 0.2).

What this is, exactly: a **skeleton**. Per part it measures the raw byte span,
the headers span, the body span, the declared and used CTE/charset and
``fallback_fired``, and it accounts for the preamble and epilogue as their own
regions -- nothing else. It does **not** segment quotes, classify attachments,
route to siblings, build threads, render headers, match terms or read a CFB
file; every such section is recorded as ``unknown(not_built_in_phase0)``, never
as an absence and never as a guessed value.

Measured facts this is built on (``docs/design/email-spike.md``): stdlib ``email``
gives no raw byte offsets and never round-trips CRLF bytes (c01/c02/c04), so the
walker owns a small raw-header scanner over the raw bytes and stdlib is never
re-serialized to recover a span; defects and ``decode=True`` disagree (b02), so
the decode chain is recorded here rather than trusted from stdlib; unknown CTE
falls back to the raw payload **silently** in stdlib (d03), which this walker
records as ``body.decode_fallback_used``. A fold (obs-fold) is ONE field; a
non-blank line that is neither ``name: value`` nor a fold becomes its own
paragraph with ``parse_status: unknown`` and gap ``headers.malformed_line``, and
the header region does **not** end (D2 fail-open).

``errors="replace"`` is never the normal decode path -- it destroys byte
round-trip. The charset decision is a deterministic ladder (declared charset ->
all-ASCII -> strict UTF-8 -> strict windows-1252); only when no rung decodes
strictly is a replacement decode taken, and it is recorded as
``body.decode_destroyed_bytes``.

Part identity is content-addressed (:mod:`emailextract.ids`); the ``1.2.3``
``path`` recorded here is an explicitly non-stable locator (D12), never an id.

Turn 1.5c: the structural caps (``walk(container, *, limits=None)``)
--------------------------------------------------------------------

``walk`` takes the caller's :class:`~emailextract.parse.Limits` as a keyword. ``None``
means **unbounded** and exists only so the Phase 0 callers, the frozen corpus and every
test that predates the caps read exactly the bytes they always read; the entry point
(``parse``, wired in Turn 1.9) always passes a ``Limits``.

A cap hit is recorded with the vocabulary that already exists: the closed
:data:`emailextract.model.REASON_TABLE` ``skipped`` reason of the cap, on the accounted
bytes it stopped, plus the walker's own "unread, and here is why" entry. Concretely, and
this is the whole channel:

* the skipped bytes become **one** :class:`Region` whose ``kind`` *is* the closed cap
  reason (``size_cap``, ``total_size_cap``, ``depth_cap``, ``part_count_cap``,
  ``header_bytes_cap``), whose ``path`` is the locator of the part the cap stopped and
  whose ``span`` is the exact byte range. Regions still tile the message exactly, so the
  no-silent-drop gate needs no change to know about them.
* one :class:`UnknownSection` goes on :attr:`WalkResult.unknown_sections` with
  ``section`` set to that same locator and ``value = unknown(reason_id)``.

No new reason id, no new record, no exception and no ``Truncation``: a cap hit is a
*built* observation. ``cap_id`` is the reason id (the model's own convention,
``CapRecord(cap_id="depth_cap", ...)``), the cap value is the caller's ``Limits`` field
and the declared size is the skipped region's span length -- so a run that hits two caps
records both, and the triple a later turn puts on ``RunRecord.caps`` is reconstructible
from the result and the ``Limits`` that produced it. Phase 1 has no document to hang a
status on, and adding a field to ``WalkResult`` would move the behaviour ledger's
``contracts`` fingerprint (``tools/behavior_ledger.contract_records()`` hashes this
module's dataclasses), which this turn may not do.

A message made of delimiter lines can hold hundreds of thousands of parts, so the parts a
cap leaves unread are not all listed. The first :data:`MAX_UNREAD_PARTS` of a message get
their own entry as above. After that, the rest of a multipart's parts are **one** region and
one entry: the reason is ``part_count_cap`` (``depth_cap`` when they are too deep to
descend into), the span runs from the first folded part to the end of the last one (the
delimiter lines between them included) and the locator is the first folded part's with a
``+`` appended (``1.2001+``: that part and every later sibling). Nothing is unaccounted.

The boundary rule is one rule for all five caps: **a value equal to the cap is allowed,
one over is a hit**.
"""

from __future__ import annotations

import base64
import binascii
import codecs
import quopri
import re
from array import array
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final, Mapping

from .container import Container, source_key_of, span_lookup as _span_lookup_of
from .ids import (
    NOT_BUILT_IN_PHASE0,
    RawSpan,
    content_hash,
    part_id,
    sha256_hex,
    source_part_id,
)
from .model import ContainerKind, DecodeChain, EncodingSource, TriState, TriValue
from . import parse

__all__ = [
    "CAP_LIMIT_FIELDS",
    "CAP_REASONS",
    "CAP_REASON_DEPTH",
    "CAP_REASON_HEADER_BYTES",
    "CAP_REASON_PART_COUNT",
    "CAP_REASON_SIZE",
    "CAP_REASON_TOTAL_SIZE",
    "CFB_CAP_REASONS",
    "DECODE_CHUNK",
    "PartShape",
    "RawHeaderField",
    "Region",
    "UnknownSection",
    "MAIL_CODECS",
    "MAX_UNREAD_PARTS",
    "WORK",
    "WalkResult",
    "WorkCounter",
    "decode_mail",
    "header_fields_at",
    "leading_prelude",
    "mail_codec",
    "walk",
]

#: The sections this skeleton does not build. Each is recorded ``unknown`` with
#: the reason id ``not_built_in_phase0`` -- the honesty rule: nothing here may
#: report a status or a field for input it has not read, and nothing may look
#: like an absence.
UNBUILT_SECTIONS: tuple[str, ...] = (
    "quote_segmentation",
    "attachment_classification",
    "sibling_routing",
    "thread_edges",
    "header_text",
    "flag_hits",
)

#: Named gap ids (design registry, ``docs/design/email-extraction-design.md``).
GAP_HEADERS_MALFORMED_LINE = "headers.malformed_line"
GAP_BODY_HEADERS_ONLY = "body.headers_only"
GAP_BODY_NO_BOUNDARY_FOUND = "body.no_boundary_found"
GAP_BODY_BOUNDARY_DISAGREEMENT = "body.boundary_disagreement"
GAP_BODY_PREAMBLE_BYTES = "body.preamble_bytes"
GAP_BODY_EPILOGUE_BYTES = "body.epilogue_bytes"
GAP_BODY_DECODE_FALLBACK_USED = "body.decode_fallback_used"
GAP_BODY_DECODE_DESTROYED_BYTES = "body.decode_destroyed_bytes"

_FOLD_PREFIXES = (b" ", b"\t")
_NAME_STOP = 58  # ':' -- RFC 5322 ftext is %d33-57 / %d59-126
#: The tolerated leading prelude (decision 14): a UTF-8 BOM and an mbox ``From `` line.
_UTF8_BOM = b"\xef\xbb\xbf"
_MBOX_PREFIX = b"From "
_TEXT_LADDER = ("us-ascii", "utf-8", "windows-1252")

# ------------------------------------------------------------- the caps (1.5c)

#: The five closed cap reason ids -- ``model.REASON_TABLE[Status.SKIPPED]``, spelled here
#: as their own names so a test can prove the two sets are equal rather than restate one.
CAP_REASON_SIZE: Final[str] = "size_cap"
CAP_REASON_TOTAL_SIZE: Final[str] = "total_size_cap"
CAP_REASON_DEPTH: Final[str] = "depth_cap"
CAP_REASON_PART_COUNT: Final[str] = "part_count_cap"
CAP_REASON_HEADER_BYTES: Final[str] = "header_bytes_cap"

#: The closed cap reasons, in the model's own order: a cap hit is one of these, never a
#: new id and never a dotted one.
CAP_REASONS: Final[tuple[str, ...]] = (
    CAP_REASON_SIZE,
    CAP_REASON_TOTAL_SIZE,
    CAP_REASON_DEPTH,
    CAP_REASON_PART_COUNT,
    CAP_REASON_HEADER_BYTES,
)

#: The ``Limits`` field each cap reason is the hit of: **the cap value a reader records is
#: always the caller's own**, never a module default (there is none: ``Limits`` has no
#: defaults). This is also the map from a recorded reason back to its ``CapRecord``
#: ``cap_value_bytes``.
CAP_LIMIT_FIELDS: Final[Mapping[str, str]] = {
    CAP_REASON_SIZE: "max_decoded_part_bytes",
    CAP_REASON_TOTAL_SIZE: "max_decoded_total_bytes",
    CAP_REASON_DEPTH: "max_depth",
    CAP_REASON_PART_COUNT: "max_parts",
    CAP_REASON_HEADER_BYTES: "max_header_bytes",
}

#: How many parts a cap left unread get their own entry before the rest of a multipart is
#: folded into one (see the module docstring). Not a ``Limits`` field: it bounds what is
#: written down about the unread parts, not what is read.
MAX_UNREAD_PARTS: Final[int] = 1000

#: The three CFB cap reasons (Turn 1b.1). They join ``REASON_TABLE[Status.SKIPPED]``
#: but **not** :data:`CAP_REASONS`: they are the CFB reader's own caps, enforced by
#: ``cfb.check_caps`` (Turn 1b.3), not by the walker, and their ``Limits`` fields live
#: in a separate ``CfbLimits``/observations channel the container publishes (D1: the
#: walker's ``Limits`` does **not** grow, so ``limits_fingerprint`` is unmoved). The
#: walker records the observation (point 6) and never measures a virtual length for one.
CFB_CAP_REASON_SECTOR_COUNT: Final[str] = "sector_count_cap"
CFB_CAP_REASON_DIRECTORY_ENTRIES: Final[str] = "directory_entries_cap"
CFB_CAP_REASON_DIFAT_CHAIN_LENGTH: Final[str] = "difat_chain_length_cap"

CFB_CAP_REASONS: Final[tuple[str, ...]] = (
    CFB_CAP_REASON_SECTOR_COUNT,
    CFB_CAP_REASON_DIRECTORY_ENTRIES,
    CFB_CAP_REASON_DIFAT_CHAIN_LENGTH,
)

#: The chunk of input bytes the bounded decoders read at a time (item 4). Base64 groups
#: are decoded as they complete and quoted-printable is cut at a boundary no escape or
#: line ending spans, so the streamed decode of a part *under* the cap equals the
#: whole-buffer decode byte for byte, and a part *over* it never expands past the cap.
DECODE_CHUNK: Final[int] = 8192

#: One line terminator: ``CRLF``, a lone ``CR`` or a lone ``LF``. One search finds the next
#: one, so a message that never uses one of the two bytes is not rescanned per line.
_TERMINATOR: Final[re.Pattern[bytes]] = re.compile(rb"\r\n|\r|\n")

#: The single hex digits, as one-byte ``bytes``: a quoted-printable ``=XX`` escape's second
#: and third bytes, used to keep a decode chunk boundary out of an escape.
_HEX_DIGITS: Final[tuple[bytes, ...]] = tuple(bytes([byte]) for byte in b"0123456789abcdef")


class WorkCounter:
    """A deterministic work counter -- the linearity seam (never a clock).

    :data:`WORK` is the walker's own instance. A test resets it, walks, and reads it back:
    ``WORK.reset(); walk(...); steps = WORK.count()``. The count is a pure function of the
    bytes read and the caps applied -- no timing, no environment -- so a linearity claim
    ("doubling the hostile input less than doubles the steps") is reproducible.
    """

    __slots__ = ("steps",)

    def __init__(self) -> None:
        self.steps = 0

    def reset(self) -> None:
        self.steps = 0

    def add(self, count: int = 1) -> None:
        self.steps += count

    def count(self) -> int:
        return self.steps


#: The walker's work counter (the linearity seam). Swappable by a test.
WORK: Final[WorkCounter] = WorkCounter()


class _WalkState:
    """One walk's mutable cap state: the caller's ``limits`` and what the caps stopped.

    Not a record: nothing here is serialized and nothing here is a contract. ``limits`` is
    ``None`` for the unbounded walk (see the module docstring). ``decoded_total`` is the
    running sum of decoded body bytes across the message (``max_decoded_total_bytes``), and
    ``caps`` collects the ``unknown(reason)`` entries that join
    :attr:`WalkResult.unknown_sections`.
    """

    __slots__ = ("caps", "decoded_total", "limits", "unread_parts")

    def __init__(self, limits: parse.Limits | None) -> None:
        self.limits = limits
        self.decoded_total = 0
        self.unread_parts = 0
        self.caps: list[UnknownSection] = []


def _part_count_allows(limits: parse.Limits | None, emitted: int) -> bool:
    """The ``max_parts`` test: a part count equal to the cap is allowed, one over is a hit."""
    return limits is None or emitted < limits.max_parts


def _header_bytes_allows(limits: parse.Limits | None, length: int) -> bool:
    """The ``max_header_bytes`` test: a region equal to the cap is allowed, one over is a hit."""
    return limits is None or length <= limits.max_header_bytes


def _depth_allows(limits: parse.Limits | None, depth: int) -> bool:
    """The ``max_depth`` test: a nesting depth equal to the cap is allowed, one over is a hit."""
    return limits is None or depth <= limits.max_depth


def _decode_budget(state: _WalkState) -> tuple[int | None, str | None]:
    """The decoded-byte budget for the next leaf and the cap a stop would be a hit of.

    ``(None, None)`` for the unbounded walk. Otherwise the budget is the tighter of the
    part's own cap and what is left of the message-wide cap, and the *reason* is the cap
    that is tighter (a tie is the part's own cap, ``size_cap``: it is the part-local
    reading). A message whose total is exactly reached leaves a budget of 0, so a later
    part with any decoded bytes at all is skipped with ``total_size_cap``.
    """
    limits = state.limits
    if limits is None:
        return None, None
    remaining = limits.max_decoded_total_bytes - state.decoded_total
    if limits.max_decoded_part_bytes <= remaining:
        return limits.max_decoded_part_bytes, CAP_REASON_SIZE
    return remaining, CAP_REASON_TOTAL_SIZE


def _cap_hit(
    regions: list[Region],
    caps: list[UnknownSection],
    reason: str,
    locator: str,
    span: RawSpan,
) -> None:
    """Record one cap hit: the accounted bytes and the walker's unread-and-why entry.

    The region's ``kind`` is the closed cap reason, so the reason rides the bytes it
    applies to and the regions still tile the message exactly; the ``UnknownSection``
    carries the same reason as a ``TriValue`` on the walker's own channel. Nothing is
    dropped and nothing is guessed: the bytes are accounted, and the reason is recorded.
    """
    regions.append(Region(reason, locator, RawSpan(span.offset, span.length, locator)))
    caps.append(
        UnknownSection(
            section=locator, value=TriValue(state=TriState.UNKNOWN, reason_id=reason)
        )
    )


@dataclass(frozen=True)
class RawHeaderField:
    """One raw header field, with its verbatim spans (D2).

    ``parse_status`` is ``ok`` for a parsed ``name: value`` field and
    ``unknown`` for a non-blank line that is neither a field nor a fold -- such a
    line becomes its own paragraph (``name`` empty, ``raw_value`` the line), the
    header region does not end, and the gap ``headers.malformed_line`` is
    recorded on the part. ``raw_value`` is the verbatim value bytes, folds kept,
    decoded latin-1 (a lossless byte->str mapping; the raw message is the source
    of truth).
    """

    ordinal: int
    name: str
    raw_value: str
    parse_status: str
    name_span: RawSpan
    value_span: RawSpan
    raw_span: RawSpan


@dataclass(frozen=True)
class PartShape:
    """What the skeleton measures for one part: spans, decode chain, gaps.

    ``part_id`` is content-addressed (container hash + raw span + content hash);
    ``path`` is the ``1.2.3`` locator and is explicitly non-stable (D12).
    ``decode_chain.declared_*`` comes from the headers, ``used_*`` from the
    decode that actually ran; ``body_sha256`` is over the transfer-decoded body
    bytes (``None`` for a multipart, whose bytes are its children's regions).
    """

    path: str
    part_id: str
    parent_path: str | None
    content_type: str | None
    raw_span: RawSpan
    headers_span: RawSpan
    body_span: RawSpan
    header_fields: list[RawHeaderField] = field(default_factory=list)
    decode_chain: DecodeChain = field(default_factory=DecodeChain)
    encoding_source: EncodingSource | None = None
    body_sha256: str | None = None
    gaps: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Region:
    """One accounted byte region (D9 no-silent-drop).

    ``kind`` is ``headers`` (a part's header block, its closing blank line
    included), ``body`` (a leaf body), ``preamble`` / ``epilogue`` (a multipart's
    own accounted bytes), ``delimiter`` (a boundary line, its preceding CRLF
    attached per RFC 2046) or ``prelude`` (the tolerated leading BOM / mbox line,
    decision 14). The regions tile the raw message exactly.
    """

    kind: str
    path: str
    span: RawSpan


@dataclass(frozen=True)
class UnknownSection:
    """A section this turn does not build: ``unknown(reason_id)``, never absent."""

    section: str
    value: TriValue

    def __post_init__(self) -> None:
        if not self.section:
            raise ValueError("unknown_section.section must be non-empty")
        if self.value.state is not TriState.UNKNOWN or not self.value.reason_id:
            raise ValueError("unknown_section.value must be unknown with its reason id")


@dataclass(frozen=True)
class WalkResult:
    """Everything the skeleton measured, and the honest boundary of what it did not."""

    container_kind: ContainerKind
    container_hash: str
    container_facts: dict[str, str]
    parts: list[PartShape]
    regions: list[Region]
    unknown_sections: list[UnknownSection]
    total_bytes: int


def walk(container: Container, *, limits: parse.Limits | None = None) -> WalkResult:
    """Measure ``container``: parts, spans, decode chains, accounted regions.

    ``limits`` is the caller's :class:`~emailextract.parse.Limits`, or ``None`` for the
    **unbounded** walk (tests, fixtures and the Phase 0 callers; the entry point always
    passes a ``Limits``). Each cap it hits is recorded as the closed ``skipped`` reason of
    the cap on the accounted bytes it stopped, plus the walker's own unread-and-why entry
    -- see the module docstring. A cap hit never raises and never produces a part that
    looks complete.
    """
    raw = container.raw_bytes()
    container_id = container.container_hash()
    table = _span_lookup_of(container)
    parts: list[PartShape] = []
    regions: list[Region] = []
    state = _WalkState(limits)
    _walk_part(
        raw, container_id, RawSpan(0, len(raw), "1"), "1", None, parts, regions, state, 1, table
    )
    unknowns = [
        UnknownSection(
            section, TriValue(state=TriState.UNKNOWN, reason_id=NOT_BUILT_IN_PHASE0)
        )
        for section in UNBUILT_SECTIONS
    ]
    unknowns.extend(state.caps)
    return WalkResult(
        container_kind=container.kind,
        container_hash=container_id,
        container_facts=container.container_facts(),
        parts=parts,
        regions=regions,
        unknown_sections=unknowns,
        total_bytes=len(raw),
    )


# ----------------------------------------------------------------- the charsets

# A charset label comes from the sender. Python's codec registry holds more than character
# sets: ``punycode`` decodes in quadratic time, ``raw_unicode_escape``/``unicode_escape`` can
# yield lone surrogates, and others are not text encodings at all. Only the character sets
# listed here are decoded; every other label is treated exactly like an unknown one (the
# recorded fallback ladder, so the bytes are still read and nothing is dropped). ``utf-7`` is
# a real (legacy) mail charset and stays, but a decode that yields a lone surrogate is
# refused: such text cannot be written as UTF-8.

_NAMES: Final[tuple[str, ...]] = (
    "ascii", "utf-8", "utf-8-sig", "utf-7",
    "utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-le", "utf-32-be",
    *(f"iso8859-{n}" for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16)),
    *(f"cp{n}" for n in range(1250, 1259)),
    *(
        f"cp{n}"
        for n in (
            "037", 273, 424, 437, 500, 720, 737, 775, 850, 852, 855, 856, 857, 858, 860, 861,
            862, 863, 864, 865, 866, 869, 874, 875, 932, 949, 950, 1006, 1026, 1125, 1140,
        )
    ),
    "koi8-r", "koi8-u", "koi8-t", "kz1048", "ptcp154", "tis-620", "hp-roman8",
    "mac-arabic", "mac-croatian", "mac-cyrillic", "mac-farsi", "mac-greek", "mac-iceland",
    "mac-latin2", "mac-roman", "mac-romanian", "mac-turkish",
    "big5", "big5hkscs", "gb2312", "gbk", "gb18030", "hz", "johab",
    "euc-jp", "euc-jis-2004", "euc-jisx0213", "euc-kr",
    "shift-jis", "shift-jis-2004", "shift-jisx0213",
    "iso2022-jp", "iso2022-jp-1", "iso2022-jp-2", "iso2022-jp-2004", "iso2022-jp-3",
    "iso2022-jp-ext", "iso2022-kr",
)


def _canonical_names() -> frozenset[str]:
    found: set[str] = set()
    for name in _NAMES:
        try:
            found.add(codecs.lookup(name).name)
        except LookupError:  # a codec this interpreter does not ship
            continue
    return frozenset(found)


#: The canonical codec names a message's charset label may resolve to.
MAIL_CODECS: Final[frozenset[str]] = _canonical_names()

_SURROGATE: Final[re.Pattern[str]] = re.compile("[\ud800-\udfff]")


def mail_codec(label: str) -> str | None:
    """The canonical codec name for ``label``, or ``None`` when it is not a mail charset."""
    try:
        name = codecs.lookup(label).name
    except (LookupError, ValueError, TypeError):
        return None
    return name if name in MAIL_CODECS else None


def decode_mail(data: bytes, label: str) -> str:
    """``data`` decoded strictly under ``label``.

    Raises ``LookupError`` for a label that is not a mail charset and ``UnicodeDecodeError`` /
    ``ValueError`` for bytes that do not decode, or decode to a lone surrogate.
    """
    codec = mail_codec(label)
    if codec is None:
        raise LookupError(f"not a mail charset: {label[:80]!r}")
    text = data.decode(codec, "strict")
    if codec == "utf-7" and _SURROGATE.search(text):
        raise ValueError("utf-7 decoded to a lone surrogate")
    return text


# --------------------------------------------------------------------- lines


def leading_prelude(raw: bytes, start: int) -> tuple[int, int]:
    """``(bom_bytes, mbox_bytes)`` for the tolerated leading prelude (decision 14).

    A UTF-8 BOM (``EF BB BF``) at ``start`` and/or an mbox ``From `` envelope line (a first
    line starting with ``From `` and terminated by LF or CRLF, after the optional BOM) is a
    leading **prelude**: its own region, so spans still tile exactly, and the header scan
    starts after it. The mbox line must be terminated -- a ``From `` prefix at EOF with no
    line ending is not an envelope line. This is the one definition both the walker and
    :mod:`emailextract.headers` use.
    """
    bom = len(_UTF8_BOM) if raw[start : start + len(_UTF8_BOM)] == _UTF8_BOM else 0
    position = start + bom
    mbox = 0
    if raw[position : position + len(_MBOX_PREFIX)] == _MBOX_PREFIX:
        newline = raw.find(b"\n", position)
        if newline != -1:
            mbox = newline + 1 - position
    return bom, mbox


def _iter_lines(raw: bytes, start: int, end: int):
    """Yield ``(line_start, content_end, term_end)`` over ``[start, end)``.

    ``content`` is the line without its terminator; the terminator is ``CRLF``,
    ``LF`` or ``CR``, and a last line at EOF may have none. Each line read is one step
    on :data:`WORK`, so a test can state what a hostile input costs (a boundary storm is
    one pass: linear in the lines, never quadratic in the delimiters).
    """
    position = start
    while position < end:
        WORK.add()
        match = _TERMINATOR.search(raw, position, end)
        if match is None:
            yield position, end, end
            return
        cut, after = match.span()
        yield position, cut, after
        position = after


def iter_lines(raw: bytes, start: int, end: int):
    """The **public** name of the one line model (decision 8): :func:`_iter_lines`.

    The quote splitter, the ``>``-depth counter, the offset map and the quote rules all
    consume this model and no other -- it lives here, once, and
    :mod:`emailextract.text` re-exports it rather than copying it. A lone CR is a line
    terminator, CRLF is one terminator, LF is one; ``str.splitlines``/``bytes.splitlines``
    are **forbidden** for body text (they also break on form feed, vertical tab, U+2028 and
    -- after decoding -- U+0085).
    """
    return _iter_lines(raw, start, end)


def header_fields_at(
    raw: bytes, start: int, end: int, *, value_codec: str = "latin-1"
) -> tuple[list[RawHeaderField], list[str]]:
    """The raw-header scanner (spike c01: stdlib offers no byte offsets at all).

    Returns the ordered fields -- duplicates kept, identity by ordinal, one
    field per obs-fold chain -- and the gap ids the scan recorded. A non-blank
    line that is neither ``name: value`` nor a fold becomes its own paragraph
    with ``parse_status: unknown`` (D2) and the scan continues fail-open.

    ``value_codec`` (Turn 1b.1, section 9) is the byte->str mapping for the field's
    name and raw value; the default ``"latin-1"`` is the current expression verbatim,
    so the ``.eml`` path is byte-identical. A ``.msg`` projection passes ``"utf-8"``
    (its virtual header bytes are UTF-8) so ``raw_value`` carries the real text.
    """
    fields: list[RawHeaderField] = []
    gaps: list[str] = []
    open_field: dict | None = None

    def flush() -> None:
        nonlocal open_field
        if open_field is None:
            return
        fields.append(
            RawHeaderField(
                ordinal=len(fields),
                name=open_field["name"],
                raw_value=raw[open_field["value_start"] : open_field["content_end"]].decode(
                    value_codec
                ),
                parse_status="ok",
                name_span=RawSpan(open_field["name_start"], open_field["name_len"], ""),
                value_span=RawSpan(
                    open_field["value_start"], open_field["content_end"] - open_field["value_start"], ""
                ),
                raw_span=RawSpan(
                    open_field["line_start"], open_field["term_end"] - open_field["line_start"], ""
                ),
            )
        )
        open_field = None

    for line_start, content_end, term_end in _iter_lines(raw, start, end):
        content = raw[line_start:content_end]
        if content == b"":
            break  # the empty line ends the region (the caller already excludes it)
        if content[:1] in _FOLD_PREFIXES and open_field is not None:
            open_field["content_end"] = content_end
            open_field["term_end"] = term_end
            continue
        name_bytes, value_start = _split_field(content, line_start)
        if name_bytes is not None:
            flush()
            open_field = {
                "name": name_bytes.decode(value_codec),
                "name_start": line_start,
                "name_len": len(name_bytes),
                "value_start": value_start,
                "line_start": line_start,
                "content_end": content_end,
                "term_end": term_end,
            }
            continue
        flush()
        gaps.append(GAP_HEADERS_MALFORMED_LINE)
        fields.append(
            RawHeaderField(
                ordinal=len(fields),
                name="",
                raw_value=content.decode(value_codec),
                parse_status="unknown",
                name_span=RawSpan(line_start, 0, ""),
                value_span=RawSpan(line_start, content_end - line_start, ""),
                raw_span=RawSpan(line_start, term_end - line_start, ""),
            )
        )
    flush()
    return fields, gaps


def _split_field(content: bytes, line_start: int) -> tuple[bytes | None, int]:
    """``(name bytes, value start)`` for a ``name: value`` line, else ``(None, 0)``."""
    colon = content.find(b":")
    if colon <= 0:
        return None, 0
    name = content[:colon]
    if any(byte < 33 or byte > 126 or byte == _NAME_STOP for byte in name):
        return None, 0
    return name, line_start + colon + 1


def _header_value(
    fields: list[RawHeaderField], raw: bytes, name: str, *, value_codec: str = "latin-1"
) -> str | None:
    wanted = name.lower()
    for item in fields:
        if item.parse_status == "ok" and item.name.lower() == wanted:
            return raw[item.value_span.offset : item.value_span.end].decode(value_codec)
    return None


def _split_headers_body(raw: bytes, start: int, end: int) -> tuple[RawSpan, RawSpan, list[str]]:
    """Headers span (its closing empty line included), body span, gaps.

    No empty line at all means the message is headers-to-EOF (spike a04: stdlib
    takes this silently): the whole span is headers, the body is empty, and the
    gap ``body.headers_only`` is recorded.
    """
    for line_start, _content_end, term_end in _iter_lines(raw, start, end):
        if raw[line_start:_content_end] == b"":
            return RawSpan(start, term_end - start, ""), RawSpan(term_end, end - term_end, ""), []
    return RawSpan(start, end - start, ""), RawSpan(end, 0, ""), [GAP_BODY_HEADERS_ONLY]


# ------------------------------------------------------------- content types


def _split_params(value: str) -> tuple[str, dict[str, str]]:
    """Media type and parameters, quotes respected (a ``;`` inside a quoted
    boundary parameter is not a separator)."""
    pieces: list[str] = []
    current = ""
    quoted = False
    escaped = False
    for char in value:
        if escaped:
            current += char
            escaped = False
        elif char == "\\" and quoted:
            current += char
            escaped = True
        elif char == '"':
            quoted = not quoted
            current += char
        elif char == ";" and not quoted:
            pieces.append(current)
            current = ""
        else:
            current += char
    pieces.append(current)
    media = pieces[0].strip().lower()
    params: dict[str, str] = {}
    for piece in pieces[1:]:
        if "=" not in piece:
            continue
        key, _, raw_param = piece.partition("=")
        key = key.strip().lower()
        raw_param = raw_param.strip()
        if len(raw_param) >= 2 and raw_param[0] == '"' and raw_param[-1] == '"':
            raw_param = raw_param[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        if key and key not in params:
            params[key] = raw_param
    return media, params


# ----------------------------------------------------------------- the walk


#: The explicit stack's work items (Turn 1.11). ``_walk_part`` used to call itself to descend into
#: a nested multipart child; now it drains a list instead, so the walk over the parts tree is
#: iterative. ``_VISIT`` runs one part's own measurements and pushes the items its subtree owes; the
#: other three append exactly what the recursion appended at the same point.
_VISIT: Final[str] = "visit"
_REGION: Final[str] = "region"
_PART: Final[str] = "part"
_CAP: Final[str] = "cap"


def _part_shape_id(
    container_id: str,
    raw: bytes,
    span: RawSpan,
    span_lookup: Mapping[tuple[int, int], object] | None,
) -> str:
    """One part's content-addressed id (point 2): source-keyed when a span table is present.

    With no span table (every ``.eml`` container) the default branch is the current
    expression, verbatim: ``part_id(container_id, span, content_hash(span.slice(raw)))``.
    With a span table the part is addressed by its source row, so the id does not depend on
    the projection's framing length (C2).
    """
    if span_lookup is None:
        return part_id(container_id, span, content_hash(span.slice(raw)))
    row = span_lookup.get((span.offset, span.length))
    if row is None:
        return part_id(container_id, span, content_hash(span.slice(raw)))
    return source_part_id(container_id, source_key_of(row), row.source_sha256)  # type: ignore[attr-defined]


def _walk_part(
    raw: bytes,
    container_id: str,
    span: RawSpan,
    path: str,
    parent_path: str | None,
    parts: list[PartShape],
    regions: list[Region],
    state: _WalkState,
    depth: int,
    span_lookup: Mapping[tuple[int, int], object] | None = None,
) -> None:
    """Walk one part and its subtree -- the recursion, drained as an explicit stack.

    The behaviour is the recursive walker's byte for byte: an item pushed *later* is emitted
    *earlier*, so a multipart node pushes its trailing delimiter and epilogue, then each child's
    ``(delimiter, child)`` pair in reverse, and the loop pops them back into the recursion's append
    order. ``tests/test_walk_iterative.py`` proves the equivalence against the frozen recursive
    reference in ``tests/support/legacy_walk.py`` over every committed fixture and a seeded tree
    corpus. The one departure: past :data:`MAX_UNREAD_PARTS` unread parts the rest of a multipart
    is folded into one region.
    """
    stack: list[tuple[str, object]] = [(_VISIT, (span, path, parent_path, depth))]
    while stack:
        action, item = stack.pop()
        if action == _VISIT:
            _walk_visit(raw, container_id, item, parts, regions, state, stack, span_lookup)
        elif action == _REGION:
            regions.append(item)  # type: ignore[arg-type]
        elif action == _PART:
            parts.append(item)  # type: ignore[arg-type]
        else:  # _CAP: the reason, the locator and the accounted span
            reason, locator, cap_span = item  # type: ignore[misc]
            state.unread_parts += 1
            _cap_hit(regions, state.caps, reason, locator, cap_span)


def _walk_visit(
    raw: bytes,
    container_id: str,
    item: object,
    parts: list[PartShape],
    regions: list[Region],
    state: _WalkState,
    stack: list[tuple[str, object]],
    span_lookup: Mapping[tuple[int, int], object] | None = None,
) -> None:
    """One part's own measurements, and the items its subtree still owes the stack."""
    span, path, parent_path, depth = item  # type: ignore[misc]
    limits = state.limits
    WORK.add()
    if not _part_count_allows(limits, len(parts)):
        # Beyond the part cap: the part is not emitted, and its bytes are accounted as one
        # unread region. Checked first, so nothing of the part is read to decide it.
        state.unread_parts += 1
        _cap_hit(regions, state.caps, CAP_REASON_PART_COUNT, path, span)
        return
    headers, body, gaps = _split_headers_body(raw, span.offset, span.end)
    prelude_span = None
    header_start = span.offset
    if path == "1":
        bom, mbox = leading_prelude(raw, span.offset)
        prelude_len = bom + mbox
        if prelude_len:
            prelude_span = RawSpan(span.offset, prelude_len, path)
            header_start = span.offset + prelude_len
            headers, body, gaps = _split_headers_body(raw, header_start, span.end)
    if prelude_span is not None:
        regions.append(Region("prelude", path, prelude_span))

    if not _header_bytes_allows(limits, headers.length):
        # The header region is over the cap: it is not parsed field by field, the whole
        # part is skipped and its bytes are one unread region (the prelude, if any, was
        # already accounted, so the region starts at the headers).
        state.unread_parts += 1
        _cap_hit(
            regions,
            state.caps,
            CAP_REASON_HEADER_BYTES,
            path,
            RawSpan(header_start, span.end - header_start, path),
        )
        return

    # Parsed only now: one field object per line of an over-cap header region would cost
    # hundreds of times its size before the cap dropped it.
    fields, field_gaps = header_fields_at(raw, header_start, headers.end)
    gaps.extend(field_gaps)

    content_type_value = _header_value(fields, raw, "content-type")
    media, params = _split_params(content_type_value) if content_type_value else ("", {})
    content_type = media or None
    declared_cte = _header_value(fields, raw, "content-transfer-encoding")
    declared_charset = params.get("charset")

    is_multipart = media.startswith("multipart/") and body.length > 0
    if is_multipart:
        boundary = params.get("boundary")
        raw_boundary = boundary.encode("latin-1", errors="replace") if boundary else b""
        segments = _segment(raw, body, raw_boundary) if raw_boundary else None
        if segments is None:
            gaps.append(GAP_BODY_NO_BOUNDARY_FOUND)
            is_multipart = False
        else:
            preamble, delimiters, chunks, epilogue, _closed, segment_gaps = segments
            gaps.extend(segment_gaps)
            if preamble.length:
                gaps.append(GAP_BODY_PREAMBLE_BYTES)
            if epilogue.length:
                gaps.append(GAP_BODY_EPILOGUE_BYTES)
            regions.append(Region("headers", path, headers))
            if preamble.length:
                regions.append(Region("preamble", path, preamble))
            parts.append(
                PartShape(
                    path=path,
                    part_id=_part_shape_id(container_id, raw, span, span_lookup),
                    parent_path=parent_path,
                    content_type=content_type,
                    raw_span=span,
                    headers_span=headers,
                    body_span=body,
                    header_fields=fields,
                    decode_chain=DecodeChain(
                        declared_cte=_norm_cte(declared_cte),
                        declared_charset=declared_charset,
                    ),
                    gaps=_dedup(gaps),
                )
            )
            # The recursion emitted each child's delimiter region and then descended into it; the
            # stack is LIFO, so push the subtree's tail first and each ``(delimiter, child)`` pair
            # in reverse. Popping then replays the recursion's append order exactly: delimiter,
            # child subtree, delimiter, child subtree, ..., trailing delimiter, epilogue.
            if epilogue.length:
                stack.append((_REGION, Region("epilogue", path, epilogue)))
            for tail in reversed(delimiters[len(chunks) :]):
                stack.append((_REGION, Region("delimiter", path, tail)))
            listed = _listed_children(state, len(chunks), len(parts), depth + 1)
            if listed < len(chunks):
                # Too many parts left to list one by one: from here to the end of the last
                # one is a single unread region (popped after the delimiter in front of it).
                first, last = chunks[listed], chunks[len(chunks) - 1]
                locator = f"{path}.{listed + 1}+"
                folded = RawSpan(first.offset, last.end - first.offset, locator)
                reason = (
                    CAP_REASON_PART_COUNT
                    if _depth_allows(limits, depth + 1)
                    else CAP_REASON_DEPTH
                )
                stack.append((_CAP, (reason, locator, folded)))
                stack.append((_REGION, Region("delimiter", path, delimiters[listed])))
            for index in range(listed - 1, -1, -1):
                chunk = chunks[index]
                child_span = RawSpan(chunk.offset, chunk.length, f"{path}.{index + 1}")
                if not _depth_allows(limits, depth + 1):
                    # Deeper than the nesting cap: the child is not descended into at all,
                    # and its bytes (the delimiters around it are accounted separately) are
                    # one unread region.
                    stack.append((_CAP, (CAP_REASON_DEPTH, child_span.locator, child_span)))
                else:
                    stack.append((_VISIT, (child_span, child_span.locator, path, depth + 1)))
                stack.append((_REGION, Region("delimiter", path, delimiters[index])))
            return

    if not is_multipart:
        regions.append(Region("headers", path, headers))
        # A view over the body, not a copy: the leaf payload is sliced from the raw bytes only
        # when a decode actually needs a buffer (base64/quoted-printable, or the text ladder),
        # so a 40 MiB pass-through attachment never materialises a second copy of itself (E4).
        payload = memoryview(raw)[body.offset : body.end]
        budget, cap_reason = _decode_budget(state)
        used_cte, decoded, cte_fired, cte_gap = _decode_cte(payload, declared_cte, limit=budget)
        if decoded is None:
            # A cap stopped the decode: the part is SKIPPED, never truncated. Its decoded
            # size is not computed past the cap, its content sha256 is unknown (the
            # walker's existing idiom for a body it did not read: ``None``), no decode gap
            # is recorded and the bytes are accounted as one unread region -- the cap
            # region *is* the body region, so nothing is counted twice.
            _cap_hit(regions, state.caps, cap_reason, path, body)
            used_cte, cte_fired, cte_gap = None, False, None
            used_charset, encoding_source, charset_fired, charset_gap = None, None, False, None
        else:
            state.decoded_total += len(decoded)
            # A charset belongs to TEXT: a part with no Content-Type is text/plain by default
            # (RFC 2045), and anything else (a pdf, a png, an office zip) is bytes with no
            # charset. Running the text ladder over a binary part reported a windows-1252
            # reading and a false body.decode_destroyed_bytes for content that was never text.
            if content_type is None or content_type.lower().startswith("text/"):
                # The ladder decodes, so it needs a bytes buffer: materialise only here.
                used_charset, encoding_source, charset_fired, charset_gap = _charset_ladder(
                    decoded if isinstance(decoded, bytes) else bytes(decoded), declared_charset
                )
            else:
                used_charset, encoding_source, charset_fired, charset_gap = None, None, False, None
            regions.append(Region("body", path, body))
        if cte_gap:
            gaps.append(cte_gap)
        if charset_gap:
            gaps.append(charset_gap)
        parts.append(
            PartShape(
                path=path,
                part_id=_part_shape_id(container_id, raw, span, span_lookup),
                parent_path=parent_path,
                content_type=content_type,
                raw_span=span,
                headers_span=headers,
                body_span=body,
                header_fields=fields,
                decode_chain=DecodeChain(
                    declared_cte=_norm_cte(declared_cte),
                    declared_charset=declared_charset,
                    used_cte=used_cte,
                    used_charset=used_charset,
                    fallback_fired=cte_fired or charset_fired,
                ),
                encoding_source=encoding_source,
                body_sha256=None if decoded is None else sha256_hex(decoded),
                gaps=_dedup(gaps),
            )
        )


def _dedup(gaps: list[str]) -> list[str]:
    seen: list[str] = []
    for gap in gaps:
        if gap not in seen:
            seen.append(gap)
    return seen


def _norm_cte(declared: str | None) -> str | None:
    return declared.strip().lower() if declared else None


def _listed_children(state: _WalkState, children: int, emitted: int, depth: int) -> int:
    """How many of a multipart's ``children`` parts, from the first, are walked one by one.

    Each of them either becomes a part or takes one of the :data:`MAX_UNREAD_PARTS` entries,
    so a message whose caps leave no more than that many parts unread is listed in full.
    """
    limits = state.limits
    if limits is None:
        return children
    room = max(0, MAX_UNREAD_PARTS - state.unread_parts)
    if _depth_allows(limits, depth):
        room += max(0, limits.max_parts - emitted)
    return min(children, room)


class _Spans(Sequence):
    """Spans held as two integer arrays; a :class:`RawSpan` is built when one is read.

    A multipart body can be almost all delimiter lines, and one object per line costs
    hundreds of times the line.
    """

    __slots__ = ("ends", "starts")

    def __init__(self, starts: memoryview, ends: memoryview) -> None:
        self.starts = starts
        self.ends = ends

    def __len__(self) -> int:
        return len(self.starts)

    def __getitem__(self, index):
        if isinstance(index, slice):
            return _Spans(self.starts[index], self.ends[index])
        start = self.starts[index]
        return RawSpan(start, self.ends[index] - start, "")


def _segment(
    raw: bytes, body: RawSpan, boundary: bytes
) -> tuple[RawSpan, Sequence[RawSpan], Sequence[RawSpan], RawSpan, bool, list[str]] | None:
    """Split a multipart body into preamble, delimiter regions, chunks, epilogue.

    Returns ``None`` when the declared boundary never appears. The CRLF that
    precedes a delimiter line is attached to the delimiter (RFC 2046), so the
    regions tile the body exactly. A missing close delimiter is recorded as
    ``body.boundary_disagreement`` (the declared grammar is not what the bytes
    say) and the tail runs to the end of the body; nothing is guessed. Delimiter
    lines after the first close delimiter are part of the epilogue.
    """
    starts = array("q")
    ends = array("q")
    closed = False
    marker = b"--" + boundary
    # One line is held at a time, plus the one before it: a list of every line costs far more
    # memory than the body itself.
    previous: tuple[int, int, int] | None = None
    for line in _iter_lines(raw, body.offset, body.end):
        line_start, content_end, term_end = line
        before, previous = previous, line
        if closed or not raw.startswith(marker, line_start, content_end):
            continue
        content = raw[line_start:content_end]
        rest = content[2 + len(boundary) :]
        if rest == b"" or rest.strip(b" \t") == b"":
            is_close = False
        elif rest.startswith(b"--") and rest[2:].strip(b" \t") == b"":
            is_close = True
        else:
            continue
        region_start = line_start
        if before is not None:
            _prev_start, prev_content_end, prev_term_end = before
            if prev_term_end == line_start and prev_content_end < prev_term_end:
                region_start = prev_content_end
        if ends and region_start < ends[-1]:
            # Two adjacent delimiters (an empty part): the line ending in front of this one is
            # already inside the previous delimiter's region, so the part between them is empty
            # and nothing is attached twice. Without this the regions overlap and the chunk's
            # length goes negative.
            region_start = ends[-1]
        starts.append(region_start)
        ends.append(term_end)
        closed = is_close
    if not starts:
        return None
    gaps: list[str] = []
    preamble = RawSpan(body.offset, starts[0] - body.offset, "")
    found = len(starts)
    if closed:
        children = found - 1
        epilogue = RawSpan(ends[-1], body.end - ends[-1], "")
    else:
        children = found
        starts.append(body.end)  # where the last part ends
        epilogue = RawSpan(body.end, 0, "")
        gaps.append(GAP_BODY_BOUNDARY_DISAGREEMENT)
    # Views, not copies: a part runs from one delimiter's end to the next one's start.
    begins, stops = memoryview(starts), memoryview(ends)
    delimiters = _Spans(begins[:found], stops[:found])
    chunks = _Spans(stops[:children], begins[1 : children + 1])
    return preamble, delimiters, chunks, epilogue, closed, gaps


# ------------------------------------------------------------------ decoding


def _decode_cte(
    payload: bytes | memoryview, declared: str | None, *, limit: int | None = None
) -> tuple[str | None, "bytes | memoryview | None", bool, str | None]:
    """Transfer decoding, recording the chain instead of trusting stdlib.

    No declared CTE means the RFC default ``7bit`` (identity). An unknown CTE is
    stdlib's *silent* raw-payload fallback (spike d03) -- here it is recorded:
    ``used_cte = None``, ``fallback_fired``, gap ``body.decode_fallback_used``.

    ``limit`` is the **caller's** decoded-byte budget for this part (item 4), or ``None``
    for the unbounded walk: ``None`` decodes the whole payload exactly as Phase 0 always
    has (so the frozen corpus cannot move), while a number decodes it in ``DECODE_CHUNK``
    -byte chunks and stops the moment the decoded count would exceed the budget -- a
    base64 or quoted-printable bomb is never expanded past the cap. A stopped decode
    returns ``used_cte = None`` and ``decoded = None``: the part is *skipped*, so the
    caller records the cap and never reports a body, not even a prefix, as the part's.

    The default ``None`` is the unbounded reading every caller that predates the caps
    (``emailextract.text`` re-decodes a part's body for its own text projection) already
    had, and is what it keeps: a caller that never sees a limit cannot change.
    """
    if declared is None:
        cte: str | None = "7bit"
    else:
        cte = declared.strip().lower()
    if cte == "x-base64":
        # The legacy alias of base64 in wide use: the same alphabet. Decoded as base64, with the
        # declared name kept verbatim in ``declared_cte``.
        cte = "base64"
    if cte in ("7bit", "8bit", "binary"):
        if limit is not None and len(payload) > limit:
            return None, None, False, None
        return cte, payload, False, None
    if cte == "quoted-printable":
        if limit is None:
            return "quoted-printable", quopri.decodestring(bytes(payload)), False, None
        decoded, stopped = _quoted_printable_bounded(bytes(payload), limit)
        if stopped:
            return None, None, False, None
        return "quoted-printable", decoded, False, None
    if cte == "base64":
        buffer = bytes(payload)
        if limit is None:
            try:
                compact = b"".join(buffer.split())
                return "base64", base64.b64decode(compact, validate=True), False, None
            except (binascii.Error, ValueError):
                return None, buffer, True, GAP_BODY_DECODE_FALLBACK_USED
        try:
            decoded, stopped = _base64_bounded(buffer, limit)
        except (binascii.Error, ValueError):
            # The same rejection the whole-string ``validate=True`` decode makes: the bytes
            # are not base64, so the raw payload is the recorded fallback reading.
            if len(buffer) > limit:
                return None, None, False, None
            return None, buffer, True, GAP_BODY_DECODE_FALLBACK_USED
        if stopped:
            return None, None, False, None
        return "base64", decoded, False, None
    if limit is not None and len(payload) > limit:
        return None, None, False, None
    return None, payload, True, GAP_BODY_DECODE_FALLBACK_USED


def _base64_bounded(payload: bytes, limit: int) -> tuple[bytes, bool]:
    """``(decoded, stopped)``: the base64 payload decoded in ``DECODE_CHUNK``-byte chunks.

    Whitespace is dropped and complete 4-byte groups are decoded as they arrive (so the
    groups stay aligned across a chunk boundary), and the loop stops as soon as the decoded
    count exceeds ``limit`` -- so a base64 bomb is never expanded past the cap, and
    ``stopped`` says the part is skipped rather than decoded. It raises ``binascii.Error``
    on exactly the input ``base64.b64decode(compact, validate=True)`` rejects over the
    whole string: a compact length that is not a multiple of 4, or padding that is not on
    the last group.
    """
    out = bytearray()
    carry = b""
    held = b""
    for start in range(0, len(payload), DECODE_CHUNK):
        WORK.add()
        chunk = carry + b"".join(payload[start : start + DECODE_CHUNK].split())
        whole = len(chunk) - len(chunk) % 4
        for position in range(0, whole, 4):
            group = chunk[position : position + 4]
            if held:
                if b"=" in held:
                    raise binascii.Error("padding is not on the last group")
                out.extend(base64.b64decode(held, validate=True))
                if len(out) > limit:
                    return bytes(out), True
            held = group
        carry = chunk[whole:]
    if held:
        out.extend(base64.b64decode(held, validate=True))
    if carry:
        out.extend(base64.b64decode(carry, validate=True))
    return bytes(out), len(out) > limit


def _quoted_printable_bounded(payload: bytes, limit: int) -> tuple[bytes, bool]:
    """``(decoded, stopped)``: the QP payload decoded in ``DECODE_CHUNK``-byte chunks.

    Quoted-printable decoding is local -- an ``=XX`` escape or a line ending is at most
    three bytes -- so the payload is cut only at a boundary no escape and no CRLF spans.
    The chunks' decodes therefore concatenate to the whole payload's decode, and the loop
    stops as soon as the decoded count exceeds ``limit``.
    """
    out = bytearray()
    end = len(payload)
    start = 0
    while start < end:
        WORK.add()
        cut = _qp_chunk_end(payload, start, min(start + DECODE_CHUNK, end))
        out.extend(quopri.decodestring(payload[start:cut]))
        if len(out) > limit:
            return bytes(out), True
        start = cut
    return bytes(out), False


def _qp_chunk_end(payload: bytes, start: int, cut: int) -> int:
    """The first boundary at or after ``cut`` that no escape and no line ending straddles.

    A boundary is safe when the byte before it is neither ``=`` nor ``\\r`` and the two
    bytes before it are not ``=<hex>``; walking forward at most two bytes lands on one.
    """
    end = len(payload)
    while cut < end:
        if payload[cut - 1 : cut] in (b"=", b"\r") or (
            payload[cut - 2 : cut - 1] == b"=" and payload[cut - 1 : cut].lower() in _HEX_DIGITS
        ):
            cut += 1
            continue
        break
    return cut


def _charset_ladder(
    body: bytes, declared_charset: str | None
) -> tuple[str | None, EncodingSource | None, bool, str | None]:
    """The deterministic charset ladder (D13); never statistical, never chardet.

    Rungs run strictly. Only when no rung decodes is a replacement decode taken,
    and that lossy decode is recorded as ``body.decode_destroyed_bytes`` with
    ``encoding_source = fallback`` -- it is never the normal path, because it
    destroys byte round-trip.
    """
    if not body:
        return "us-ascii", EncodingSource.ASCII, False, None
    fallback_fired = False
    if declared_charset:
        try:
            decode_mail(body, declared_charset)
            return declared_charset, EncodingSource.DECLARED_CHARSET, False, None
        except (LookupError, UnicodeDecodeError, ValueError):
            # ValueError: a name the codec registry refuses outright (a NUL in it)
            # is the same state as an unknown name -- the rung is not usable.
            fallback_fired = True
    if all(byte < 128 for byte in body):
        return "us-ascii", EncodingSource.ASCII, fallback_fired, (
            GAP_BODY_DECODE_FALLBACK_USED if fallback_fired else None
        )
    for rung in ("utf-8", "windows-1252"):
        try:
            body.decode(rung, "strict")
            source = (
                EncodingSource.UTF8_STRICT if rung == "utf-8" else EncodingSource.WINDOWS_1252
            )
            return rung, source, fallback_fired, (
                GAP_BODY_DECODE_FALLBACK_USED if fallback_fired else None
            )
        except UnicodeDecodeError:
            continue
    body.decode("windows-1252", "replace")  # the recorded last resort, never the normal path
    return (
        "windows-1252",
        EncodingSource.FALLBACK,
        True,
        GAP_BODY_DECODE_DESTROYED_BYTES,
    )
