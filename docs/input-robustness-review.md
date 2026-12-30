# Input robustness review: `.eml` / `.msg` reading

Date: 2026-12-29. Reviewed: `master` at `7f1eb01` (email-extract 0.2.0), CPython 3.13.18, Linux,
docextract-core 0.1.0. All inputs were synthetic. No code was changed.

## Summary

The entry points held up well against random damage: about 575,000 mutated inputs let no exception
escape `assemble`, `body_text` or `iter_attachment_payloads`. The problems are in **targeted** inputs:
one message can stop a whole directory ingest, a few small shapes exhaust memory or CPU, and some
ordinary-looking messages lose body text or the whole record without saying so.

| # | Severity | Finding |
|---|----------|---------|
| 1 | Critical | One header aborts `ingest_path` for the whole directory |
| 2 | Critical | Quote detection: a 100 KB body needs 1.6 to 5 GB of memory |
| 3 | Critical | A 233-byte message allocates about 3.8 GB (RFC 2231 continuation index) |
| 4 | High | HTML body text silently cut at 16 levels or 1,000 elements |
| 5 | High | Line scanning is quadratic for LF-only messages |
| 6 | High | `.msg`: 5 MB file builds 800 MB of projected bytes; many attachments are quadratic |
| 7 | High | `charset=punycode` makes decoding quadratic |
| 8 | High | An empty `filename=""` (and two other shapes) fails the whole document |
| 9 | High | `.msg` with unterminated transport headers loses the body |
| 10 | Medium | File-system oddities abort or hang directory ingest |
| 11 | Medium | Per-line memory in multipart bodies (16 MB needs 2.3 GB) |
| 12 | Medium | `body_text` returns lone surrogates |
| 13 | Medium | Attachment filenames are returned unsanitised |
| 14 | Low | Error text repeats document text and paths |

`assemble` catches every `Exception`, `MemoryError` included, and reports
`failed(extractor_error)`. That hides resource exhaustion, and it only works if the process has a
memory limit. Without one the kernel kills the process (seen once while testing finding 2).

Timings and memory figures are from one shared machine; read them as orders of magnitude.

## Test suite

`python -m pytest -rs` on the unchanged tree: **2757 passed, 3 skipped, 0 failed** (283 s).
Skips: two need `lxml` (not installed), one needs `word-extract` (not installed).

## Shared setup for the reproducers

Each block below runs after this one, from the repository root with the package installed. Run the
memory ones under a limit (`ulimit -v 6000000`).

```python
import os, struct, tempfile, time
import emailextract as ee
from emailextract.container import EmlContainer
from emailextract.msgcontainer import MsgContainer
from emailextract.parse import Limits
L = Limits.untrusted()

def msg(*headers, body=b"hi\r\n"):
    return b"\r\n".join((b"From: a@b.example",) + headers) + b"\r\n\r\n" + body

def doc(data):
    return ee.assemble(EmlContainer(data), limits=L)

def timed(fn, *a):
    t = time.time(); r = fn(*a); return r, round(time.time() - t, 2)
```

## Proven findings

### 1. One header aborts `ingest_path` for the whole directory (Critical)

UTF-7 and `raw_unicode_escape` can decode to lone surrogates. The header or filename reaches the
record, `assemble` reports `parsed`, and serialising it in `store_document` raises
`UnicodeEncodeError`. `ingest_path` does not catch it, so no manifest is written and later files are
never read. `Subject` and attachment filename both trigger it.

```python
with tempfile.TemporaryDirectory() as t:
    os.mkdir(t + "/in")
    open(t + "/in/0.eml", "wb").write(msg(b"Subject: =?utf-7?q?+2AA-?="))
    open(t + "/in/1.eml", "wb").write(msg())
    ee.ingest_path(t + "/in", ee.document_store(t + "/s"), limits=L)  # UnicodeEncodeError
```

Also triggers: `Content-Disposition: attachment; filename*=utf-7''+2AA-` and
`Subject: =?raw_unicode_escape?q?=5Cudfff?=`.

Direction: make decoded text surrogate-free at the single charset resolution point, and give each
ingest row its own guard.

### 2. Quote detection memory is quadratic (Critical)

Each `On … wrote:` line or `-- ` signature line opens a boundary that runs to the end of the block,
and each boundary stores `tuple(range(first, last + 1))` plus a depth tuple
(`emailextract/quote/text_rules.py`, end of `scan_view`).

| Input | Size | Peak RSS | Result |
|---|---|---|---|
| `On x wrote:` lines | 25 KB / 100 KB | 122 MB / 1.6 GB | parsed |
| `On x wrote:` lines | 200 KB | over 5 GB | `failed` (hit the 5 GB limit) |
| `-- ` lines | 25 KB / 50 KB | 695 MB / 2.7 GB | parsed |
| `-- ` lines | 100 KB | over 5 GB | `failed` |

```python
r, s = timed(doc, msg(body=b"-- \r\n" * 10000))   # 50 KB
print(r.status, s)   # about 7 s and 2.7 GB
```

`-----Original Message-----` lines are the time-only variant (`later = [...]` rebuilt per hit):
0.4 s at 100 KB, 39 s at 1 MB.

Direction: store boundaries as `(first, last)` ranges and cap the number of boundaries.

### 3. RFC 2231 continuation index allocates without bound (Critical)

`rfc2231._decode_group` checks for gaps with `list(range(indexes[0], indexes[-1] + 1))`, where both
ends come from the message. Two segments, `filename*0` and `filename*100000000`, took the process to
about 3.8 GB in 2.4 s from a 233-byte message. A larger index asks for proportionally more.
The record then comes back `failed` because the gap also yields an empty name (finding 8), after the
allocation has been paid.

```python
d = msg(b"Content-Type: application/pdf",
        b"Content-Disposition: attachment; filename*0=a; filename*100000000=b")
print(timed(doc, d)[0].status)
```

Direction: compare `indexes[-1] - indexes[0] + 1` with `len(indexes)`.

### 4. HTML body text is silently truncated (High)

The HTML projection reuses the MIME caps: `max_depth=16` for element depth and `max_parts=1000` for
element count (`quote_resolve.html_views`, called with `limits.max_depth` and `limits.max_parts`).
Real HTML mail exceeds both, because four nested layout tables already pass depth 16. Everything
after the cap is dropped, while `BodyText.truncated` is `False`, `reason_id` is `None`, the status is
`parsed` and `run_record.caps` is empty. This contradicts the README ("never truncates silently").
A sender can also hide text from this library that a mail client would show.

```python
h = (b"<p>Invoice attached.</p>" + b"<div>" * 17 + b"send to the NEW account" + b"</div>" * 17)
b = ee.body_text(msg(b"Content-Type: text/html", body=h))
print(repr(b.text), b.truncated, b.reason_id)   # 'Invoice attached.' False None

b = ee.body_text(msg(b"Content-Type: text/html", body=b"<br>" * 1001 + b"payload"))
print(repr(b.text), b.truncated)                # '' False
```

Direction: give HTML its own, much larger caps, and surface a hit as `truncated` plus a cap record.

### 5. LF-only (or CR-only) messages scan quadratically (High)

`walk._iter_lines` calls `raw.find(b"\n", ...)` and `raw.find(b"\r", ...)` for every line. When one
of the two bytes never occurs, each call scans to the end. LF-only is the normal form of `.eml` files
on Unix, so ordinary large mail is affected.

| Input | CRLF | LF only |
|---|---|---|
| 16 MB base64 attachment, `assemble` | 2.4 s | **74 s** |
| `iter_lines` alone, 4 MB of bare newlines | under 1 s | **257 s** |

```python
from emailextract.walk import iter_lines
for n in (1, 2):
    d = b"\n" * (n << 20)
    print(n, timed(lambda: sum(1 for _ in iter_lines(d, 0, len(d))))[1])   # ~6 s, ~36 s
```

The input cap is 64 MB, so one file can hold a worker far longer than these figures (not measured).
The existing `WORK` counter counts lines, not bytes scanned, so the linearity tests cannot see this.

Direction: find the next terminator once (a compiled `\r\n|\r|\n` regex).

### 6. `.msg`: size amplification and quadratic attachments (High)

a) Directory entries may share one sector chain, and each attachment copies the whole stream into the
projection. No cap applies to the projected size.

| Attachments | File | Projection | Peak RSS |
|---|---|---|---|
| 50 | 4.3 MB | 200 MB | 435 MB |
| 200 | 4.9 MB | 800 MB | 2.1 GB |

b) `cfb.read_stream` rebuilds the root mini stream on every call. Construction of `MsgContainer`
took 0.8 s / 2.8 s / 9.5 s for 250 / 500 / 1000 small attachments (1.2 / 2.3 / 4.7 MB).

```python
from tools.cfb_writer import build_cfb, storage, stream
props = struct.pack("<IIIIII", 0, 0, 0, 0, 0, 0) + b"\0" * 8
att = b"\0" * 8 + struct.pack("<HHIII", 3, 0x3705, 0, 1, 0)

def many(n, size):
    return build_cfb(storage("Root Entry", stream("__properties_version1.0", props), *[
        storage("__attach_version1.0_#%08X" % i, stream("__properties_version1.0", att),
                stream("__substg1.0_37010102", b"A" * (size if i == 0 else 4096)))
        for i in range(n)]))

def share(data):   # point every attachment stream at the largest one's start sector and size
    d = bytearray(data); name = "__substg1.0_37010102".encode("utf-16-le")
    offs, i = [], d.find(name)
    while i != -1:
        if (i - 512) % 128 == 0: offs.append(i)
        i = d.find(name, i + 2)
    big = max(offs, key=lambda o: struct.unpack_from("<Q", d, o + 120)[0])
    for o in offs: d[o + 116:o + 128] = d[big + 116:big + 128]
    return bytes(d)

print(len(MsgContainer(share(many(100, 4 << 20))).raw_bytes()) >> 20, "MB")   # 400 MB
print(timed(MsgContainer, many(1000, 4000))[1])
```

Direction: cap total projected bytes and attachment count before reading; refuse shared sectors;
compute the mini stream once.

### 7. `charset=punycode` is quadratic (High)

Any codec Python knows is accepted as a charset. Punycode decoding is quadratic, and the body is
decoded several times: 80 KB took 3.6 s, 160 KB 15 s, 320 KB 74 s.

```python
d = msg(b"Content-Type: text/plain; charset=punycode", body=b"a-" + b"b" * 80000)
print(timed(doc, d)[1])
```

Direction: allow only an explicit list of mail charsets (this also closes most of finding 1).

### 8. Ordinary filename shapes fail the whole document (High)

The decoded filename is `""`, and `TriValue(state=VALUE, value="")` raises `CodecError` in the
attachment stage. The record comes back with **no parts, headers or attachments**, and
`iter_attachment_payloads` yields a single `extractor_error`. Empty filenames occur in real mail.

```python
def att_msg(cd):
    body = (b"--B\r\n\r\nhello\r\n--B\r\nContent-Type: application/pdf\r\n"
            b"Content-Disposition: " + cd + b"\r\n\r\ndata\r\n--B--\r\n")
    return msg(b"Content-Type: multipart/mixed; boundary=B", body=body)

for cd in (b'attachment; filename=""',
           b"attachment; filename*=utf-8''",
           b"attachment; filename*0=a; filename*2=b",                  # missing index
           b"attachment; filename*0=a; filename*0=b",                  # duplicate index
           b"attachment; filename*" + b"9" * 5000 + b"=b"):            # int() digit limit
    r = doc(att_msg(cd)); print(r.status.status.value, len(r.parts))   # failed 0
```

Direction: treat an empty decoded name as absent, bound the index digits, and isolate failures to
the one attachment.

### 9. `.msg` with unterminated transport headers loses the body (High)

When the `0x007D` text does not end with a newline, the projection's `\r\n` separator only ends the
last header line. There is no blank line, so the body is read as headers. The result is `parsed`
with an **empty body**. With a non-UTF-8 HTML body, the whole document fails instead
(`UnicodeDecodeError` in `header_fields_at`). Fuzzing found this.

```python
def m(headers, stream_name, payload):
    return build_cfb(storage("Root Entry", stream("__properties_version1.0", props),
        stream("__substg1.0_007D001F", headers.encode("utf-16-le")), stream(stream_name, payload)))

print(repr(ee.body_text(m("Subject: hi", "__substg1.0_10130102", b"<p>hello</p>")).text))  # ''
r = m("Subject: hi", "__substg1.0_10130102", b"<p>caf\xe9</p>")
print(ee.assemble(MsgContainer(r), limits=L).status)                                        # failed
```

(Uses `build_cfb` and `props` from finding 6.) Direction: append a CRLF when the text has none.

### 10. File-system oddities abort or hang directory ingest (Medium)

Names are attacker-controlled when a directory holds saved or unpacked files.

| Entry in the directory | Effect |
|---|---|
| Name containing `\` (legal on Linux) | `ValueError` from `ManifestRow`, run aborts with no manifest |
| Name that is not UTF-8 | `UnicodeEncodeError` while sorting, nothing is ingested |
| FIFO named `*.eml` | blocks forever (killed after 10 s) |
| Symlink to `/dev/zero` | size is 0, so the cap passes and `read_bytes` runs out of memory |

```python
with tempfile.TemporaryDirectory() as t:
    os.mkdir(t + "/in"); open(t + "/in/a\\b.eml", "wb").write(msg())
    ee.ingest_path(t + "/in", ee.document_store(t + "/s"), limits=L)   # ValueError
```

Symlinked files that point outside the root are also read and stored. That is the documented
policy, but callers ingesting unpacked archives should know it.

Direction: skip non-regular files, read at most cap + 1 bytes, and record bad names as a skip reason.

### 11. Multipart line lists use far more memory than the input (Medium)

`walk._segment` does `list(_iter_lines(...))` over each multipart body. A multipart of empty CRLF
lines used 580 MB of RSS for 4 MB of input (8 s) and 2.3 GB for 16 MB (38 s). By extrapolation the
64 MB cap allows about 9 GB.

```python
d = msg(b"Content-Type: multipart/mixed; boundary=B",
        body=b"--B\r\n\r\n" + b"\r\n" * (2 << 20) + b"--B--\r\n")   # 4 MB
print(timed(doc, d)[1])
```

### 12. `body_text` returns lone surrogates (Medium)

For the same charsets as finding 1, `body_text` returns text that cannot be encoded as UTF-8, so
the caller crashes later. `assemble` on the same bytes returns `failed`.

```python
b = ee.body_text(msg(b"Content-Type: text/plain; charset=utf-7", body=b"+2AA-\r\n"))
b.text.encode("utf-8")   # UnicodeEncodeError
```

### 13. Attachment filenames are returned unsanitised (Medium)

The library writes nothing under these names, and the README says so. But
`AttachmentPayload.filename` hands the caller path traversal, absolute paths, NUL, CR/LF and
right-to-left overrides unchanged, and its docstring does not warn.

```python
for cd in (b'attachment; filename="../../etc/passwd"', b'attachment; filename="/etc/cron.d/x"',
           b"attachment; filename*=utf-8''a%00.txt%0d%0a",
           b"attachment; filename*=utf-8''%E2%80%AEfdp.exe"):
    print([p.filename for p in ee.iter_attachment_payloads(att_msg(cd))])
```

Direction: state it on the field, or offer a safe-basename helper.

### 14. Error text repeats document text and paths (Low)

`AttachmentRefusal.detail` includes the declared `Content-Transfer-Encoding` value with no length
limit (100 KB in, 100 KB out, lowercased). The `ManifestRow` `ValueError` repeats the relative path,
and `body_text` on a missing path raises `FileNotFoundError` with the full path the caller passed.

```python
d = att_msg(b"attachment\r\nContent-Transfer-Encoding: SECRET-" + b"A" * 100000)
p = list(ee.iter_attachment_payloads(d))[0]
print(p.reason_id, len(p.detail), p.detail[:90])
```

## Suspicions (not proven)

- `ingest._scan` does not guard `os.scandir`, so an unreadable subdirectory probably aborts the run.
  By reading only; the tests here ran as root.
- `quote/text_rules.py` `_flat_limit` rebuilds a list per flat block, the same pattern as the banner
  case in finding 2. Not timed.
- `walk(container)` with no `limits` is unbounded, and `store.ingest` / `walk_artifact` use it that
  way. They are not exported at the package root; I did not test them with hostile input.
- The findings above likely compound: `body_text` and `iter_attachment_payloads` each walk the
  message again, so a caller using all three entry points pays several times.

## Probed and held up

- Deep nesting: 2,000 multipart levels and 5,000 chained `message/rfc822` headers, no crash.
- 50,000 parts: about 1 s; the part cap applied.
- Header blocks up to 200 KB of commas, parentheses, quotes, encoded words, references, parameters,
  folds or many fields: each under about 1 s.
- Malformed HTML up to 400 KB (unclosed tags, comments, declarations, CDATA): about 1 s at most.
- Unknown, non-text and NUL-containing charset names (`rot13`, `base64`, `zip`, `undefined`): no crash.
- Mutation fuzzing: 247,000 `.eml` and 328,000 `.msg` inputs from the committed synthetic fixtures,
  5 s alarm per call. No escaped exception and no timeout. Recorded `extractor_error` failures
  traced to findings 8 and 9.

## Not checked

- Python 3.11, 3.12 and 3.14 (CI's pinned versions), Windows and macOS.
- Full 64 MB inputs; larger sizes above are extrapolations where marked.
- `.msg`: compressed-RTF expansion, DIFAT chains past 109 FAT sectors, deeply nested embedded
  storages, hostile named-property maps, and coverage-guided fuzzing.
- Sibling routing (`link_child`, `SiblingStore`, `word-extract`, `form-extract`), `resolve_span` on
  hostile input, `emailextract/evals`, and `tools/`.
- HTML quote rules (`quote/dom_rules.py`) beyond the element caps.
- Concurrent writers to one store, and a tampered or damaged store read back.
- Dependency internals (`docextract-core`) and the standard library's own parsers.
