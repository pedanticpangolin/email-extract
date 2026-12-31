"""``body_views``: every body view, and HTML text that keeps element boundaries."""

from __future__ import annotations

import dataclasses

import pytest

from emailextract import BODY_VIEWS_VERSION, BodyRefusal, body_text, body_views
from emailextract.htmlspaced import spaced_text
from emailextract.htmltext import project

PLAIN = "Kestrel\r\nMarmalade\r\n"
HTML = '<div dir="ltr">Kestrel<div>Marmalade</div></div>'


def _message(*parts: tuple[str, str], subtype: str = "alternative") -> bytes:
    lines = [
        "From: a@example.test",
        "MIME-Version: 1.0",
        f'Content-Type: multipart/{subtype}; boundary="b"',
        "",
    ]
    for media, body in parts:
        lines += ["--b", f"Content-Type: {media}; charset=utf-8", "", body]
    lines += ["--b--", ""]
    return "\r\n".join(lines).encode("utf-8")


def _words(html: str) -> list[str]:
    return spaced_text(html, max_depth=64, max_elements=1000).split()


@pytest.mark.parametrize(
    "html",
    [
        "Kestrel<div>Marmalade</div>",
        "Kestrel<br>Marmalade",
        "Kestrel<br/>Marmalade",
        "<p>Kestrel</p><p>Marmalade</p>",
        "<table><tr><td>Kestrel</td><td>Marmalade</td></tr></table>",
        "<ul><li>Kestrel<li>Marmalade</ul>",
        "Kestrel<hr>Marmalade",
    ],
)
def test_a_boundary_element_separates_words(html: str) -> None:
    assert _words(html) == ["Kestrel", "Marmalade"]


def test_an_inline_element_never_splits_a_word() -> None:
    assert _words("<p>Kes<b>tr</b><span>el</span><a href=x>s</a></p>") == ["Kestrels"]


@pytest.mark.parametrize(
    "html",
    [
        HTML,
        "<html><head><title>t</title></head><body><style>p{}</style><p>a &amp; b</p></body></html>",
        "a<br>\r\nb<!-- c --><script>x</script></p></div>",
        "<div><div><div><div>deep</div>er</div></div></div>",
    ],
)
def test_without_the_breaks_it_is_the_frozen_projection(html: str) -> None:
    for depth, count in ((64, 1000), (2, 3)):
        frozen = project(html, max_depth=depth, max_elements=count).text
        spaced = spaced_text(html, max_depth=depth, max_elements=count)
        assert spaced.replace("\n", "") == frozen.replace("\n", "")


def test_every_view_is_returned_and_body_text_is_unchanged() -> None:
    raw = _message(("text/plain", PLAIN), ("text/html", HTML))
    answer = body_views(raw)
    assert [(v.media_type, v.selected) for v in answer.views] == [
        ("text/plain", False),
        ("text/html", True),
    ]
    assert answer.views[0].text.split() == ["Kestrel", "Marmalade"]
    assert answer.views[1].text == "Kestrel\nMarmalade\n"
    assert answer.body_views_version == BODY_VIEWS_VERSION
    assert body_text(raw).text == "KestrelMarmalade", "the digest's view keeps its frozen rule"


def test_the_line_table_indexes_the_view_it_came_with() -> None:
    view = body_views(_message(("text/html", HTML))).views[0]
    assert [view.text[start:end] for start, end, _ in view.segments] == ["Kestrel\n", "Marmalade\n"]
    assert [(where.part, where.view, where.unit) for _s, _e, where in view.segments] == [
        (view.part, "html", 0),
        (view.part, "html", 1),
    ]


def test_second_body_parts_and_calendar_parts_are_views_too() -> None:
    raw = _message(
        ("text/plain", "first"), ("text/plain", "list footer"), ("text/calendar", "BEGIN:VCALENDAR"),
        subtype="mixed",
    )
    assert [(v.media_type, v.text.strip()) for v in body_views(raw).views] == [
        ("text/plain", "first"),
        ("text/plain", "list footer"),
        ("text/calendar", "BEGIN:VCALENDAR"),
    ]


def test_max_chars_cuts_each_view_and_says_so() -> None:
    raw = _message(("text/plain", "abc"), ("text/html", "<p>abcdefgh</p>"))
    plain, html = body_views(raw, max_chars=4).views
    assert (plain.truncated, html.text, html.truncated) == (False, "abcd", True)
    with pytest.raises(ValueError):
        body_views(raw, max_chars=0)


def test_no_body_view_and_a_refusal() -> None:
    attachment = (
        b"From: a@example.test\r\nContent-Type: application/pdf\r\n"
        b"Content-Disposition: attachment\r\n\r\nx\r\n"
    )
    answer = body_views(attachment)
    assert (answer.views, answer.reason_id) == ((), "body.no_text_part")
    assert isinstance(body_views(b""), BodyRefusal)


def test_a_part_the_walker_skipped_is_named_and_an_empty_one_is_not(monkeypatch) -> None:
    from emailextract import bodytext, parse

    raw = _message(("text/plain", ""), ("text/plain", "y" * 100))
    assert body_views(raw).unread_parts == ()

    small = dataclasses.replace(parse.Limits.untrusted(), max_decoded_part_bytes=50)
    monkeypatch.setattr(bodytext, "_limits", lambda: small)
    answer = body_views(raw)
    assert [view.part for view in answer.views] == ["1.1"]
    assert answer.unread_parts == ("1.2",)


def test_parts_past_the_part_limit_are_named(monkeypatch) -> None:
    from emailextract import bodytext, parse

    raw = _message(("text/plain", "one"), ("text/plain", "two"), ("text/plain", "three"))
    small = dataclasses.replace(parse.Limits.untrusted(), max_parts=2)
    monkeypatch.setattr(bodytext, "_limits", lambda: small)
    answer = body_views(raw)
    assert "three" not in "".join(view.text for view in answer.views)
    assert answer.unread_parts != ()


# ------------------------------------------- an end tag that closes nothing (merges review, finding 2)


@pytest.mark.parametrize(
    "html",
    [
        "<p>hel</div>lo</p>",
        "<p>hel</td>lo</p>",
        "<p>hel<tbody></tbody>lo</p>",
        "<p>hel<tr><td>lo</p>",
        "<p>hel</li>lo</p>",
        "<p>hel</table>lo</p>",
        "<p>hel</hr>lo</p>",
        "<table><tr><td>hel</th>lo</td></tr></table>",
        "<table><tr><td>hel</caption>lo</td></tr></table>",
        "<p>hel</body>lo</p>",
        "<p>hel</html>lo</p>",
        "<p>hel<body>lo</p>",
        # A browser does not let an end tag reach out of the table cell it stands in.
        "<div><table><tr><td>hel</div>lo</td></tr></table></div>",
    ],
)
def test_a_tag_a_browser_ignores_never_splits_a_word(html: str) -> None:
    assert "hello" in _words(html)


@pytest.mark.parametrize(
    "html",
    [
        "Kestrel</p>Marmalade",  # a browser makes an empty paragraph of a stray </p>
        "Kestrel</br>Marmalade",  # and a line break of </br>
        "<h1>Kestrel</h2>Marmalade",  # any heading end closes any heading
        "<div><table><tr><td>Kestrel</div></td><td>Marmalade</td></tr></table></div>",
        "<table><tr><td>Kestrel</td></tr></table>Marmalade",
        "<table><tr><td>Kestrel</tbody>Marmalade</td></tr></table>",
    ],
)
def test_a_boundary_a_browser_shows_still_separates_words(html: str) -> None:
    assert _words(html) == ["Kestrel", "Marmalade"]
