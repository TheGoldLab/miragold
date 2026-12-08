# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""The PDF's printed lines, and how the body text is set.

:func:`read_lines` reads each page's lines with where and how each is
printed (:class:`Line`). :func:`layout` works out the body's type size,
columns, indent, and line spacing (:class:`Layout`), :func:`facing` lines
up facing pages with mirrored margins, and :func:`running_lines` finds
running headers, footers, and page numbers.
"""

from __future__ import annotations

import logging
import re
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise
from pathlib import Path

from pypdf import PdfReader

from miragold.pdftext import font_name, symbols

# --- Route 2: the PDF only ---------------------------------------------------

EDGE = 3
"""Lines at the top and bottom of a page where running headers and footers
are looked for."""


ENDS_SENTENCE = re.compile(r"[.!?:][\"'”’)\]]*$")


STARTS_SENTENCE = re.compile(r"^[\"'“‘(\[]?[A-Z0-9]")


SPACED_HYPHEN = re.compile(r"(?<=\w)- +(?!(?:and|or|nor|to) )(?=\w)")
"""A hyphen inside a word that the PDF's text has a space after, as in
``"made- up"``; not one left hanging, as in ``"pre- and post-"``."""


WORDS = re.compile(r"^[A-Z0-9](?=.*[A-Za-z]{3})(?:[^=<>+]|< ?[A-Z][a-z][^=<>+]*>)*$")
"""Text that can be a heading: words, not a formula; words may be grouped in
angle brackets (``< Stimulus; Response >``)."""


SAME_SIZE = 0.4
"""Type sizes (points) this close count as the same; half a point apart
they differ, as Methods text and legends set in 8.5 and 8 points do."""


ALIGNED = 1.5
"""Left edges (points) this close count as the same."""


DROP_CAP = 2.5
"""A single letter this many times the next line's type size, beside it,
is a drop cap: the large first letter of a paragraph."""


HANGS = 100
"""How far (points) left of a column's edge a heading can hang."""


HEADING = 1.0
"""A heading in the body's type size is shorter than this share of a full
line."""


SPACED = 1.2
"""A gap between lines this many times the usual one starts a paragraph."""


MIRRORED = 30
"""How far (points) facing pages' margins can differ."""


@dataclass
class Line:
    """A printed line, with where and how it is printed."""

    text: str
    x: float
    """Left edge, in points from the left of the page."""
    y: float
    """Baseline, in points from the bottom of the page."""
    size: float
    """Type size of most of its characters."""
    hyphen: bool = False
    """Ends in a hyphen that belongs to the word, which the PDF's text
    marks with a space after it (``"made- "``), not one put in to break a
    word across lines."""
    font: str = ""
    """Font of most of its characters, without the PDF's subset tag."""
    lead: str = ""
    """Text at its start in one font, if another follows (as in a heading
    run in at the start of a paragraph); ``""`` if it is all in one font."""
    lead_font: str = ""
    rest_size: float = 0.0
    """Type size of most of the text after ``lead``; 0 if there is no lead."""
    cap: bool = False
    """Starts with a drop cap, the large first letter of a paragraph."""


def _page_lines(page) -> list[Line]:
    """A page's lines, in the order the PDF draws them.

    Pieces of text drawn one after another go on one line while their
    baselines are within half a type size, so subscripts and superscripts
    stay on their line. Figure text stored as glyph numbers goes on lines
    of its own. The space some PDFs put after a hyphen inside a word is
    taken out.
    """
    groups: list[list[tuple[str, float, float, float, str]]] = []

    def visit(text, cm, tm, font, size) -> None:
        text = text.replace("\n", "")
        if not text:
            return
        c = tm[2] * cm[0] + tm[3] * cm[2]
        d = tm[2] * cm[1] + tm[3] * cm[3]
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
        y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
        size = abs(size) * (c * c + d * d) ** 0.5
        name = font_name(font)
        text = symbols(text, name)
        last = groups[-1] if groups else None
        if (
            last
            and abs(last[0][2] - y) <= 0.5 * max(size, last[0][3])
            and ("/gid" in text) == ("/gid" in last[0][0])
        ):
            last.append((text, x, y, size, name))
        elif text.strip():
            groups.append([(text, x, y, size, name)])
        elif last:
            last.append((text, *last[-1][1:]))

    page.extract_text(visitor_text=visit)
    lines = []
    for pieces in groups:
        weight: Counter[float] = Counter()
        fonts: Counter[str] = Counter()
        for k, (text, _, y, size, name) in enumerate(pieces):
            n = len(text.strip())
            fonts[name] += n
            # pypdf runs text on in the same font into one piece, reported
            # at the first character's size and baseline: a subscript
            # followed by more of the sentence comes as one small piece.
            # Only its first word is in the small size.
            before = next(
                (
                    q
                    for q in reversed(pieces[:k])
                    if q[3] > size + SAME_SIZE and q[0].strip()
                ),
                None,
            )
            if before and abs(y - before[2]) > 0.1 * before[3] and " " in text.strip():
                small = len(text.strip().split()[0])
                weight[round(size, 1)] += small
                weight[round(before[3], 1)] += n - small
            else:
                weight[round(size, 1)] += n
        size = weight.most_common(1)[0][0]
        font = fonts.most_common(1)[0][0]
        main = max(pieces, key=lambda q: len(q[0].strip()) * (abs(q[3] - size) < 0.1))
        text = "".join(q[0] for q in pieces)
        hyphen = bool(re.search(r"\w- +$", text))
        text = SPACED_HYPHEN.sub("-", text.strip())
        x = min(q[1] for q in pieces if q[0].strip())
        first = next(q[4] for q in pieces if q[0].strip())
        lead, rest = "", None
        for k, q in enumerate(pieces):
            if q[4] != first and q[0].strip():
                rest = k
                break
            lead += q[0]
        rest_size = 0.0
        if rest is not None:
            after: Counter[float] = Counter()
            for q in pieces[rest:]:
                after[round(q[3], 1)] += len(q[0].strip())
            rest_size = after.most_common(1)[0][0]
        lead = SPACED_HYPHEN.sub("-", lead.strip()) if rest is not None else ""
        lines.append(Line(text, x, main[2], size, hyphen, font, lead, first, rest_size))
    return _drop_caps(lines)


def _drop_caps(lines: list[Line]) -> list[Line]:
    """Lines with each drop cap put back at the start of its paragraph.

    The large letter's baseline is level with the last line beside it, and
    the first line beside it is drawn next. The lines beside it are moved
    back to the letter's left edge, as the rest of the paragraph is.
    """
    out = list(lines)
    i = 0
    while i + 1 < len(out):
        cap, first = out[i], out[i + 1]
        if (
            len(cap.text) == 1
            and cap.text.isalpha()
            and cap.size > DROP_CAP * first.size
            and first.x > cap.x
            and cap.y < first.y < cap.y + cap.size
        ):
            out[i : i + 2] = [
                replace(first, text=cap.text + first.text, x=cap.x, cap=True)
            ]
            k = i + 1
            while k < len(out) and out[k].y >= cap.y - ALIGNED and out[k].x > cap.x:
                out[k] = replace(out[k], x=cap.x)
                k += 1
        i += 1
    return out


def read_lines(path: Path) -> list[list[Line]]:
    """The PDF's printed lines, page by page."""
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    return [_page_lines(p) for p in PdfReader(path).pages]


@dataclass
class Layout:
    """How the body text is set: type size, columns, indent, line spacing."""

    size: float
    starts: list[float]
    """Left edges of the columns."""
    indent: float | None
    """How far a paragraph's first line is indented, if paragraphs are."""
    spacing: dict[float, float]
    """Usual gap between lines, by type size."""
    full: float
    """Characters in a full line of body text."""
    font: str = ""
    """The body text's font."""

    def aligned(self, x: float, also: float | None = None) -> str:
        """``"start"`` or ``"indent"`` if ``x`` is a column's left edge (or
        ``also``) or indented from one; otherwise ``""``."""
        starts = [*self.starts, *([also] if also is not None else [])]
        for s in starts:
            if abs(x - s) <= ALIGNED:
                return "start"
        if self.indent is not None:
            for s in starts:
                if abs(x - s - self.indent) <= ALIGNED:
                    return "indent"
        return ""

    def at_edge(self, x: float) -> bool:
        """Whether ``x`` is at a column's left edge, its indent, or out to
        the left of it, where a heading can start."""
        reach = (self.indent or 0) + ALIGNED
        return any(s - HANGS < x <= s + reach for s in self.starts)

    def heading(self, line: Line, continued: bool = False) -> bool:
        """Whether a line of body-sized text is a heading below the
        outline's levels: all in another font than the body's, at a
        column's edge, short, and not ending a sentence. A ``continued``
        heading's second line may start in lower case."""
        text = line.text[:1].upper() + line.text[1:] if continued else line.text
        return bool(
            self.font
            and line.font != self.font
            and not line.lead
            and self.at_edge(line.x)
            and len(line.text) < HEADING * self.full
            and not ENDS_SENTENCE.search(line.text)
            and WORDS.match(text)
        )

    def raised(self, line: Line) -> bool:
        """Whether a line is a heading set in larger type than the body,
        in any font: at a column's edge, short, and not ending a sentence."""
        return bool(
            self.size + SAME_SIZE < line.size < 2 * self.size
            and self.at_edge(line.x)
            and len(line.text) < HEADING * self.full
            and not ENDS_SENTENCE.search(line.text)
            and WORDS.match(line.text)
        )

    def run_in(self, line: Line, before: str = "", continued: bool = False) -> str:
        """A heading run in at the start of a paragraph's first line: a few
        words in another font than the body's, ending in a full stop or
        colon, which may be in the body's font, and followed by the start of
        a sentence (``""`` if there is none); or ending in a dash, run
        straight into the sentence. ``before`` is the heading's first line,
        if it started on the line above. A ``continued`` heading was already
        found on the line above (:meth:`heading`): its last words here may
        be any number, and may end in a bracket (``"(Figure 2)."``)."""
        lead = line.lead
        stop = re.match(r" ?[.:]", line.text[len(lead) :])
        ends = r"[\w)]" if continued else r"\w"
        if stop and line.text.startswith(lead) and re.match(ends, lead[-1:]):
            lead += stop.group()
        if (
            self.font
            and lead
            and line.lead_font != self.font
            and self.at_edge(line.x)
            and (continued or len(f"{before} {lead}".split()) <= 10)
            and re.search(rf"{ends} ?[.:]$|\w—$", lead)
            and WORDS.match(f"{before} {lead}".strip())
            and line.text.startswith(lead)
            and STARTS_SENTENCE.match(line.text[len(lead) :].lstrip() or "A")
        ):
            return lead
        return ""

    def spaced(self, above: Line, line: Line, below: Line | None = None) -> bool:
        """Whether there is more space than usual between the two lines.

        Not if the line after makes up for it: then a raised exponent or a
        tall formula only moved the line's baseline.
        """
        usual = self.spacing.get(round(line.size))
        if usual is None:
            return False
        gap = above.y - line.y
        if below is not None and abs(above.y - below.y - 2 * usual) < 0.15 * usual:
            return False
        return SPACED * usual < gap < 4 * usual


def facing(pages: Sequence[Sequence[Line]]) -> list[list[Line]]:
    """The pages, with the odd pages' lines moved sideways to line up with
    the even pages', where facing pages have mirrored margins.

    The shift is the one that best lines up the left edges of the body-sized
    lines on the two sets of pages, if it lines up clearly more of them than
    no shift does.
    """
    weight: Counter[float] = Counter()
    for page in pages:
        for line in page:
            weight[round(line.size * 2) / 2] += len(line.text)
    size = weight.most_common(1)[0][0] if weight else 10.0
    edges: tuple[Counter[int], Counter[int]] = (Counter(), Counter())
    for p, page in enumerate(pages):
        for line in page:
            if abs(line.size - size) <= SAME_SIZE:
                edges[p % 2][round(line.x)] += 1

    def overlap(d: int) -> int:
        return sum(min(n, edges[1][x + d]) for x, n in edges[0].items())

    shift = max(range(-MIRRORED, MIRRORED + 1), key=lambda d: (overlap(d), -abs(d)))
    if not shift or overlap(shift) < 1.5 * overlap(0):
        return [list(page) for page in pages]
    return [
        [replace(ln, x=ln.x - shift) for ln in page] if p % 2 else list(page)
        for p, page in enumerate(pages)
    ]


def layout(pages: Sequence[Sequence[Line]], size: float | None = None) -> Layout:
    """How the body text is set, from what is most common; in type
    ``size``, if given, else the most common size."""
    if size is None:
        weight: Counter[float] = Counter()
        for page in pages:
            for line in page:
                weight[round(line.size * 2) / 2] += len(line.text)
        size = weight.most_common(1)[0][0] if weight else 10.0
    body = [ln for page in pages for ln in page if abs(ln.size - size) <= SAME_SIZE]
    edges = Counter(round(ln.x) for ln in body)
    enough = max(3, 0.03 * len(body))
    starts: list[float] = []
    for x, n in sorted(edges.items(), key=lambda e: -e[1]):
        if n >= enough and all(abs(x - s) > 40 for s in starts):
            starts.append(x)
    starts.sort()
    # indents, pooled over the columns and over neighbouring positions
    offsets: Counter[int] = Counter()
    for x, n in edges.items():
        below = [x - s for s in starts if 2 < x - s < 40]
        if below:
            offsets[min(below)] += n
    pooled = {o: offsets[o - 1] + offsets[o] + offsets[o + 1] for o in offsets}
    best = max(pooled, key=pooled.__getitem__, default=None)
    indent = None
    if best is not None and pooled[best] >= max(3, 0.02 * len(body)):
        near = {o: offsets[o] for o in (best - 1, best, best + 1)}
        indent = sum(o * n for o, n in near.items()) / pooled[best]
    gaps: dict[float, Counter[float]] = {}
    for page in pages:
        for above, line in pairwise(page):
            if (
                abs(above.size - line.size) <= SAME_SIZE
                and abs(above.x - line.x) <= ALIGNED
                and above.y > line.y
            ):
                gaps.setdefault(round(line.size), Counter())[
                    round(above.y - line.y, 1)
                ] += 1
    spacing = {s: c.most_common(1)[0][0] for s, c in gaps.items() if c}
    widths = [len(ln.text) for ln in body if len(ln.text) > 40]
    full = statistics.median(widths) if widths else 80
    fonts: Counter[str] = Counter()
    for ln in body:
        fonts[ln.font] += len(ln.text)
    font = fonts.most_common(1)[0][0] if fonts else ""
    return Layout(size, [float(s) for s in starts], indent, spacing, full, font)


def running_lines(pages: Sequence[str]) -> set[tuple[int, int]]:
    """(page index, line) of running headers, footers, and page numbers.

    A line near the top or bottom of a page counts if, with its digits and
    spaces ignored, it appears near the edge of at least half the pages (and
    at least three), or if it is only a number. A page number at either end
    is ignored too, since it moves from side to side on facing pages, and
    so are spaces, which some PDFs leave out on every other page
    (``"OPEN ACCESSArticle"``).
    """
    edges: dict[tuple[int, int], str] = {}
    for p, page in enumerate(pages):
        lines = page.splitlines()
        kept = [i for i, line in enumerate(lines) if line.strip()]
        for i in kept[:EDGE] + kept[-EDGE:]:
            key = re.sub(r"\s+", "", re.sub(r"\d+", "#", lines[i]))
            edges[(p, i)] = re.sub(r"^#(?=.)|(?<=.)#$", "", key)
    seen = Counter(key for _, key in {(p, key) for (p, _), key in edges.items()})
    common = max(3, (len(pages) + 1) // 2)
    return {at for at, key in edges.items() if seen[key] >= common or key == "#"}
