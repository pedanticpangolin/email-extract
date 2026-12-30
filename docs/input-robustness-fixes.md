# Input robustness fixes: what changed and what remains

Fixes findings 1 to 9 of `docs/input-robustness-review.md` (branch `claude/input-robustness-review`).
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

## Still open

* Findings 10 (file-system oddities), 11 (multipart line-list memory), 12 (fixed for the charset
  cause only; no separate check on `body_text`), 13 (unsanitised filenames) and 14 (error text).
* Finding 8: the causes are fixed, but a new attachment-stage fault would still fail the whole
  document; failures are not isolated per attachment.
* Seen by reading, not timed: `msgcontainer._choose_boundary` rescans every body once per candidate,
  so a body containing many `=_msg_alt_N` strings is quadratic.
* `.msg` attachments past 2,048, like parts past `max_parts`, get no per-item refusal from
  `iter_attachment_payloads`.
* Not measured: full 64 MB inputs, Python 3.12 and 3.14, Windows (the suite ran on 3.11 and 3.13).

## What `docextract-hub` needs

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
