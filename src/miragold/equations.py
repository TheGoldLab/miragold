# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Display equations: found in the PDF, numbered, and shown beside the auditor's version.

The extract step finds each display equation in the PDF's printed lines
(:func:`find_equations`), or takes them from the publisher's XML and
finds each in the PDF (:func:`match_equations`); gives each its number
and key (:func:`number_equations`, with :mod:`miragold.numbering`); and
draws a picture of each as printed (:func:`draw_equations`, with
:mod:`miragold.pictures`). They are listed in ``equations.json``
(:data:`EQUATIONS_FILE`).

An equation checked in a derivation is typed in by hand, and a slip in the
typing looks like a slip in the paper. ``miragold equations`` writes
``work/equations.html``: for each equation the extract step found
(``work/extract/equations.json``), its picture as printed, the text the
extract step read, and the auditor's version drawn as maths, so the two can
be compared by eye.

The auditor's versions are in ``derivations/equations.yaml``, in LaTeX, by
the equation's number as printed, or for one without, its key from its page
and place there (``"p22@233"``; :mod:`miragold.numbering`)::

    "3": '\\frac{dx}{dt} = -\\lambda x'
    A12:
      latex: |
        p(x \\mid \\theta) = \\mathcal{N}(\\mu, \\sigma^2)
      note: typed from page 21; the printed subscript is unclear
    p22@233: 'y = a + b'

Making the page also applies the auditor's corrections to the numbers
(``derivations/equation_numbers.yaml``) to ``equations.json``.

The page is one file that opens without a connection: the pictures are in
it, and so is KaTeX (``katex/``, MIT license), which draws the LaTeX.
"""

from __future__ import annotations

import base64
import html
import json
import re
import struct
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import yaml

from miragold import numbering, pictures
from miragold.paragraphs import (
    FOLDER,
)
from miragold.pdflines import (
    ALIGNED,
    SAME_SIZE,
    Layout,
    Line,
    facing,
    layout,
)
from miragold.running import running_lines
from miragold.words import plural

EQUATIONS_FILE = FOLDER / "equations.json"


PICTURES = FOLDER / "equations"


# --- Display equations -------------------------------------------------------

EQUATION_NUMBER = re.compile(
    r"[(\[]\s*(?:Equation|Eq\.?)?\s*([A-Z]?\d{1,3}[a-z]?)\s*[)\]]\s*$"
)
"""An equation's number at the end of a line: ``"(3)"``, ``"[3]"``,
``"(A12)"``, ``"(Equation 3)"``. Narrower than
:data:`~miragold.numbering.NUMBER`: read as numbers, values such as
``"(0.4)"`` at the end of a formula would cut it in two. What it reads is
checked for order (:mod:`miragold.numbering`): ``"p(K4)"`` at the end of a
formula reads as a number too."""


MATHS = re.compile(r"[=<>≤≥≈∼±∑∫∏√∂∇]|\b(?:exp|log|ln|max|min|arg)\b|/C\d+")
"""A sign of a formula. ``"/C24"`` is a symbol the PDF stores as a glyph
number; what it stands for differs from font to font."""


TWO_WORDS = re.compile(r"[A-Za-z]{2,}\W+[A-Za-z]{2,}")


WORD = re.compile(r"[A-Za-z][a-z]+[.,:;]?")
"""A line of one word, such as the end of a sentence before an equation."""


OPERATOR = re.compile(r"[-+−=<>≤≥≈∼±×/]")
"""A sign that, in a short line, makes it part of a formula."""


GOES_ON = re.compile(r"\s*[-+−=<>≤≥≈×·]")
"""A row of an equation that goes on from the row above."""


ENDS_TEXT = re.compile(r"[A-Za-z].*[.?:][\"'”’)\]]*$")
"""A short line of text that ends a sentence (not ``"!"``, which in a
formula is often a symbol the PDF gives wrongly), or leads into a display
with ``":"``, even if it has maths in it (``"(0 < x < 1):"``)."""


LIST_ITEM = re.compile(
    r"(?:\d{1,2}[.)]|\(?[a-z ivx]{1,4}\)|[•–-])\s+[A-Za-z]{2,}\W+[A-Za-z]{2,}"
)
"""The start of an item in a list: a marker, then words (``"2. the line
is"``, ``"(b) the dot"``, ``"• the dot"``)."""


PROSE = re.compile(r"\b(?!(?:exp|log|max|min|arg|sin|cos|tan)\b)[A-Za-z]{3,}")


PROSE_WORDS = 8
"""Words a line at least a full line long needs to be text wherever it
starts (a legend set in from the column, say): no display is so wordy."""


LIST_INDENT = 3
"""How far (in ems of the body text) an item in a list can be set in from
a column's edge."""


ROW_GAP = 0.5
"""Space (a share of the usual gap between lines) between two rows of a
display: less, and they are one row."""


ASIDE = 0.3
"""Extra space (a share of the usual gap between lines) that sets an
equation without a number apart from the text around it."""


ROOM = 1.6
"""Space (in the usual gaps between lines of their size) two lines of text
need between them for a display: bits between two closer lines are maths
in the text (a root sign set high in a legend, say)."""


CHAR = 0.5
"""A character's width, roughly, in ems: for where a line ends."""


BIT = 5
"""Characters in a bit of maths (a root sign, a subscript) the PDF draws
as a line of its own, in the middle of a line of text."""


TEXT_SIZE = 2000
"""Characters a type size needs at a column's edge to count as a size
body text is set in."""


@dataclass
class Equation:
    """A display equation: lines set apart from the text, between its
    lines, with a formula or a number."""

    page: int
    lines: list[int]
    """Its lines' indices on the page."""
    number: str | None
    """As printed, without brackets (``"A12"``), if it has one (see
    :mod:`miragold.numbering`)."""
    text: str
    """Its lines' text, in the order the PDF draws them: a rough guide only,
    since a formula's layout is lost (and an equation set as a picture has
    no text but its number)."""
    box: tuple[float, float, float, float]
    """Where it is: left, bottom, right, top, in points from the page's
    bottom left; the space between the lines of text above and below it, in
    its column."""
    section: str = ""
    paragraph: int | None = None
    """The paragraph it is set in (or after), if the paragraphs are cut
    from the PDF."""
    at: int | None = None
    """Where in that paragraph's text it is."""
    read: str | None = None
    """The number read from the PDF's text, before it is checked."""
    key: str = ""
    """Its number, or for one without, a key such as ``"p22@233"``
    (:mod:`miragold.numbering`)."""
    note: str = ""
    """Why its number is not the one read, if it is not."""
    size: float = 0.0
    """The type size most of its characters are set in, in points."""
    down: float | None = None
    """How far its top is below the top of its page, in points: where it is,
    for a key that stays put when equations above it are found or lost."""


def _whole_lines(page: Sequence[Line], columns: Sequence[float] = ()) -> list[str]:
    """Each line's text with the pieces drawn next to it on its baseline
    (and close to it, in its column: not past the next of ``columns``), over
    any bits of maths (:data:`BIT`) between: a line of text a formula cuts
    in two, whole."""
    out = []
    for i, ln in enumerate(page):

        def same(k: int, ln: Line = ln) -> bool:
            return abs(page[k].y - ln.y) < 1

        lo = i
        while lo > 0 and (same(lo - 1) or len(page[lo - 1].text) <= BIT):
            lo -= 1
        hi = i
        while hi + 1 < len(page) and (same(hi + 1) or len(page[hi + 1].text) <= BIT):
            hi += 1
        pieces = sorted(
            (page[k] for k in range(lo, hi + 1) if same(k)), key=lambda p: p.x
        )
        # from the line's own piece out, while the gaps are small
        at = pieces.index(ln)
        start, end = at, at
        while start > 0 and _near(pieces[start - 1 : start + 1], columns):
            start -= 1
        while end + 1 < len(pieces) and _near(pieces[start : end + 2], columns):
            end += 1
        out.append(" ".join(p.text for p in pieces[start : end + 1]))
    return out


def _near(pieces: Sequence[Line], columns: Sequence[float]) -> bool:
    """Whether the last of ``pieces`` (left to right) starts within a few
    ems of where the others (roughly) reach, in the same column."""
    *left, right = pieces
    reach = max(p.x + CHAR * p.size * len(p.text) for p in left)
    return right.x - reach < 3 * max(p.size for p in pieces) and not any(
        left[0].x + ALIGNED < c <= right.x + ALIGNED for c in columns
    )


def display_equations(
    pages: Sequence[Sequence[Line]],
    style: Layout,
    skip: set[tuple[int, int]] = frozenset(),
    width: float = 612,
    height: float = 792,
) -> list[Equation]:
    """Display equations: runs of lines between lines of text that hold a
    formula or an equation's number.

    A line of text is at a column's edge (or indented, or starts an item
    in a list a little in from it: :data:`LIST_ITEM`, :data:`LIST_INDENT`,
    or is long and wordy, with the rest of its line if a formula cuts it
    in two: :data:`PROSE_WORDS`, :func:`_whole_lines`; or ends a sentence where a
    wordy line just above it starts), has two words (and
    no maths sign, if short), is one word, or ends a sentence, and is in a type size text is set in or nearly a full
    line long; a number at its end makes it an equation's unless it is
    nearly a full line long (as in ``"…and (2)"``). The lines in ``skip``
    (running heads, headings) are neither. Bits of a run on the baseline of
    the text just above or below it are a formula in the line, not a
    display; so are bits between two lines of text too close for a display
    (:data:`ROOM`). A run is cut into equations by its rows (:func:`rows`,
    :func:`_equations`); a run with no number is kept only if it has a
    formula and some extra space between it and the text. ``width`` is the
    page's, for the box of an equation in the last column; ``height`` too,
    for how far down the page each is.
    """
    chars: Counter[float] = Counter()
    for page in pages:
        for ln in page:
            if style.aligned(ln.x) == "start":
                chars[round(ln.size, 1)] += len(ln.text)
    sizes = [style.size, *(s for s, n in chars.items() if n >= TEXT_SIZE)]
    usual = style.spacing.get(round(style.size), 1.2 * style.size)

    def page_columns(page: Sequence[Line]) -> list[float]:
        # edges three full lines of text start at
        full = Counter(
            s
            for ln in page
            for s in style.starts
            if abs(ln.x - s) <= ALIGNED and len(ln.text) >= 0.5 * style.full
        )
        return [s for s in style.starts if full[s] >= 3]

    on_page = [page_columns(page) for page in pages]
    whole = {
        id(ln): t
        for page, columns in zip(pages, on_page, strict=True)
        for ln, t in zip(page, _whole_lines(page, columns), strict=True)
    }

    def wordy(ln: Line) -> bool:
        t = whole.get(id(ln), ln.text)
        return len(t) >= style.full and len(PROSE.findall(t)) >= PROSE_WORDS

    def text(ln: Line) -> bool:
        item = bool(LIST_ITEM.match(ln.text)) and any(
            s - ALIGNED <= ln.x <= s + LIST_INDENT * style.size for s in style.starts
        )
        return (
            (style.aligned(ln.x) != "" or item or wordy(ln))
            and "/gid" not in ln.text
            and (
                not EQUATION_NUMBER.search(ln.text) or len(ln.text) >= 0.6 * style.full
            )
            and (
                any(abs(ln.size - s) <= SAME_SIZE for s in sizes)
                or len(ln.text) >= 0.5 * style.full
            )
            and bool(
                TWO_WORDS.search(ln.text)
                and (len(ln.text) >= 0.5 * style.full or not OPERATOR.search(ln.text))
                or ENDS_TEXT.search(ln.text)
                or WORD.fullmatch(ln.text)
                or item
            )
        )

    def column(columns: list[float], xs: list[float]) -> tuple[float, float]:
        left = max((s for s in columns if s <= min(xs) + ALIGNED), default=0)
        right = min((s for s in columns if s > max(xs) + ALIGNED), default=width)
        return left, right

    out: list[Equation] = []
    for p, page in enumerate(pages):
        free = [(p, i) not in skip and not text(ln) for i, ln in enumerate(page)]
        # the short last line of a wordy run (a legend set in from the
        # column), where that line starts, ending its sentence
        for i in range(1, len(page)):
            ln, prev = page[i], page[i - 1]
            if (
                free[i]
                and not free[i - 1]
                and wordy(prev)
                and abs(ln.x - prev.x) <= ALIGNED
                and abs(ln.size - prev.size) <= SAME_SIZE
                and ENDS_TEXT.search(ln.text)
            ):
                free[i] = False
        columns = on_page[p]
        # each line of text on the page: its baseline, where it starts and
        # (roughly) ends, short of the next column, and its size
        spans = [
            (
                ln.y,
                ln.x,
                min(
                    ln.x + CHAR * ln.size * len(ln.text),
                    min((c for c in columns if c > ln.x + ALIGNED), default=width),
                ),
                ln.size,
            )
            for i, ln in enumerate(page)
            if not free[i] and (p, i) not in skip
        ]

        def tucked(ln: Line, spans: list = spans) -> bool:
            over = [
                (y, size)
                for y, left, right, size in spans
                if left - ln.size <= ln.x <= right + ln.size
            ]
            above = min((o for o in over if o[0] > ln.y + 1), default=None)
            below = max((o for o in over if o[0] <= ln.y + 1), default=None)
            return (
                above is not None
                and below is not None
                and above[0] - below[0]
                < ROOM * style.spacing.get(round(above[1]), 1.2 * above[1])
            )

        i = 0
        while i < len(page):
            if not free[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(page) and free[j + 1]:
                j += 1
            above = page[i - 1] if i > 0 and text(page[i - 1]) else None
            below = page[j + 1] if j + 1 < len(page) and text(page[j + 1]) else None
            run = [
                k
                for k in range(i, j + 1)
                if "/gid" not in page[k].text
                and not any(
                    n is not None and abs(page[k].y - n.y) < 0.6 * n.size
                    for n in (above, below)
                )
            ]
            i = j + 1
            if (
                not run
                or (above is None and below is None)
                or all(tucked(page[k]) for k in run)
            ):
                continue
            if not any(EQUATION_NUMBER.search(page[k].text) for k in run):
                top = max(page[k].y + page[k].size for k in run)
                bottom = min(page[k].y for k in run)
                apart = (above is not None and above.y - top > ASIDE * usual) or (
                    below is not None and bottom - below.y - below.size > ASIDE * usual
                )
                if not apart or not any(MATHS.search(page[k].text) for k in run):
                    continue
            groups = _equations(page, rows(page, run, usual))
            # each fills the space between the text above and below it,
            # split halfway between its neighbours
            tops = [max(page[k].y + page[k].size for k in g) for _, g in groups]
            bottoms = [
                min(page[k].y - 0.25 * page[k].size for k in g) for _, g in groups
            ]
            for n, (number, lines) in enumerate(groups):
                top = (
                    (bottoms[n - 1] + tops[n]) / 2
                    if n
                    else above.y - 0.25 * above.size
                    if above is not None
                    else tops[0] + usual
                )
                bottom = (
                    (bottoms[n] + tops[n + 1]) / 2
                    if n + 1 < len(groups)
                    else below.y + 0.8 * below.size
                    if below is not None
                    else bottoms[n] - usual
                )
                # the text drawn before or after it may not be printed above
                # or below it
                top, bottom = max(top, tops[n]), min(bottom, bottoms[n])
                left, right = column(columns, [page[k].x for k in lines])
                sizes: Counter[float] = Counter()
                for k in lines:
                    sizes[page[k].size] += len(page[k].text)
                out.append(
                    Equation(
                        p + 1,
                        lines,
                        number,
                        " ".join(page[k].text for k in lines),
                        (left, bottom, right, top),
                        size=sizes.most_common(1)[0][0],
                        down=height - tops[n],
                    )
                )
    return out


def rows(page: Sequence[Line], run: list[int], usual: float) -> list[list[int]]:
    """A run's lines in rows, top to bottom: lines whose height overlaps,
    or nearly (as the parts of a fraction do)."""
    out: list[list[int]] = []
    low = 0.0
    for k in sorted(run, key=lambda k: -(page[k].y + page[k].size)):
        line = page[k]
        if not out or line.y + line.size < low - ROW_GAP * usual:
            out.append([])
            low = line.y
        out[-1].append(k)
        low = min(low, line.y - 0.25 * line.size)
    return out


def _equations(
    page: Sequence[Line], rows: list[list[int]]
) -> list[tuple[str | None, list[int]]]:
    """Rows made into equations, top to bottom, each with its number.

    A row with several numbers is first split, each line going with the
    nearest. A row goes with the equation above it if it goes on from it (it starts
    with ``"+"`` or ``"="``, say) and they do not both have a number, if it
    has neither a formula nor a number, or if it is only a number and the
    equation above has none. Equations with neither are left out.
    """
    split: list[list[int]] = []
    for row in rows:
        # equations set close together, one row: each line goes with the
        # nearest number
        numbers = {
            page[k].y: m.group(1)
            for k in row
            if (m := EQUATION_NUMBER.search(page[k].text))
        }
        if len(set(numbers.values())) < 2:
            split.append(row)
            continue
        parts: dict[float, list[int]] = {y: [] for y in sorted(numbers, reverse=True)}
        for k in row:
            parts[min(parts, key=lambda y: abs(y - page[k].y))].append(k)
        split.extend(part for part in parts.values() if part)
    out: list[tuple[str | None, list[int]]] = []
    for row in split:
        texts = [page[k].text for k in row]
        number = next(
            (m.group(1) for t in texts if (m := EQUATION_NUMBER.search(t))), None
        )
        first = page[min(row, key=lambda k: page[k].x)].text
        only_number = all(EQUATION_NUMBER.match(t.strip()) for t in texts)
        if out and (
            (GOES_ON.match(first) and not (number and out[-1][0]))
            or not (number or any(MATHS.search(t) for t in texts))
            or (only_number and out[-1][0] is None)
        ):
            above, lines = out[-1]
            out[-1] = (above or number, lines + row)
        else:
            out.append((number, list(row)))
    return [
        (n, lines)
        for n, lines in out
        if n or any(MATHS.search(page[k].text) for k in lines)
    ]


def find_equations(
    printed: Sequence[Sequence[Line]], width: float, height: float = 792
) -> list[Equation]:
    """A PDF's display equations (:func:`display_equations`), from its
    printed lines (:func:`read_lines`) and its pages' width and height,
    numbered (:func:`number_equations`)."""
    pages = facing(printed)
    texts = ["\n".join(ln.text for ln in page) for page in pages]
    found = display_equations(pages, layout(pages), running_lines(texts), width, height)
    for e in found:
        e.read = e.number
    number_equations(found)
    return found


def number_equations(
    equations: Sequence[Equation],
    corrections: Mapping[str, str | None] = {},
) -> None:
    """Give each equation its number and key from the number read for it,
    checked for order, and the auditor's ``corrections``
    (:func:`miragold.numbering.settle`)."""
    items = [numbering.Item(e.page, e.read, down=e.down) for e in equations]
    for e, n in zip(equations, numbering.settle(items, corrections), strict=True):
        e.number, e.key, e.note = n.number, n.key, n.note


def number_records(
    records: Sequence[dict],
    corrections: Mapping[str, str | None] = {},
) -> None:
    """:func:`number_equations` for equations as ``equations.json`` lists
    them; a number from the publisher's XML (``"trusted"``) is not checked
    for order."""
    items = [
        numbering.Item(
            r["page"],
            r.get("read", r["number"]),
            bool(r.get("trusted")),
            r.get("down"),
        )
        for r in records
    ]
    for r, n in zip(records, numbering.settle(items, corrections), strict=True):
        r["number"], r["key"], r["note"] = n.number, n.key, n.note


def record(e: Equation) -> dict:
    """An equation as ``equations.json`` lists it."""
    return {
        "page": e.page,
        "number": e.number,
        "key": e.key,
        "read": e.read,
        "note": e.note,
        "section": e.section,
        "paragraph": e.paragraph,
        "at": e.at,
        "text": e.text,
        "box": [round(v, 1) for v in e.box],
        "size": round(e.size, 1),
        "down": round(e.down) if e.down is not None else None,
        "picture": None,
    }


ALIKE = 0.6
"""How alike (:func:`_alike`) an equation in the XML and one found in the
PDF must be to be paired by their text."""


def _alike(a: str, b: str) -> float:
    """How alike two equations' texts are, 0 to 1: the letters and digits
    they share, in any order (a formula's layout in a PDF's text is lost)."""
    ca, cb = Counter(c for c in a if c.isalnum()), Counter(c for c in b if c.isalnum())
    total = sum(ca.values()) + sum(cb.values())
    return 2 * sum((ca & cb).values()) / total if total else 0.0


def _align(listed: Sequence[dict], found: Sequence[Equation]) -> list[tuple]:
    """Pairs of the XML's and the PDF's equations, in order, that are most
    alike in all (each at least :data:`ALIKE`), skipping those in either
    with no partner."""
    n, m = len(listed), len(found)
    alike = [[_alike(r.get("text", ""), e.text) for e in found] for r in listed]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1])
            if alike[i][j] >= ALIKE:
                best[i][j] = max(best[i][j], alike[i][j] + best[i + 1][j + 1])
    out, i, j = [], 0, 0
    while i < n and j < m:
        if alike[i][j] >= ALIKE and best[i][j] == alike[i][j] + best[i + 1][j + 1]:
            out.append((listed[i], found[j]))
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return out


def match_equations(listed: Sequence[dict], found: Sequence[Equation]) -> list[dict]:
    """The publisher's equations (:func:`jats_equations`), each with the page
    and box of the one found in the PDF with its number.

    Equations without a number are paired in order, between the same two
    numbered ones, where the XML and the PDF have as many; if the XML
    numbers none, all are paired in order, if there are as many. Where the
    counts differ (an equation not found, or something found that is not
    one), they are paired by their text (:func:`_align`). A row the XML sets
    apart that goes on from the one above (it starts with ``"+"``, say) is
    given that one's place. The rest have no page or box.
    """

    def between(items: Sequence, number) -> dict:
        out: dict[str | None, list] = {}
        last = None
        for item in items:
            if number(item):
                last = number(item)
            else:
                out.setdefault(last, []).append(item)
        return out

    numbered: dict[str, Equation] = {}
    for e in found:
        if e.number:
            numbered.setdefault(e.number, e)
    # an XML that numbers no equation is paired with the PDF in order
    uses_numbers = any(r["number"] for r in listed)
    printed = between(found, lambda e: e.number if uses_numbers else None)
    paired: dict[int, Equation] = {}
    for last, items in between(listed, lambda r: r["number"]).items():
        here = printed.get(last, [])
        pairs = (
            zip(items, here, strict=True)
            if len(here) == len(items)
            else _align(items, here)
        )
        paired.update((id(r), e) for r, e in pairs)
    out = []
    e = None
    for r in listed:
        # a row the XML sets apart that goes on from the equation above
        # ("+ b") is printed as part of it
        goes_on = e if not r["number"] and GOES_ON.match(r.get("text", "")) else None
        e = numbered.get(r["number"]) if r["number"] else paired.get(id(r))
        e = e or goes_on
        out.append(
            {
                "page": e.page if e else None,
                **r,
                "box": record(e)["box"] if e else None,
                "size": record(e)["size"] if e else None,
                "down": record(e)["down"] if e else None,
                "picture": None,
            }
        )
    return out


def draw_equations(folder: Path, pdf: Path, records: Sequence[dict]) -> None:
    """Write a picture of each equation with a box, as printed, into
    ``folder``'s ``equations/`` folder (``001.png`` for the first listed),
    replacing any there, and give each its picture's path (or ``None``)."""
    out = folder / PICTURES.name
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    placed = [r for r in records if r["box"]]
    drawn = pictures.draw(pdf, [(r["page"], tuple(r["box"])) for r in placed])
    images = dict(zip(map(id, placed), drawn, strict=True))
    for n, r in enumerate(records, 1):
        r["picture"] = None
        if id(r) in images:
            (out / f"{n:03d}.png").write_bytes(images[id(r)])
            r["picture"] = f"{PICTURES.name}/{n:03d}.png"


def numbering_note(records: Sequence[dict], corrections: numbering.Corrections) -> str:
    """What to check in the listed equations' numbers: numbers read but out
    of order, gaps in the sequence, and corrections that name no equation;
    ``""`` if none."""
    out = []
    rejected = sum(r.get("note", "").startswith("Read ") for r in records)
    if rejected:
        out.append(
            f"{plural(rejected, 'number')} read from the PDF "
            f"{'were' if rejected != 1 else 'was'} out of order and not used "
            "(each says so in its note)."
        )
    gaps = numbering.gaps([r["number"] for r in records])
    if gaps:
        out.append(f"Missing from the sequence: {'; '.join(gaps)}.")
    items = [
        numbering.Item(r["page"], r.get("read"), down=r.get("down")) for r in records
    ]
    if unused := numbering.unused(items, corrections):
        out.append(
            f"{numbering.CORRECTIONS} names equations not listed: {'; '.join(unused)}."
        )
    if out:
        out.append(
            f"Where a number is wrong, give the printed one in {numbering.CORRECTIONS}."
        )
    return " ".join(out)


def write_equations(folder: Path, records: Sequence[dict]) -> None:
    """Write ``equations.json`` into ``folder``."""
    (folder / EQUATIONS_FILE.name).write_text(
        json.dumps(list(records), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


TYPED = PurePosixPath("derivations/equations.yaml")
PAGE = PurePosixPath("work/equations.html")
KATEX = Path(__file__).parent / "katex"
ZOOM = 2.5
"""Screen pixels per printed point, for the picture and the typed version
alike, so the two are drawn the same size."""
SIZE = 10.0
"""Type size (points) for an equation listed without one."""
_FONT = re.compile(
    r'url\(fonts/([\w-]+)\.woff2\) format\("woff2"\)(?:,url\([^)]*\) format\("\w+"\))*'
)


@dataclass(frozen=True)
class Typed:
    """The auditor's version of one equation."""

    latex: str
    note: str = ""


def read_typed(path: Path) -> dict[str, Typed]:
    """The typed versions in ``path`` (see the module's description), by
    key; none if there is no file.

    Raises ``ValueError`` naming the entry that is not LaTeX text or a
    mapping with ``latex`` (and optionally ``note``).
    """
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        # a mistake in the file, not in the code
        raise ValueError(f"{path} should map equation numbers to LaTeX")  # noqa: TRY004
    out = {}
    for k, v in data.items():
        if isinstance(v, str):
            v = {"latex": v}
        if (
            not isinstance(v, dict)
            or not isinstance(v.get("latex"), str)
            or not isinstance(v.get("note", ""), str)
            or set(v) - {"latex", "note"}
        ):
            raise ValueError(
                f"{path}: equation {k}: give LaTeX text, or latex: and note:"
            )
        out[str(k)] = Typed(v["latex"].strip(), v.get("note", "").strip())
    return out


def _data_uri(path: Path, kind: str) -> str:
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def _katex() -> str:
    """KaTeX's style sheet, with its fonts in it, and its script."""

    def font(m: re.Match) -> str:
        uri = _data_uri(KATEX / "fonts" / f"{m[1]}.woff2", "font/woff2")
        return f'url({uri}) format("woff2")'

    css = _FONT.sub(font, (KATEX / "katex.min.css").read_text(encoding="utf-8"))
    js = (KATEX / "katex.min.js").read_text(encoding="utf-8")
    return f"<style>{css}</style>\n<script>{js}</script>"


STYLE = """
:root { --ink: #1b1b1b; --muted: #5f5f5f; --rule: #d9d9d9; --soft: #f5f5f3;
  --bg: #fff; --miss: #a65d12; }
body { background: var(--bg); color: var(--ink); font: 15px/1.5 system-ui, sans-serif;
  margin: 0 auto; max-width: 72rem; padding: 24px 16px 48px; }
h1 { font-size: 1.4rem; margin: 0 0 4px; }
.lede { color: var(--muted); margin: 0 0 20px; }
nav { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
nav button { font: inherit; font-size: 13px; padding: 4px 10px; border: 1px solid var(--rule);
  border-radius: 14px; background: var(--bg); cursor: pointer; }
nav button[aria-pressed="true"] { background: var(--ink); color: var(--bg); border-color: var(--ink); }
.eq { border-top: 1px solid var(--rule); padding: 14px 0; }
.eq h2 { font-size: 1rem; margin: 0 0 8px; }
.eq h2 span { color: var(--muted); font-weight: 400; font-size: 13px; margin-left: 8px; }
.pair { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 22rem), 1fr)); gap: 12px; }
.pair > div { background: var(--soft); border-radius: 6px; padding: 10px; overflow-x: auto;
  min-width: 0; }
.label { font-size: 12px; color: var(--muted); margin: 0 0 6px; }
.pair img { display: block; background: #fff; }
.missing { color: var(--miss); font-size: 13px; margin: 0; }
.note { font-size: 13px; margin: 6px 0 0; }
.note.number { color: var(--miss); margin: 0 0 8px; }
details { margin-top: 8px; font-size: 13px; color: var(--muted); }
pre { white-space: pre-wrap; word-break: break-word; font-size: 12px; margin: 4px 0 0; }
.tex-error { color: var(--miss); }
.tex .katex-display { margin: 0; text-align: left; }
.tex .katex-display > .katex { text-align: left; font-size: 1em; }
"""

SCRIPT = """
document.querySelectorAll(".tex").forEach((el) => {
  try {
    katex.render(el.dataset.tex, el, {displayMode: true, throwOnError: true});
  } catch (e) {
    el.classList.add("tex-error");
    el.textContent = "Could not draw this LaTeX: " + e.message;
  }
});
const buttons = document.querySelectorAll("nav button");
buttons.forEach((b) => b.addEventListener("click", () => {
  buttons.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
  document.querySelectorAll(".eq").forEach((eq) => {
    eq.hidden = b.dataset.show !== "all" && !eq.classList.contains(b.dataset.show);
  });
}));
"""


def _picture_html(path: Path, title: str) -> str:
    """The picture at ``path``, drawn :data:`ZOOM` pixels to the point."""
    data = path.read_bytes()
    width, height = struct.unpack(">II", data[16:24])
    w, h = (round(v / pictures.SCALE * ZOOM) for v in (width, height))
    return (
        f'<img src="{_data_uri(path, "image/png")}" width="{w}" height="{h}" '
        f'alt="{html.escape(title)} as printed">'
    )


def _typed_html(t: Typed | None, size: float) -> str:
    """The typed version, drawn at the printed ``size`` (points)."""
    if t is None:
        return f'<p class="missing">Not typed in yet ({TYPED}).</p>'
    note = f'<p class="note">{html.escape(t.note)}</p>' if t.note else ""
    return (
        f'<div class="tex" style="font-size: {size * ZOOM:.1f}px" '
        f'data-tex="{html.escape(t.latex)}"></div>{note}'
        f"<details><summary>LaTeX</summary><pre>{html.escape(t.latex)}</pre></details>"
    )


def page(workspace: Path) -> tuple[str, int, int, list[str]]:
    """The comparison page for ``workspace``, the number of equations, how
    many are typed in, and the typed keys that match no equation."""
    listed, fixes = numbered(workspace)
    typed = read_typed(workspace / TYPED)
    keys = [r["key"] for r in listed]
    matched = numbering.match_typed(keys, typed)
    by_key = {k: typed[t] for t, k in matched.items()}
    typed_as = {k: t for t, k in matched.items() if t != k}
    blocks = []
    for n, (r, k) in enumerate(zip(listed, keys, strict=True), 1):
        t = by_key.get(k)
        title = f"Equation {k}"
        where = []
        if r.get("page"):
            where.append(f"page {r['page']}")
            if r["number"] and r.get("down") is not None:
                where.append(f"place p{r['page']}@{r['down']}")
        if not r["number"]:
            where.insert(0, "no number printed")
        if r.get("section"):
            where.append(f"{r['section']}, paragraph {r['paragraph']}")
        if k in typed_as:
            where.append(f"typed in as {typed_as[k]}")
        printed = (
            _picture_html(workspace / FOLDER / r["picture"], title)
            if r.get("picture")
            else '<p class="missing">No picture: not found in the PDF.</p>'
        )
        note = (
            f'<p class="note number">{html.escape(r["note"])}</p>'
            if r.get("note")
            else ""
        )
        blocks.append(
            f'<section class="eq {"typed" if t else "untyped"}" id="eq-{n}">'
            f"<h2>{html.escape(title)}<span>{html.escape(' · '.join(where))}</span></h2>"
            f"{note}"
            f'<div class="pair"><div><p class="label">As printed</p>{printed}</div>'
            f'<div><p class="label">Typed in</p>{_typed_html(t, r.get("size") or SIZE)}</div></div>'
            f"<details><summary>Text the extract step read</summary>"
            f"<pre>{html.escape(r.get('text') or '')}</pre></details></section>"
        )
    unmatched = [k for k in typed if k not in matched]
    done = len(matched)
    extra = (
        f'<p class="missing">Typed in, but no equation listed with this number: '
        f"{html.escape(', '.join(unmatched))}.</p>"
        if unmatched
        else ""
    )
    if check := numbering_note(listed, fixes):
        extra += f'<p class="missing">{html.escape(check)}</p>'
    body = (
        "<h1>Equations: as printed and as typed in</h1>"
        f'<p class="lede">{len(listed)} equations; {done} typed in '
        f"({TYPED}). Pictures are from the PDF; check each typed version "
        "against its picture, symbol by symbol.</p>"
        f"{extra}<nav>"
        '<button data-show="all" aria-pressed="true">All</button>'
        '<button data-show="typed" aria-pressed="false">Typed in</button>'
        '<button data-show="untyped" aria-pressed="false">Not typed in</button>'
        f"</nav>{''.join(blocks)}"
    )
    text = (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Equations</title>{_katex()}<style>{STYLE}</style></head>"
        f"<body>{body}<script>{SCRIPT}</script></body></html>\n"
    )
    return text, len(listed), done, unmatched


def numbered(workspace: Path) -> tuple[list[dict], dict]:
    """The listed equations, numbered with the auditor's corrections
    (:func:`number_records`), and the corrections."""
    listed = json.loads((workspace / EQUATIONS_FILE).read_text(encoding="utf-8"))
    fixes = numbering.read_corrections(workspace / numbering.CORRECTIONS)
    number_records(listed, fixes)
    return listed, fixes


def write_page(workspace: Path) -> str:
    """Write ``work/equations.html`` and say what is in it."""
    if not (workspace / EQUATIONS_FILE).is_file():
        raise FileNotFoundError(
            f"no {EQUATIONS_FILE} in {workspace}; run miragold extract first"
        )
    listed, fixes = numbered(workspace)
    write_equations(workspace / FOLDER, listed)
    text, n, done, unmatched = page(workspace)
    (workspace / PAGE).write_text(text, encoding="utf-8")
    out = f"Wrote {PAGE}: {n} equations, {done} typed in. Open it in a browser."
    if check := numbering_note(listed, fixes):
        out += f"\n{check}"
    if unmatched:
        out += (
            f"\nTyped in {TYPED}, but no equation has this number: "
            f"{', '.join(unmatched)}."
        )
    return out
