# Changelog

All notable changes to `email-extract`. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased

### Every body view, for search

* New `body_views()` (`BodyViews`, `BodyViewText`, `BODY_VIEWS_VERSION` 1): every body view of a
  message with its line table, the one `body_text` returns marked `selected`, and the parts the
  walker skipped in `unread_parts`. A `text/html` view's text keeps element boundaries, so words in
  neighbouring blocks stay apart. `body_text`, the digest and the frozen HTML projection are
  unchanged; this change moved no other version.

### Memory bound for messages made of boundary lines

`EMAIL_PARSER_VERSION` 3. A message is walked as before unless its caps leave more than 1,000 parts
unread (`walk.MAX_UNREAD_PARTS`).

* Past that, the rest of a multipart is one cap region and one `RunRecord.caps` row
  (`part_count_cap`, or `depth_cap`) instead of one per part. Its locator ends in `+`
  (`1.2000+`: that part and every later sibling) and its size covers them all. The number of
  parts folded is not recorded.
* Splitting a multipart holds two integers per delimiter line. A header region over
  `max_header_bytes` is no longer parsed into fields first. Neither changes any output.

### Input robustness

See `docs/input-robustness-fixes.md`. Ordinary messages read as before; what changed is listed there.
Versions moved: `DECODE_CHAIN_VERSION` 4, `QUOTE_RULES_VERSION` 6, `BODY_TEXT_VERSION` 2,
`ATTACHMENT_ACCESSOR_VERSION` 3, `MSG_PROJECTION_VERSION` 3, `CFB_VERSION` 2, `MSG_READER_VERSION` 2.

* A header or filename that decoded to a lone surrogate no longer ends a directory ingest; a file that
  cannot be stored is a `skipped(extractor_error)` row.
* Only mail charsets are decoded; `punycode`, `raw_unicode_escape` and the like fall back.
* HTML text is no longer cut at 16 levels or 1,000 elements.
* Quote boundaries, RFC 2231 continuation indexes, line scanning, `.msg` shared sectors and
  attachment counts are bounded.
* An empty or unreadable filename no longer fails the document.
* `.msg` transport headers with no final line ending no longer swallow the body.
* One attachment that cannot be read no longer fails the message.
* `ingest_path` records FIFOs, devices, symlink loops and unrepresentable names as
  `skipped(file_unreadable)` instead of hanging or aborting.
* Line-heavy bodies use far less memory (large bodies of short lines take about twice as long);
  the `.msg` boundary search is linear.
* New `safe_filename()` for the untrusted attachment filename. Error text no longer repeats paths or
  long sender values. No version stamp moved for this group.

### Changed

* **`iter_attachment_payloads` refuses more of what it cannot return as the file** (`ATTACHMENT_ACCESSOR_VERSION`
  `1` -> `2`; the accessor's answer changes for unchanged message bytes). No new reason id and no record
  shape moved:
  * a `.msg` attachment that is not stored by value (by reference 2/3/4, an embedded message 5, OLE 6) is
    refused `msg.attachment_method_unsupported` (detail `"<index>:<method>"`) instead of returned as a
    zero-byte payload;
  * a payload whose transfer decode fell back to the raw text (damaged base64, an unknown
    `Content-Transfer-Encoding`) is refused `decode_failed` instead of returned;
  * a `.msg` attachment whose stream could not be read is refused `extractor_error`, the fault in `detail`,
    instead of returned as a zero-byte payload;
  * a `.msg` attachment with no attach-method property (`0x3705`) is refused
    `msg.attachment_method_unsupported`, detail `"<index>:none"`, instead of returned as a zero-byte payload.

  Only the **transfer** decode makes a payload "not the file": a text attachment whose charset did not decode
  (declared `utf-8` over cp1252 bytes, an unknown charset name, bytes cp1252 leaves undefined) is returned
  with its exact bytes, as before. Not changed, on purpose: base64 with missing padding is still refused
  `decode_failed` and quoted-printable damage is still not detected. An empty `Content-Transfer-Encoding`, `7-bit`, `8-bit` and
  their `;`-suffixed forms are returned as identity; the manifest's decode chain still records the fallback.

  Not detected, and still returned as a payload: a `.msg` stream shorter than its stated length, an `.eml`
  part with no empty line after its headers, and the cut-off last part of a truncated multipart.

  The accessor changes leave the manifest unchanged. The behavior ledger gains `attachment_payloads` `2|corpus:N` lines equal to the
  `1|corpus:N` ones (that component fingerprints the `.eml` corpus, which none of these reach).

### Added

* **`attachment_payloads_msg`**, a behavior-ledger component keyed by `ATTACHMENT_ACCESSOR_VERSION` that
  fingerprints `iter_attachment_payloads` over the committed `.msg` corpus, so the `.msg` refusals are pinned
  and not only tested. `attachment_payloads` stays over the `.eml` corpus, so none of its recorded lines moves.
  Its history starts at "2": the version-1 answer for a `.msg` was the defect.

### Fixed

* **A by-value `.msg` attachment is always one attachment** (`MSG_PROJECTION_VERSION` `1` -> `2`). A
  `multipart/*` mime tag (for example a clear-signed `smime.p7m`) used to drop it from the manifest and the
  payloads, or replace it with its inner parts; a tag with no media type could drop it too. Such tags are now
  projected as `application/octet-stream`, so these messages' manifests change.
* **Control characters in a `.msg` attachment's mime tag or Content-ID** are removed before they are written
  into the projected headers, so a CR or LF can no longer add headers or move into the payload.
* **`x-base64` is decoded as base64** (`DECODE_CHAIN_VERSION` `2` -> `3`; owner-approved 2026-12-24). It was
  an unknown transfer encoding: the raw text was kept and `fallback_fired` set. `declared_cte` still records
  the name as sent. Every document store key moves with the version; `tests/golden/eml_golden.json` is
  re-recorded and the `walk` and `decode_chain` ledger components gain their "3" lines.

## 0.2.0 (2026-10-16)

The **Phase 1b `.msg` reader**: an Outlook/OLE-CFB message is read into the same `EmailDocument`
the `.eml` path produces. Everything stays deterministic -- no LLM, no clock, no network, no
third-party runtime dependency beyond `docextract-core`.

### What it delivers

* **The `.msg` reader** (`emailextract/cfb.py`, `emailextract/mapi.py`, `emailextract/msgcontainer.py`):
  the package's own [MS-CFB] primitives (header, DIFAT/FAT, directory, per-stream chains, the
  eight-class sector accounting), the MAPI property tables (`001E`/`001F`/multi-valued), the string
  ladder with both code pages, the class gate, the recipient and attachment rows, and a projection
  of the message into **one virtual RFC 822 container** with a span table back to the CFB streams --
  read by the same walker as `.eml`, not a second one.
* **The message-level facts** (`emailextract/evals/l1.py`): subject, sender, recipients (from the
  directory, never a declared count), the time properties, the layout facts and the
  attachment/embedded-message facts, each measured and pinned by a hand-typed sidecar.
* **The RTF minimum** (`emailextract/rtf.py`): `0x1009` is decompressed (LZFu and uncompressed
  `MELA`, header and CRC checked) and recorded; no RTF body view is produced.
* **The Phase 1b evidence**: the Phase 1b gap gate, the hostile-`.msg` run inventory, the scope
  guard (no `olefile` import, no real message anywhere) and the three behavior-ledger components
  `cfb`, `msg_reader` and `msg_projection`, each keyed over the committed `.msg` corpus.

### Versions

| constant | value | note |
|---|---|---|
| `OUTPUT_SCHEMA_VERSION` | `6` | moved from `5` in Turn 1b.1 (`stream_ref`/`embedded` null keys) |
| `CFB_VERSION` | `1` | new: the CFB primitives |
| `MSG_READER_VERSION` | `1` | new: the MAPI layer |
| `MSG_PROJECTION_VERSION` | `1` | new: the virtual framing |
| `EMAIL_PARSER_VERSION` | `2` | **unmoved**: Phase 1b changes no `.eml` behaviour |

The three new constants are behavior-ledger keys, not projection stamps: they enter no
`RunRecord`, no `limits_fingerprint` and no document key, so no `.eml` artifact moves.

### What it is not

Not threading and not time reconciliation (`TimeEvent` is Phase 3); not embedded-message recursion
(`children_axis` is Phase 2); not RTF-to-text; not a `.msg` writer; not `.pst`/`.ost`/`.oft`/TNEF;
not a verifier of signed or encrypted mail (the class is recorded, the body is not opened). The
`.msg` evidence is a **synthetic** corpus: no real message has been read, and every tag outside the
first eleven spike files is public-spec only until the probes P1-P6 are run.

### Fixed

* **`ingest_path` ingests `.msg`.** The directory-ingest entry point
  (`emailextract/ingest.py::_container_for`) handed `MsgContainer` a `MemoryMaterial`, which its
  `__init__` refuses, so directory ingest of any `.msg` raised `TypeError` and aborted the run;
  the `cfb_msg` branch now passes the bytes. Fixed in Turn 1b.10c, with the `.msg` ingest tests in
  `tests/test_ingest_msg.py` and the hostile run driving the entry point itself.

## 0.1.0 (2026-10-07)

The first public release: the **Phase 1 `.eml` parser** and the oracle that measures it. Everything
is deterministic -- no LLM, no clock, no network, no third-party runtime dependency beyond
`docextract-core`.

### What it delivers

* **The header projection** (`headers`): the raw fields with their verbatim spans, RFC 2047 encoded
  words, RFC 2231 parameters, and the decoded values as tri-states (`value` / `absent` / `unknown`,
  each `unknown` carrying a closed reason id).
* **Address and date readings** (`headers.addresses`, `headers.date`) as sparse, state-typed rows.
* **Per-part text** and the two body views: the plain view and an HTML projection with a
  node-to-span map, both as `body.text`, `body.cid_refs` and the view levels.
* **Quote boundaries and view levels** (`quote_boundaries`, `view_levels`): text and DOM families,
  each boundary carrying its rule id, kind, span, ordinal and prefix depth.
* **The attachment manifest** (`attachments`): occurrences with a raw and a decoded filename, a cid,
  a size, a sha256, a type verdict and a decorative hint -- a hostile filename is recorded verbatim
  and never used as a path.
* **`EmailDocument`** -- one self-contained, strictly-codec'd record per message -- plus the
  content-addressed store (`document_store`, `store_document`, `read_document`), the ingest manifest
  (`ingest_path`, `read_manifest`) and `resolve_span` for citing a view span back to raw bytes.
* **The caps and the security posture** (`Limits`, `Limits.untrusted()`): five enforced caps, each
  recorded as an accounted region and a `CapRecord`; nothing raises on input content; nothing is
  fetched.
* **The oracle and the gates**: `python -m emailextract.evals` runs the phase-1 L1 comparison, the
  no-silent-drop gate, the phase-1 gap gate and the phase-1 exit accounting over the committed
  corpus.

### Versions

The record is stamped by the constants in `emailextract/versions.py`; a reader needs them to know
what a record means.

| constant | value |
|---|---|
| `OUTPUT_SCHEMA_VERSION` | `5` |
| `EMAIL_PARSER_VERSION` | `2` |
| `DECODE_CHAIN_VERSION` | `2` |
| `QUOTE_RULES_VERSION` | `5` |
| `TEXTPART_VERSION` | `1` |
| `TEXTMODEL_VERSION` | `1` |
| `HEADERTEXT_VERSION` | `1` |
| `HTMLTEXT_SCHEMA` | `1` |
| `HTMLTEXT_VERSION` | `1+htmlparser+<cpython minor>+verbatim+drop=style,script,head,comment+noelementtext+recorded-not-closed` |
| `FLAG_SCHEMA_VERSION` | `1` |
| `TIMEEVENT_VERSION` | `1` |
| `MATCHER_VERSION` | `1` |

### Fixed

* **A part with no `Content-Type` is `text/plain` (RFC 2045 section 5.2).** The first release
  candidate (`0.1.0rc1`) was published **before** this fix, and it read such a part as media type
  `""`: the body got no quote analysis (`quote_boundaries`/`view_levels` were empty) and the content
  fingerprint was the digest of the empty string. A message that spells the default out (`Content-Type:
  text/plain; charset=us-ascii`) worked, so `MIME-Version: 1.0` alone changed nothing. Every stage now
  derives the media type through one helper (`emailextract/mediatype.py`), which supplies the RFC 2045
  section 5.2 default and the RFC 2046 section 5.1.5 `multipart/digest` child default
  (`message/rfc822`). The walker's recorded output is unchanged; the fix moves `QUOTE_RULES_VERSION`
  4 -> 5 and adds seven header-less fixtures to the corpus.

### Known limits

Straight from the Phase 1 report's "Not done" list:

* **Deep nesting is quadratic in wall time at raised caps.** The walker is iterative (no recursion) with
  a linear step counter, but each nesting level scans its body for its boundary: about 2 s at 1,000
  levels, 8 s at 2,000 and 33 s at 4,000 (one machine). `Limits.untrusted()` caps depth at 16; do not
  raise `max_depth` on untrusted input.
* **`.msg`/CFB is unsupported by design.** `parse` returns the named error `cfb_msg_unsupported`; the
  `.msg` reader is Phase 1b, and `olefile` is not a dependency of this release.
* **No threading and no time reconciliation.** The `children`, `thread_edges`, `times` and
  `same_message_candidates` axes ship present-but-empty, each marked `unknown(not_built_in_phase1)`.
* **The matcher is a stub** (`emailextract.seam`), and there is no query layer.
* **Sibling routing is a seam, not a build.** The `[word]`/`[form]` extras are optional and never
  imported; `import emailextract` succeeds with neither sibling installed.
* **Quote detection is English-first**, with named gaps (`body.html_quote_rule_gap`,
  `body.mixed_origin_quoting`, `headers.date_no_zone`, ...) rather than guesses.
* **Within-part spans are identity-CTE only.** A base64/quoted-printable within-part offset map is
  deferred to Phase 4; those parts are `part_level` with a named reason and no byte span.
* **`format=flowed` reflow is not built** (`body.flowed_reflow_unresolved` is recorded instead).
* **Eleven declared coverage floors are unmet by the committed corpus**, recorded as a finding and
  re-based (owner-signed) rather than lowered; the six named `phase1_exit` waits stay waits.
* **No real mail is probed.** `fixtures/real/` is empty and git-ignored; user feedback covers it.
