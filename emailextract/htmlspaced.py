"""HTML text that keeps element boundaries, for searching (``bodytext.body_views`` only).

The frozen projection (:mod:`emailextract.htmltext`) inserts no character for any element, and
every stored digest and ``body.html_spans`` row depends on that, so ``<div>one</div><div>two</div>``
projects as ``onetwo``. This module renders the **same text nodes under the same tree rules** with
a line break at each boundary a reader sees. It changes no rule of the projection: with the inserted
line breaks taken out, the two texts are equal. Its offsets are its own and never index the
projection.

Only block-level elements, table parts, ``br`` and ``hr`` break, and only where a browser shows a
break: a tag it ignores (an end tag that closes nothing, a table part outside a table, a second
``body``) adds none, so it cannot split a word. An inline element (``span``,
``b``, ``a``, ``font``, ...) never does, so a word styled in two halves stays one word. Styles are
not read: an inline element that CSS displays as a block still does not break.
"""

from __future__ import annotations

from typing import Final

from . import htmltree
from .htmltext import DROPPED_SUBTREES, project_text

__all__ = ["BREAKING_ELEMENTS", "spaced_text"]

#: The parts of a table. A browser ignores their tags outside a table.
_TABLE_PARTS: Final[frozenset[str]] = frozenset(
    {"caption", "tbody", "td", "tfoot", "th", "thead", "tr"}
)

#: The elements whose start and end tags can each end the current line. ``body`` and ``html`` are
#: not among them: a browser shows no break at either tag wherever it stands.
BREAKING_ELEMENTS: Final[frozenset[str]] = (
    htmltree.BLOCK_LEVEL_STARTS | _TABLE_PARTS | frozenset({"br", "legend", "option", "summary"})
)

_HEADINGS: Final[tuple[str, ...]] = ("h1", "h2", "h3", "h4", "h5", "h6")

#: The end tags a browser acts on with no element open: it makes an empty paragraph of ``</p>``
#: and a line break of ``</br>``.
_ALWAYS_BREAKING_ENDS: Final[frozenset[str]] = frozenset({"br", "p"})

#: An end tag of an element outside one of these does not reach past it to close that element.
_SCOPE_BOUNDARIES: Final[frozenset[str]] = frozenset({"caption", "table", "td", "th"})


class _SpacedBuilder(htmltree._TreeBuilder):
    """The tree builder, adding one ``\\n`` at a boundary that has none yet."""

    #: How many ``table`` tags are open, counted from the tags themselves: the element tree may
    #: close a table early on a mis-nested end tag, which a browser would have ignored.
    _tables = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        self._tables += tag == "table"
        self._break(tag)
        super().handle_starttag(tag, attrs)

    def handle_startendtag(self, tag: str, attrs) -> None:
        self._tables += tag == "table"
        self._break(tag)
        super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        closes = self._closes(tag)  # asked before the tree pops what the tag closes
        super().handle_endtag(tag)
        if tag == "table" and self._tables:
            self._tables -= 1
        if closes:
            self._break(tag)

    def _closes(self, tag: str) -> bool:
        """Whether a browser would act on this end tag."""
        if tag in _ALWAYS_BREAKING_ENDS:
            return True
        if tag == "table":
            return self._tables > 0
        if tag in _TABLE_PARTS:
            if not self._tables:
                return False
            if self._open.get(tag) or self._flat.get(tag):
                return True
            # A browser puts rows written without a ``tbody`` into one, which this end tag closes.
            return tag == "tbody" and bool(self._open.get("tr")) and not (
                self._open.get("thead") or self._open.get("tfoot")
            )
        names = _HEADINGS if tag in _HEADINGS else (tag,)  # any heading end closes any heading
        if any(self._flat.get(name) for name in names):
            return True
        if not any(self._open.get(name) for name in names):
            return False
        for node in reversed(self._stack[1:]):
            if node.tag in names:
                return True
            if node.tag in _SCOPE_BOUNDARIES:
                return False
        return False

    def _break(self, tag: str) -> None:
        if tag not in BREAKING_ELEMENTS:
            return
        if (tag in _TABLE_PARTS and not self._tables) or self._skip or self._flat_skip:
            return
        if self._chunks and not self._chunks[-1].endswith(("\n", "\r")):
            self._chunks.append("\n")
            self._length += 1


def spaced_text(html_text: str, *, max_depth: int, max_elements: int) -> str:
    """``html_text``'s visible text with element boundaries kept, under the caller's caps."""
    builder = _SpacedBuilder(
        max_depth=max_depth,
        max_elements=max_elements,
        drop_subtrees=DROPPED_SUBTREES,
        text_filter=project_text,
    )
    builder.feed(html_text)
    builder.close()
    builder.finalize()
    return builder.html_tree().projection
