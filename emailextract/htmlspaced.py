"""HTML text that keeps element boundaries, for searching (``bodytext.body_views`` only).

The frozen projection (:mod:`emailextract.htmltext`) inserts no character for any element, and
every stored digest and ``body.html_spans`` row depends on that, so ``<div>one</div><div>two</div>``
projects as ``onetwo``. This module renders the **same text nodes under the same tree rules** with
a line break at each boundary a reader sees. It changes no rule of the projection: with the inserted
line breaks taken out, the two texts are equal. Its offsets are its own and never index the
projection.

Only block-level elements, table parts, ``br`` and ``hr`` break. An inline element (``span``,
``b``, ``a``, ``font``, ...) never does, so a word styled in two halves stays one word. Styles are
not read: an inline element that CSS displays as a block still does not break.
"""

from __future__ import annotations

from typing import Final

from . import htmltree
from .htmltext import DROPPED_SUBTREES, project_text

__all__ = ["BREAKING_ELEMENTS", "spaced_text"]

#: The elements whose start and end tags each end the current line.
BREAKING_ELEMENTS: Final[frozenset[str]] = htmltree.BLOCK_LEVEL_STARTS | frozenset(
    {"body", "br", "caption", "html", "legend", "option", "summary", "tbody", "td", "tfoot",
     "th", "thead", "tr"}
)


class _SpacedBuilder(htmltree._TreeBuilder):
    """The tree builder, adding one ``\\n`` at a boundary that has none yet."""

    def handle_starttag(self, tag: str, attrs) -> None:
        self._break(tag)
        super().handle_starttag(tag, attrs)

    def handle_startendtag(self, tag: str, attrs) -> None:
        self._break(tag)
        super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        super().handle_endtag(tag)
        self._break(tag)

    def _break(self, tag: str) -> None:
        if tag not in BREAKING_ELEMENTS or self._skip or self._flat_skip:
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
