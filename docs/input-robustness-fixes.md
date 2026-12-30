# Input robustness fixes: what changed and what remains

Fixes findings 1 to 14 of `docs/input-robustness-review.md` (branch `claude/input-robustness-review`).
Tests: `tests/test_input_robustness.py`. The package version is unchanged and nothing is released.

## Limits

| Limit | Value | Over the limit | Why this value |
|---|---|---|---|
| HTML element depth | `32 * max_depth` = 512 | elements past it are not recorded, **text is kept**; `depth_cap` row | where browsers stop nesting |
| HTML elements | `200 * max_parts` = 200,000 | same; `part_count_cap` row | a 5,000-row table is about 25,000 |
| Quote boundaries per message, per view family | 5,000 | the earliest are kept; `part_count_cap` row | long real threads have hundreds |
| Lines covered by those boundaries | 2,000,000 | same; `total_size_cap` row | bounds the per-line lists at tens of MB |
| Charsets | `walk.MAIL_CODECS` | treated as unknown: recorded fallback, bytes kept | every mail character set Python ships |
| RFC 2231 index digits | 9 | clamped; reads as a missing or repeated index | no real name has a billion segments |
| `.msg` shared sectors | none | the later stream is a `cycle` fault (`truncated`) | a well-formed CFB file never shares one |
| `.msg` attachments | 2,048 | not read; `skipped(part_count_cap)`, `attachments_over_cap` fact | the [MS-OXMSG] maximum |

With no shared sectors a `.msg` projection is bounded by about the file's own size, so there is no
separate byte cap.

The new cap rows reuse the closed cap ids. They differ from the walker's rows by their value, and
`walk.CAP_LIMIT_FIELDS` does not describe them. For the quote caps `declared_size_bytes` is the number
of boundaries left out; for the HTML caps it is null. A document with such a row stays `parsed`.

## Output changes

On the committed corpus: none, apart from the version strings and the store keys that include them.
Every new behavior-ledger line equals its predecessor. Outside it:

* a charset that is not a mail charset, or `utf-7` yielding a lone surrogate, now takes the fallback;
* HTML beyond the old caps now appears in text, digests, quote rows and cid references;
* messages with an empty or unreadable filename parse instead of `failed`;
* `.msg` with unterminated transport headers, shared sectors or over 2,048 attachments reads differently;
* more than 5,000 quote boundaries or 2,000,000 covered lines are no longer all listed.

`tests/golden/eml_golden.json` was re-recorded (version strings and keys only) and its line in
`tests/ledger/label_ledger.json` updated. That ledger asks for owner approval: please confirm both.
Other pins updated: the accessor, CFB, MAPI reader and `.msg` projection versions, the hostile set's
`sibling_blockquotes`, which now records its cap. The new tests are declared in
`docs/design/phase1-turn-declarations.md`.

## Second pass: findings 8 and 10 to 14, and the boundary search

No version stamp moved in this pass. Output for ordinary mail is unchanged: no golden file, label or
behavior-ledger line was edited.

| Finding | Change |
|---|---|
| 8 isolation | An attachment whose derivation raises is its own failure: its part is `failed(extractor_error)`, its occurrence keeps only what the walker measured (content hash; no name, size or type), `iter_attachment_payloads` refuses it `extractor_error`, and the message stays `parsed`. `MemoryError` and `AssertionError` still fail the whole document. No input is known to raise there now; the test injects the fault. |
| 10 file system | `ingest_path` records `skipped(file_unreadable)` for anything that is not a regular file (FIFO, device, link to one), for a symlink loop, and for a name holding `\` or bytes that are not UTF-8. The row holds such a name percent-escaped (`a%5Cb.eml`, `caf%E9.eml`), so it can equal the row path of a file literally named that way. At most cap + 1 bytes are read. |
| 11 memory | The walker holds two lines of a multipart body, not all of them. The quote stage keeps four integers per line instead of one object. |
| 12 surrogates | The body view replaces any lone surrogate with U+FFFD before it is returned or digested. No input is known to produce one now. |
| 13 filenames | `AttachmentPayload.filename` is unchanged and documented as untrusted. New: `safe_filename()`. |
| 14 error text | The `decode_failed` detail repeats at most 80 characters of the declared encoding, unprintable ones replaced. The `ManifestRow` path error no longer repeats the path. An `OSError` for an unreadable source keeps its class and `errno` but has no `filename`. |
| boundary search | `.msg` boundary choice reads each body once. It picks the same boundary as before. |

Measured on CPython 3.13, Linux, one shared 4-core machine; read as orders of magnitude.

| Input to `assemble` (boundary row: `MsgContainer`) | Before (`0b2368a`) | After |
|---|---|---|
| 4 MB multipart of empty lines | 699 MB, 8 to 11 s | 84 MB, 4 to 5 s |
| 4 MB plain body of empty lines | 695 MB, 7 to 8 s | 82 MB, 5 s |
| 1.5 MB of 3-byte lines | 160 MB, 1.6 s | 40 MB, **3.1 s** |
| 4 MB of 50-byte lines | 160 MB, 0.3 s | 40 MB, **0.6 s** |
| `.msg` body of 10k / 20k / 40k / 80k `=_msg_alt_N` | 0.4 / 1.1 / 4.5 / 20.5 s | 0.02 / 0.04 / 0.06 / 0.14 s |

The bold cells are the cost of finding 11's fix: a line is now built each time a rule reads it, so a
large body of short non-empty lines takes about twice as long. A few hundred lines take no
noticeable time either way.

Full suite, before (`0b2368a`) and after. Skips: two need `lxml`, one needs `word-extract`.

| CPython | Before | After |
|---|---|---|
| 3.13 | 2788 passed, 3 skipped | 2826 passed, 3 skipped |
| 3.11 | 2787 passed, 1 failed, 3 skipped | 2825 passed, 1 failed, 3 skipped |
| 3.12 | 2788 passed, 3 skipped | 2825 passed, 1 failed, 3 skipped |

Each failure is `test_dates.py::test_the_parser_is_linear_in_the_input`, a wall-clock ratio over code
this pass does not touch; `test_dates.py` passed 3 of 3 runs alone on 3.11 and on 3.12. `docextract-hub`
was not run again in this pass.

## Still open

* **Memory per delimiter line** is fixed: see "Memory bound for boundary lines" below.
* **Memory per header line.** Header regions under `max_header_bytes` still make one field per line:
  four parts of 250 KB of short header lines (1 MB) peak at about 106 MB. Bounding it would drop
  recorded fields, so it was not done.
* `ingest_path` given **one file** (not a directory) records it `file_unreadable`: the file's path is
  joined to its own name. Present before these fixes (seen on `0b2368a`); not in the review; not changed.
* An unreadable subdirectory probably still aborts the run (`os.scandir` is unguarded). By reading
  only; a suspicion in the review, not one of its findings.
* `body_text` and `iter_attachment_payloads` still block on a FIFO path handed to them directly.
* `.msg` attachments past 2,048, like parts past `max_parts`, get no per-item refusal from
  `iter_attachment_payloads`.
* Not measured: full 64 MB inputs, Python 3.14, Windows, macOS.

## Memory bound for boundary lines

`EMAIL_PARSER_VERSION` 2 -> 3, so `docextract-hub`'s email stamp `"2|4"` becomes `"3|4"`
(`registry.py`, and the literals in `tests/test_export_write.py` and `tests/test_msg_container.py`).
`OUTPUT_SCHEMA_VERSION` and every other constant are unchanged; no record shape moved.

`assemble` with `Limits.untrusted()`, CPython 3.13, Linux, 1 MB of `--B` lines unless said otherwise:

| Input | Before (`319096a`) | After |
|---|---|---|
| 1 MB (traced peak) | 184 MB, 199,001 cap rows | under 5 MB, 1,001 cap rows |
| 4 MB (process RSS) | 815 MB | 51 MB |
| 64 MB (process RSS) | not run | 282 MB |

The committed corpus reads the same: the `walk` ledger's "3|4" lines equal its "2|4" lines.
`tests/golden/eml_golden.json` was re-recorded (version strings, run ids and store keys only) and its
line in `tests/ledger/label_ledger.json` updated. **That ledger asks for owner approval.**

## What `docextract-hub` needs for the earlier fixes

Not changed here. Run at hub `4b2337e` with `word-extract` and `workbook-extract` not installed:
`master` of this repository gives 3442 passed, 1 failed, 204 skipped; this branch gives 3425 passed,
18 failed. The one shared failure is
`test_readback_email_ui.py::test_the_door_reads_a_message_and_writes_the_tool_s_one_line`.

1. `docextract_hub/registry.py`: `"email-extract": _stamp("2", "3")` becomes `_stamp("2", "4")`.
   Without it every email is refused as a version mismatch.
2. `tests/test_export_write.py:1204` and the recorded envelope at `tests/test_msg_container.py:71`:
   the literal `"2|3"` becomes `"2|4"`.

With item 1 applied to a scratch copy, three tests failed: the two in item 2 and the shared one.
Stored email entries are extracted again under the new stamp. The comment in
`docextract_hub/vocabulary.py` citing `SKIP_REASONS` by line now misses `extractor_error`.
