# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Paragraphs cut from the PDF's printed lines, when there is no XML or Word file.

:func:`pdf_paragraphs` removes running headers and footers, takes the
sections from :class:`~miragold.sections.Sections`, starts a paragraph at
an indented line or after extra space, and tells legends from the body
by their type size, even where the PDF mixes the two. The breaks are a
best guess, so the paragraphs are marked ``approximate``; the reference
list and text in other type sizes (labels in figures, table cells) are
left out, and counted. :class:`Words` mends what the text layer's spaces
and line-end hyphens leave unclear, from the paper's own words.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from miragold.equations import Equation
from miragold.locate import SENTENCE
from miragold.paragraphs import (
    equation_mark,
    split_page_starts,
)
from miragold.pdflines import (
    ALIGNED,
    ENDS_SENTENCE,
    SAME_SIZE,
    STARTS_SENTENCE,
    Layout,
    Line,
    facing,
    layout,
)
from miragold.running import running_lines
from miragold.sections import (
    FRONT,
    SEPARATOR,
    Heading,
    Place,
    Sections,
    compact,
    heading_key,
    standard_kind,
)

RUN_IN = re.compile(r"(abstract|summary)\b[.:]?\s+", re.IGNORECASE)
"""A heading printed at the start of the abstract's first line."""


LEGEND = re.compile(r"^(Figure|Fig\.?|Table)\s+(\d+)\s*[.:|](?!\s*[a-z]{3,}\b)\s*")
"""A legend's label (``Figure 2.``, ``Fig. 2:``, ``Fig 2.``); not if a sentence
goes on after it (``Figure 2. shows``)."""


TEXT_SIZE_GAP = 1.0
"""How far from its label's line's size a legend's text may be set (points):
a bold label line in 7.5 pt over text in 7 pt; after the references, a label
in 9 pt over text in the body's 10 pt."""


BARE_LABEL = re.compile(r"^(Figure|Fig\.?|Table)\s+(\d+)\s+")
"""A legend's label with nothing after the number (``Figure 2 Task design``):
a label only if it is the line's opening words, set in their own font."""


def legend_label(line: Line, text: str) -> re.Match | None:
    """The legend label ``text`` (``line``'s text) starts with, if any:
    :data:`LEGEND`, or :data:`BARE_LABEL` in its own font."""
    if m := LEGEND.match(text):
        return m
    m = BARE_LABEL.match(text)
    if m and line.lead.strip() == m.group().strip() and line.lead_font != line.font:
        return m
    return None


SUPPLEMENT = re.compile(r"^Figure supplement\s+(\d+)\s*[.:|]\s*")
"""A figure supplement's title, listed under the figure's legend."""


SUPPLEMENT_LEGEND = re.compile(
    r"^Figure\s+(\d+)\s*[–—-]\s*figure\s+supplement\s+(\d+)\s*[.:|](?!\s*[a-z]{3,}\b)\s*"
)
"""A figure supplement's own legend label (``"Figure 2–figure supplement 1:"``),
as in a manuscript that prints those legends after the references."""


BOX = re.compile(r"(?i)(Author Summary|Significance(?: Statement)?)")
"""The title of a box set apart from the main text, such as an Author
Summary: with its lines in another font than the body's, it is read like a
legend, a section of its own among the body's lines."""
ONLINE = re.compile(r"^The online version of this article\b")
"""The note before that list, which says where the supplements are."""


CONTINUED = re.compile(
    r"^(?:Figure|Fig\.?|Table)\s+\d+\s+continued\b(.*)", re.IGNORECASE
)
"""A marker where a legend breaks across pages: ``"Figure 2 continued on next
page"`` under its first part, ``"Figure 2 continued"`` over the rest."""


SHORT = 0.85
"""Without indents or spacing to go by: a line shorter than this share of a
full line can end a paragraph."""


LEFT_OUT = {"references", "bibliography", "literaturecited"}

EVEN = 1.15
"""In an abstract, a gap between lines no wider than this times the gap
between its rows before is its own line spacing, and ends no paragraph."""


CITED = re.compile(r"[\d,–\-]+(?:, ?[\d–\-]+)*")
"""Citation numbers, as printed raised after a word: ``"12"``, ``"3–5, 9"``."""


GLYPHS = re.compile(r"(?:/gid\d+){3}")
"""Text in figure panels that the PDF stores as glyph numbers, not letters."""


UNREADABLE = "text in figures, stored as glyph numbers"


OTHER = "text in other type sizes (labels in figures, table cells, footnotes)"


NOTE = "notes under legends that say a figure has supplements online"


MARKER = "lines that say a legend is continued on another page"


OWN_SIZE = 2000
"""Characters a major section needs in one type size to have it as its own
body size."""


OWN_WIDTH = 0.3
"""A major section whose full lines are longer or shorter than the body's by
this share is set in its own width."""


EQUATIONS = "display equations (listed in equations.json)"


def _heading_lines(
    sections: Sections, lines: list[list[str]]
) -> tuple[dict, dict[tuple[int, int], int]]:
    """(page index, line) of each heading's lines, mapped to its place; and
    of a run-in heading's last line, mapped to where the paragraph's text
    starts in it."""
    out, cuts = {}, {}
    for page, start, place in sections.headings:
        title = sections.majors[place.major]
        if place.sub:
            title = sections.subsections[place.major][place.sub - 1]
        target, joined, p = heading_key(title), "", page - 1
        for i in range(start, min(start + 4, len(lines[p]))):
            line = lines[p][i]
            # letters the heading's numbering takes, on its first line
            skip = len(compact(line)) - len(heading_key(line)) if not joined else 0
            joined += heading_key(line) if not joined else compact(line)
            if joined and joined.startswith(target) and joined != target:
                need, k = skip + len(compact(line)) - (len(joined) - len(target)), 0
                while need > 0 and k < len(line):
                    need -= len(compact(line[k]))
                    k += 1
                cuts[(p, i)] = len(line) - len(line[k:].lstrip(" .:—"))
                break
            if not joined or not target.startswith(joined):
                break
            out[(p, i)] = place
            if joined == target:
                break
    return out, cuts


def _section_name(sections: Sections, place: Place) -> str:
    name = sections.title(place)
    if place.sub:
        name += SEPARATOR + sections.subsections[place.major][place.sub - 1]
    return name


class Words:
    """The words of a PDF's text layer, to tell what its line breaks and
    spaces leave unclear."""

    STOP = frozenset(
        [
            "a",
            "an",
            "the",
            "of",
            "to",
            "in",
            "on",
            "at",
            "by",
            "or",
            "as",
            "is",
            "be",
            "it",
            "we",
            "no",
            "so",
            "if",
            "and",
            "for",
            "not",
            "but",
        ]
    )
    """Short words never taken for a fragment of a longer one."""

    def __init__(
        self, texts: Sequence[str], ends: Sequence[tuple[str, str]] = ()
    ) -> None:
        """``texts`` are the pages' text; ``ends``, each word broken by a
        hyphen at a line's end that the PDF does not mark as the word's own
        (:attr:`Line.hyphen`), as its two parts."""
        joined = "\n".join(texts)
        self.count = Counter(w.lower() for w in re.findall(r"[A-Za-z]+", joined))
        self.count.update(
            w.lower() for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)+", joined)
        )
        self.pairs = Counter((a.lower(), b.lower()) for _, a, b in _pairs(joined))
        # hyphens at lines' ends known to belong to their word, or to break it
        kept = sum(bool(self.count[f"{a}-{b}".lower()]) for a, b in ends)
        broken = sum(
            bool(self.count[(a + b).lower()] and not self.count[f"{a}-{b}".lower()])
            for a, b in ends
        )
        # a PDF whose text never breaks a word with a hyphen (as Word's
        # exports do not) keeps the hyphens it cannot tell
        self.keeps_unclear = kept > 0 and broken == 0

    def keeps_hyphen(self, before: str, after: str) -> bool:
        """Whether the hyphen in ``before-`` at a line's end, then ``after``,
        belongs to the word: it does if the text has the word with its
        hyphen elsewhere, not if it has it without one; otherwise, if the
        text's other hyphens at lines' ends all belong to their words."""
        if self.count[f"{before}-{after}".lower()]:
            return True
        if self.count[(before + after).lower()]:
            return False
        return self.keeps_unclear

    def mend(self, text: str) -> tuple[str, list[int]]:
        """``text`` with spaces the PDF put inside words removed ("collap
        sed", "m ultiple", "on -line"), and where each removed space was.

        Two pieces are one word when the text has the joined word elsewhere
        and one piece never stands alone; a space between a word and a hyphen
        starting the next ("on -line") goes too. Numbers are left as they
        are: "3 7" could be two numbers."""
        gone = set()
        for space, a, b in _pairs(text):
            a, b = a.lower(), b.lower()
            pair = self.pairs[(a, b)]
            if (
                len(a + b) >= 4
                and self.count[a + b] > 0
                and a not in self.STOP
                and b not in self.STOP
                and (self.count[a] <= pair or self.count[b] <= pair)
            ):
                gone.add(space)
        for m in re.finditer(r"(?<=[A-Za-z0-9]) (?=-[a-z])", text):
            gone.add(m.start())
        mended = "".join(ch for i, ch in enumerate(text) if i not in gone)
        return mended, sorted(gone)


def _pairs(text: str) -> list[tuple[int, str, str]]:
    """Each two words one space apart, the second in lower case, with where
    the space is."""
    words = list(re.finditer(r"[A-Za-z]+", text))
    return [
        (m.end(), m.group(), n.group())
        for m, n in pairwise(words)
        if n.start() == m.end() + 1 and text[m.end()] == " " and n.group()[0].islower()
    ]


def _shift(offset: int, removed: Sequence[int]) -> int:
    """An offset into a text, after the characters at ``removed`` went."""
    return offset - sum(1 for r in removed if r < offset)


def _join(para: dict, line: Line, page: int, text: str | None = None) -> None:
    """Add a line's text (or ``text``, part of it) to a paragraph, joining
    a word hyphenated across lines: the hyphen stays if it belongs to the
    word (:attr:`Line.hyphen`, or :meth:`Words.keeps_hyphen` with the
    paragraph's ``words``), and goes if it only breaks the word."""
    text = line.text if text is None else text
    if para["text"]:
        hyphenated = re.search(r"([A-Za-z]+)-$", para["text"])
        after = re.match(r"[a-z]+", text)
        words = para.get("words")
        if hyphenated and para["hyphen"]:
            pass
        elif (
            hyphenated
            and after
            and not (words and words.keeps_hyphen(hyphenated.group(1), after.group()))
        ):
            para["text"] = para["text"][:-1]
        elif not hyphenated or not after:
            para["text"] += " "
    if para["pages"] and page > max(para["pages"]):
        para.setdefault("page_starts", [[0, min(para["pages"])]])
        para["page_starts"].append([len(para["text"]), page])
    para["text"] += text
    para["hyphen"] = line.hyphen
    para["pages"].add(page)


def pdf_paragraphs(
    pages: Sequence[Sequence[Line]],
    outline: Sequence[Heading],
    equations: Sequence[Equation] = (),
) -> tuple[list[dict], Counter[str]]:
    """Paragraphs cut from the PDF's printed lines, and lines left out.

    The body text is in the type size most major sections are mostly set
    in (the most common size if no one size wins), or, in a major section
    set mostly in another size (Methods, in some journals), that size, with
    that section's own indent and line length. A body paragraph starts at
    an indented line, or after more space than usual between lines; in a
    PDF with neither, it starts after a line that ends a sentence and is
    clearly shorter than a full line. A paragraph cut off by a figure goes
    on after it.

    A legend (a line starting ``"Figure 3."`` or ``"Table 1:"``, or
    ``"Figure 3"`` set in its own font, :func:`legend_label`) is its own
    section, ``"Figure 3 legend"``, and takes the lines in its own type size
    and left edge, wherever they fall among the body's, or in the size of
    the line below its label if that is a little off the label's
    (:data:`TEXT_SIZE_GAP`); its first sentence, the title, is its first
    paragraph. The reference list is left out except for legends printed
    after it, as in an author manuscript: from its heading, printed or in
    the outline, to the next standard heading (Methods, after it in some
    journals). A ``"Figure supplement 1."`` line
    under it starts ``"Figure 3—figure supplement 1 legend"``, as in the
    publisher's XML; the note before such a list ("The online version of
    this article includes…") is left out. So does a line labeled in full,
    ``"Figure 3–figure supplement 1:"``, as in a manuscript that prints the
    supplements' legends at its end. A legend that breaks across pages
    goes on in the same paragraph on the next page, and the lines that say so
    ("Figure 2 continued on next page") are left out. A box's title
    (:data:`BOX`, ``"Author Summary"``) above lines in another font than the
    body's starts a section named by it, which takes those lines as a legend
    does, so they are not read as headings. Lines in other type sizes are left
    out (and counted), and so is text before the first heading only if it
    is not body text either. Text before the first heading is in
    ``"Front matter"``, up to a paragraph that opens with a drop cap, which
    starts the ``"Main text"``; there, a note in another type size (an
    affiliation at a page's foot) between a paragraph and the rest of it
    does not end the paragraph.

    A heading the outline does not list is found by its font: a short line
    in the body's type size but all in another font (:meth:`Layout.heading`),
    or a few words in another font that start a paragraph and end in a full
    stop (:meth:`Layout.run_in`), or a short line in larger type, in any
    font (:meth:`Layout.raised`), with body text at a column's edge below
    it, or below its second line; a line on three or more pages (a label in
    the margin) is not one. A heading's second line, in its font, may start
    in lower case, and may end run in to the paragraph's first line
    (``"... (Figure 4A)."``). It names a section below the outline's,
    ``"Results › Accuracy › Experiment 2"``, or, if it names a different
    main section (``"Discussion"``), a major section.

    Where a new sentence starts after a short line, or after a figure or
    page break, without the layout's sign of a new paragraph, the
    paragraph's ``doubts`` lists the sentence's offset in its text: a
    break the layout may hide (:mod:`miragold.layout`).

    The lines of ``equations`` (:func:`display_equations`) are left out
    too: a mark (``"[Equation 3]"``) stands in the paragraph where each is
    set, and each equation is given that paragraph.
    """
    pages = facing(pages)
    in_equation = {(e.page - 1, i): e for e in equations for i in e.lines}
    set_in: dict[int, dict] = {}  # id of an equation: the paragraph it is in
    texts = ["\n".join(ln.text for ln in page) for page in pages]
    words = _words(pages, texts)
    sections = Sections(outline, texts)
    skip = running_lines(texts)
    headings, cuts = _heading_lines(sections, [t.splitlines() for t in texts])
    first = min(((p - 1, i) for p, i, _ in sections.headings), default=None)
    setting = _setting(pages, sections, first)
    style, by_layout = setting.style, setting.by_layout

    out: list[dict] = []
    left_out: Counter[str] = Counter()
    body: dict | None = None  # the open body paragraph
    legend: dict | None = None  # the open legend paragraph
    above: dict[str, Line] = {}  # the line before, in the body and the legend
    previous: Line | None = None  # the line before on the page, whatever it was

    def start(section: str, where: str, **extra) -> dict:
        para = {
            "section": section,
            "body": where,
            "text": "",
            "pages": set(),
            "words": words,
            **extra,
        }
        out.append(para)
        return para

    # headings not in the outline, each with the section it was found in: a
    # major section the outline leaves out, and one below the outline's levels
    major, major_where = "", ""
    minor, minor_where = "", ""
    minor_line: Line | None = None  # the last line of a heading
    opening: Line | None = None  # a run-in heading's first line, on its own

    def named(where: str) -> str:
        name = major if major and major_where == where else where
        return name + SEPARATOR + minor if minor and minor_where == where else name

    carried: dict | None = None  # a legend said to go on over the page
    # a front-matter paragraph a change of type size cut off mid-sentence,
    # with its last line
    cut_short: tuple[dict, Line] | None = None
    row_chars = 0  # characters in the body's last row, over all its pieces
    leading: float | None = None  # the gap between the open paragraph's rows
    box_title: Line | None = None  # a box's title (BOX), its text still to come
    for p, page in enumerate(pages):
        previous = None
        resumed, carried = carried, None
        for i, line in enumerate(page):
            text = line.text
            if (p, i) in headings:
                body = legend = None
                previous = line
                continue
            if (p, i) in skip or not text:
                continue
            cut = cuts.get((p, i))  # a run-in heading from the outline ends here
            if cut is not None:
                body = legend = None
                text = text[cut:]
            equation = in_equation.get((p, i))
            if equation is not None:
                if id(equation) not in set_in and body is not None:
                    set_in[id(equation)] = body
                    mark = equation_mark(equation.number)
                    _join(body, line, p + 1, mark)
                    body["hyphen"] = False
                    equation.at = len(body["text"]) - len(mark)
                left_out[EQUATIONS] += 1
                previous = line
                continue
            if GLYPHS.search(text):
                left_out[UNREADABLE] += 1
                continue
            front = first is None or (p, i) < first
            place = None if front else sections.at(p + 1, i)
            where = FRONT if place is None else _section_name(sections, place)
            if line.cap and front:  # the main text starts here, without a heading
                major, major_where, minor = "Main text", where, ""
            # in the reference list only legends are read, as an author
            # manuscript prints them there; the list may start at a heading
            # the outline leaves out, or places too late, and end at the next
            # standard heading (Methods, printed after it in some journals)
            name = named(where).split(SEPARATOR)[0]
            references = compact(name) in LEFT_OUT and not (
                standard_kind(text) and compact(text) not in LEFT_OUT
            )
            if references:
                body = None
                labeled = legend_label(line, text) or SUPPLEMENT_LEGEND.match(text)
                if not labeled and (legend is None or legend["body"] != where):
                    legend, previous = None, line
                    left_out[name] += 1
                    continue
            before = opening.text if opening is not None and previous is opening else ""
            is_body = setting.sized(line.size, place) or bool(
                # a run-in heading in smaller type, longer than the text after
                setting.sized(line.rest_size, place)
                and (cut is not None or style.run_in(line, before))
            )
            below = page[i + 1] if i + 1 < len(page) else None
            marker = CONTINUED.match(text)
            if marker:
                if legend is not None and marker.group(1).strip():
                    carried = legend
                left_out[MARKER] += 1
                continue
            if (  # the rest of a legend from the page before
                legend is None
                and resumed is not None
                and abs(line.size - resumed["size"]) <= SAME_SIZE
                and style.aligned(line.x, resumed["x"])
            ):
                legend, resumed = resumed, None
                above["legend"] = previous = line
                _join(legend, line, p + 1)
                continue
            if (  # a box's title, its text below in its own font
                BOX.fullmatch(text.strip())
                and below is not None
                and below.font != style.font
                and style.aligned(below.x, line.x)
            ):
                box_title = previous = line
                continue
            if box_title is not None and previous is box_title:
                # the box's first line, however far below its title
                legend = start(box_title.text.strip(), where, x=line.x, size=line.size)
                _join(legend, line, p + 1)
                above["legend"] = previous = line
                box_title = None
                continue
            own = SUPPLEMENT_LEGEND.match(text)
            if own:
                section = (
                    f"Figure {own.group(1)}—figure supplement {own.group(2)} legend"
                )
                legend = start(section, where, x=line.x, size=line.size, title=True)
                _join(legend, line, p + 1, text[own.end() :])
                above["legend"] = previous = line
                continue
            label = legend_label(line, text)
            if label:
                table = label.group(1) == "Table"
                section = f"{'Table' if table else 'Figure'} {label.group(2)} "
                section += "caption" if table else "legend"
                legend = start(section, where, x=line.x, size=line.size, title=True)
                if (  # its text set in a size a little off its label's line's
                    below is not None
                    and style.aligned(below.x, line.x)
                    and SAME_SIZE < abs(line.size - below.size) <= TEXT_SIZE_GAP
                    and (references or not setting.sized(below.size, place))
                ):
                    legend["text_size"] = below.size
                _join(legend, line, p + 1, text[label.end() :])
                above["legend"] = previous = line
                continue
            figure = legend and re.fullmatch(
                r"Figure (\d+)(?:—figure supplement \d+)? legend", legend["section"]
            )
            supplement = figure and SUPPLEMENT.match(text)
            if supplement:
                section = f"Figure {figure.group(1)}—figure supplement "
                section += f"{supplement.group(1)} legend"
                legend = start(section, where, x=line.x, size=line.size, title=True)
                _join(legend, line, p + 1, text[supplement.end() :])
                above["legend"] = previous = line
                continue
            if legend is not None and ONLINE.match(text):
                legend = start(
                    legend["section"],
                    where,
                    x=legend["x"],
                    size=legend["size"],
                    note=True,
                )  # never given text
                left_out[NOTE] += 1
                above["legend"] = previous = line
                continue
            if (  # set like the body: it ends where its lines stop running on
                legend is not None
                and not references
                and setting.sized(legend["size"], place)
                and not (
                    previous is above["legend"]
                    and style.aligned(line.x, legend["x"]) == "start"
                    and not style.spaced(previous, line, below)
                )
            ):
                legend = None
            if (
                legend is not None
                and any(
                    abs(line.size - size) <= SAME_SIZE
                    for size in (
                        legend["size"],
                        legend.get("text_size", legend["size"]),
                    )
                )
                and style.aligned(line.x, legend["x"])
            ):
                breaks = bool(
                    previous is above["legend"]
                    and style.spaced(previous, line, below)
                    and STARTS_SENTENCE.match(text)
                )
                if breaks:
                    sizes = {k: legend[k] for k in ("size", "text_size") if k in legend}
                    legend = start(legend["section"], where, x=legend["x"], **sizes)
                if legend.get("note"):
                    left_out[NOTE] += 1
                else:
                    _join(legend, line, p + 1)
                above["legend"] = previous = line
                continue
            if references:  # not the legend's: a page's margin, say
                left_out[name] += 1
                continue
            raised = (
                not is_body
                and not front
                and compact(text) not in setting.repeated
                and (
                    style.raised(line)
                    and setting.opens(page, i, place)
                    or (  # its second line
                        minor_line is not None
                        and previous is minor_line
                        and abs(line.size - minor_line.size) <= SAME_SIZE
                        and style.aligned(line.x) != ""
                    )
                )
            )
            if (  # citation numbers raised after the line before
                not is_body
                and body is not None
                and previous is not None
                and previous is above.get("body")
                and line.size < previous.size - SAME_SIZE
                and previous.y < line.y < previous.y + 0.8 * previous.size
                and line.x > previous.x
                and CITED.fullmatch(text.strip())
            ):
                body["text"] += text.strip()
                continue
            if (  # a run-in heading's first line, the rest starting the next
                not is_body
                and not front
                and below is not None
                and line.font != style.font
                and below.lead_font == line.font
                and setting.sized(below.rest_size, place)
                and style.run_in(below, before=text)
            ):
                opening = previous = line
                continue
            if not is_body and not front and not raised:
                left_out[OTHER] += 1
                previous = line
                continue
            here = setting.layout_for(line, place)
            # the line after a heading's line, in the heading's font, can be
            # its second line even if it starts in lower case
            continues = not front and minor_line is not None and previous is minor_line
            if not front and (
                raised
                or here.heading(
                    line, continued=continues and line.font == minor_line.font
                )
            ):
                kind = standard_kind(text)
                if continues:
                    minor += " " + text  # a heading on two lines
                elif kind and kind != standard_kind(named(where).split(SEPARATOR)[0]):
                    major, major_where, minor = text, where, ""
                else:
                    minor, minor_where = text, where
                body, minor_line, previous = None, line, line
                continue
            run_in = here.run_in(line, before) if not front and cut is None else ""
            if not run_in and continues and minor and cut is None:
                # a heading's last words, run into its paragraph's first line
                before = minor
                run_in = here.run_in(line, before, continued=True)
            if run_in:
                minor, minor_where = f"{before} {run_in[:-1]}".strip(), where
                body, text = None, text[len(run_in) :].lstrip()
            last = above.get("body")
            if body is None or body["body"] != where or line.cap:
                new = True
            elif by_layout:
                kind = here.aligned(line.x)
                # a symbol drawn above its line, such as a root sign, only
                # looks like a line of its own; the top of the next column
                # rises much further
                rises = (
                    previous is not None
                    and previous.y - 0.5 * line.size
                    < line.y
                    < previous.y + 2 * line.size
                )
                # a formula in the line can push it down, but a paragraph
                # does not end on a full line in the middle of a sentence,
                # even one read in pieces around the formula
                spaced = (
                    kind == "start"
                    and previous is last
                    and here.spaced(last, line, below)
                    and (
                        ENDS_SENTENCE.search(last.text) or row_chars < SHORT * here.full
                    )
                )
                # an abstract is one paragraph unless its layout says
                # otherwise: set wider apart than the body, its lines are
                # spaced evenly, and only a wider gap (or an indent) ends one
                if (
                    spaced
                    and (front or standard_kind(where) == "Abstract")
                    and leading is not None
                    and last.y - line.y < EVEN * leading
                ):
                    spaced = False
                # paragraphs set apart only by space show no gap at the top
                # of a page or column: there, a short line ending a sentence
                # ended one
                turned = (
                    here.indent is None
                    and kind == "start"
                    and line.y > last.y
                    and ENDS_SENTENCE.search(last.text)
                    and len(last.text) < SHORT * here.full
                    and STARTS_SENTENCE.match(text)
                )
                # rows that started at the same place, off the column's
                # edge, were a block set apart (an abstract, say)
                block_ends = (
                    spaced and here.aligned(above["row"].x) == "" and above["block"]
                )
                new = (
                    not rises
                    and kind == "indent"
                    or spaced
                    and here.aligned(above["row"].x) != ""
                    or turned
                    or block_ends
                )
                if block_ends and standard_kind(where) == "Abstract":
                    major, major_where, minor = "Main text", where, ""
                if front and abs(line.size - last.size) > SAME_SIZE:
                    new = True
            else:
                new = bool(
                    ENDS_SENTENCE.search(last.text)
                    and len(last.text) < SHORT * here.full
                    and STARTS_SENTENCE.match(text)
                )
            # a sentence that ends a short line, or the last line before a
            # figure or page break, may end a paragraph the layout hides
            if (
                not new
                and ENDS_SENTENCE.search(last.text)
                and STARTS_SENTENCE.match(text)
                and (previous is not last or len(last.text) < SHORT * here.full)
            ):
                body.setdefault("doubts", []).append(len(body["text"]) + 1)
            # in the front matter, a note in another type size (an
            # affiliation at the page's foot) can come between a paragraph
            # and the rest of it: a line in its size, at the column's edge,
            # going on with its sentence
            if (
                new
                and front
                and cut_short is not None
                and abs(line.size - cut_short[1].size) <= SAME_SIZE
                and here.aligned(line.x) == "start"
                and not STARTS_SENTENCE.match(text)
            ):
                new, body = False, cut_short[0]
            if new:
                if (
                    front
                    and body is not None
                    and last is not None
                    and setting.sized(last.size, place)
                    and abs(line.size - last.size) > SAME_SIZE
                    and not ENDS_SENTENCE.search(last.text)
                ):
                    cut_short = (body, last)
                elif (
                    cut_short is not None
                    and abs(line.size - cut_short[1].size) <= SAME_SIZE
                ):
                    cut_short = None  # a new paragraph in its size: it ended
                body = start(named(where), where)
                run_in = RUN_IN.match(text) if front else None
                if run_in:
                    body["section"] = run_in.group(1).capitalize()
                    text = text[run_in.end() :]
            _join(body, line, p + 1, text)
            # the row's first line: text after a raised citation number is
            # a line of its own, on the same baseline
            if new or last is None or abs(last.y - line.y) > 0.5 * line.size:
                row = above.get("row")
                if new or row is None:
                    leading = None
                elif 0 < row.y - line.y < 4 * line.size:  # not over a column
                    leading = row.y - line.y
                above["block"] = row is not None and abs(line.x - row.x) <= ALIGNED
                above["row"] = line
                row_chars = 0
            row_chars += len(line.text)
            above["body"] = previous = line
    _mend(out, words, equations, set_in)
    _split_titles(out)
    kept = _numbered(out)
    for e in equations:
        para = set_in.get(id(e))
        if para is not None:
            e.section, e.paragraph = para["section"], para.get("paragraph")
    return kept, left_out


def _words(pages: Sequence[Sequence[Line]], texts: Sequence[str]) -> Words:
    """The paper's words, with the words its lines' end hyphens split."""
    return Words(
        texts,
        [
            (m.group(1), n.group())
            for page in pages
            for above, below in pairwise(page)
            if not above.hyphen
            and (m := re.search(r"([A-Za-z]+)-$", above.text))
            and (n := re.match(r"[a-z]+", below.text))
        ],
    )


@dataclass
class _Setting:
    """How the body text is set, overall and in a major section set its own way."""

    style: Layout
    by_layout: bool
    """Whether paragraphs are told apart by indents or space (else by short lines)."""
    own_size: dict[int, float]
    """A major section's own body size, where it has one."""
    own_style: dict[int, Layout]
    repeated: set[str]
    """Lines on three or more pages (labels in the margin), never headings."""

    def sized(self, size: float, place: Place | None) -> bool:
        """Whether ``size`` is a body size at ``place``."""
        local = self.own_size.get(place.major) if place is not None else None
        return any(
            abs(size - s) <= SAME_SIZE
            for s in (self.style.size, local)
            if s is not None
        )

    def layout_for(self, line: Line, place: Place | None) -> Layout:
        """The layout ``line`` is set in: its major section's own, if in its size."""
        local = self.own_size.get(place.major) if place is not None else None
        if local is not None and abs(line.size - local) <= SAME_SIZE:
            return self.own_style[place.major]
        return self.style

    def opens(self, page: Sequence[Line], i: int, place: Place | None) -> bool:
        """Whether line ``i`` is followed, below it, by body text at a
        column's edge, perhaps after its own second line (a heading in
        larger type is; labels in a figure are not)."""
        for j in (i + 1, i + 2):
            if j >= len(page) or page[j].y >= page[j - 1].y:
                return False
            if self.sized(page[j].size, place) and self.style.aligned(page[j].x):
                return True
            if abs(page[j].size - page[i].size) > SAME_SIZE or not self.style.aligned(
                page[j].x
            ):
                return False
        return False


def _setting(
    pages: Sequence[Sequence[Line]],
    sections: Sections,
    first: tuple[int, int] | None,
) -> _Setting:
    """How the body text is set, from the lines after the first heading."""
    weight: dict[int, Counter[float]] = {}
    for p, page in enumerate(pages):
        for i, line in enumerate(page):
            if first is not None and (p, i) >= first:
                major = sections.at(p + 1, i).major
                weight.setdefault(major, Counter())[round(line.size, 1)] += len(
                    line.text
                )
    # the body size is the one most major sections are mostly set in, if
    # one size wins that vote: a long Methods section in smaller type, with
    # the legends, can outweigh the rest of the body
    votes = Counter(
        round(c.most_common(1)[0][0] * 2) / 2
        for c in weight.values()
        if c.most_common(1)[0][1] >= OWN_SIZE
    ).most_common(2)
    voted = (
        votes[0][0]
        if votes and (len(votes) == 1 or votes[0][1] > votes[1][1])
        else None
    )
    style = layout(pages, voted)
    by_layout = style.indent is not None or any(
        style.spaced(a, b)
        for page in pages
        for a, b in pairwise(page)
        if abs(a.size - style.size) <= SAME_SIZE
        and abs(b.size - style.size) <= SAME_SIZE
    )

    # a major section set in another type size (Methods, often) has its
    # own body size: the size of most of its text; so does a short piece of
    # back matter (a data availability statement, say) in smaller type
    own_size = {}
    for m, c in weight.items():
        size, n = c.most_common(1)[0]
        main = sum(k for s, k in c.items() if abs(s - style.size) <= SAME_SIZE)
        title = sections.title(Place(m, 0))
        back = standard_kind(title) == "Other" and compact(title) not in LEFT_OUT
        if (n >= OWN_SIZE or back) and main < 0.25 * c.total():
            own_size[m] = size

    # and is set its own way, as its lines show: its paragraphs may be
    # indented less, say
    def lines_of(m: int) -> list[list[Line]]:
        return [
            [
                ln
                for i, ln in enumerate(page)
                if (p, i) >= first and sections.at(p + 1, i).major == m
            ]
            for p, page in enumerate(pages)
        ]

    own_style = {m: layout(lines_of(m), size) for m, size in own_size.items()}
    # so is one in the body's size but set in its own width: Methods in one
    # wide column where the rest has two, say, so a heading there can be
    # longer than a full line of the rest
    for m, c in weight.items():
        main = sum(k for s, k in c.items() if abs(s - style.size) <= SAME_SIZE)
        if m in own_size or main < OWN_SIZE:
            continue
        own = layout(lines_of(m), style.size)
        if abs(own.full - style.full) > OWN_WIDTH * style.full:
            own_size[m], own_style[m] = style.size, own
    repeated = {
        t
        for t, n in Counter(
            t for page in pages for t in {compact(ln.text) for ln in page}
        ).items()
        if n >= 3
    }
    return _Setting(style, by_layout, own_size, own_style, repeated)


def _mend(
    out: list[dict], words: Words, equations: Sequence[Equation], set_in: dict
) -> None:
    """Take out the spaces the PDF put inside words, moving what points
    into the text (page starts, doubts, equations' places) to match."""
    for para in out:  # spaces the PDF put inside words
        para["section"] = words.mend(para["section"])[0]
        para["text"], removed = words.mend(para["text"])
        if removed:
            for s in para.get("page_starts", []):
                s[0] = _shift(s[0], removed)
            if para.get("doubts"):
                para["doubts"] = [_shift(d, removed) for d in para["doubts"]]
            for e in equations:
                if set_in.get(id(e)) is para and e.at is not None:
                    e.at = _shift(e.at, removed)


def _split_titles(out: list[dict]) -> None:
    """Make a legend's first sentence, its title, a paragraph of its own."""
    for n in range(len(out) - 1, -1, -1):
        para = out[n]
        parts = SENTENCE.split(para["text"], maxsplit=1)
        if para.get("title") and len(parts) == 2:
            rest = {**para, "text": parts[1]}
            if "page_starts" in para:
                at = para["text"].index(parts[1], len(parts[0]))
                para["page_starts"], rest["page_starts"] = split_page_starts(
                    para["page_starts"], at
                )
            out.insert(n + 1, rest)
            para["text"] = parts[0]


def _numbered(out: list[dict]) -> list[dict]:
    """The paragraphs with text, numbered within their sections, as written out."""
    count: Counter[str] = Counter()
    kept = []
    for para in out:
        if not para["text"]:
            continue
        count[para["section"]] += 1
        para["paragraph"] = count[para["section"]]
        kept.append(
            {
                "section": para["section"],
                "paragraph": count[para["section"]],
                "text": para["text"],
                "pages": sorted(para["pages"]),
                **(
                    {"page_starts": para["page_starts"]}
                    if len(para.get("page_starts", ())) > 1
                    else {}
                ),
                "approximate": True,
                **({"doubts": para["doubts"]} if para.get("doubts") else {}),
            }
        )
    return kept
