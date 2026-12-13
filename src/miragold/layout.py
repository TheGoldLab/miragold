# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Look over the paragraphs of a paper read from its PDF (decision 0034).

Without the publisher's XML or the authors' Word file,
:mod:`miragold.pdfparagraphs` guesses paragraphs, headings, and legends from
the page layout, and some guesses are wrong. This optional step hands an
assistant the whole paragraphs list in two parts:

- *Places* (spots) where a break is in doubt, each with the text around it,
  and one question of each: does a new paragraph start here? Every place
  needs an answer.
- *A look-over*: every paragraph under its label, its sentences numbered,
  with the sections and the figures the text cites with no legend found.
  The assistant names what looks wrong with fixes from a fixed list
  (:data:`Fix`): split, join, legend, heading, not_heading, section,
  clutter, missing.

The answer names places, never text, so no word of the paper can change;
the tool checks it and makes the fixes. Clutter is removed only where it is
short and recurs on other pages, or is a bare page or line number; other
clutter, and every *missing*, is listed for the user.

A spot is either

- a break the tool made where the paragraph before does not end a sentence
  or the next one does not start one, or
- a place inside a paragraph the extract step marked as doubtful (a
  paragraph's ``doubts``): a sentence after a short line, or after a figure
  or page break.

Breaks in the front matter (title, authors, affiliations) are not asked
about, nor the one after a legend's title, which the tool always splits off.
The reference list is left out of the task: no claim comes from it.

:func:`write_handoffs` writes one handoff, ``work/layout/handoffs/layout``,
and :func:`import_answer` checks a reply, keeps the paragraphs file as it
was in ``work/layout/before.json``, and writes the new one. Claim IDs are
built from paragraph numbers, so the step runs before segment, and not once
segment has an accepted answer.
"""

from __future__ import annotations

import datetime
import hashlib
import itertools
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field

from miragold import graph, handoffs, instructions, segment
from miragold.coverage import sentences
from miragold.handoffs import AnswerError, Problem, Problems
from miragold.paragraphs import (
    FIGURE_REF,
    LEGEND,
    PARAGRAPHS,
    SEPARATOR,
    Figure,
    figures_named,
    read_paragraphs,
)
from miragold.pdflines import ENDS_SENTENCE, STARTS_SENTENCE
from miragold.pdfparagraphs import LEFT_OUT
from miragold.pdftext import TEXT, read_pages
from miragold.schema import Frozen, NonEmptyStr
from miragold.sections import FRONT, compact
from miragold.words import plural

STEP = "layout"
NAME = "layout"
BEFORE = PurePosixPath("work/layout/before.json")
"""The paragraphs file as it was before the last accepted answer."""
CONTEXT = 200
"""Characters shown on each side of a spot."""
NOUNS = {"decisions": "decision", "fixes": "fix"}
LEGENDS = (" legend", " caption")
"""How the sections of figure legends and table captions end."""
ROUGH = 0.4
"""More spots than this per paragraph: the PDF's layout came out rough (in
the test set, the papers whose paragraphs were worst)."""
HEADING_WORDS = 20
"""The most words a paragraph taken for a heading may have."""
CLUTTER_WORDS = 15
"""The most words of clutter the tool removes by itself."""
PAGE_NUMBER = re.compile(r"\d{1,4}")


class Spot(Frozen):
    id: NonEmptyStr
    """``B1``, ``B2``, ... in reading order."""
    index: int
    """The paragraph in the paragraphs file: for a break the tool made, the
    one after it."""
    offset: int
    """Where in that paragraph the spot is; 0 for a break the tool made."""
    place: NonEmptyStr
    before: str
    after: str

    @property
    def broken(self) -> bool:
        """Whether the paragraphs file has a break here now."""
        return self.offset == 0


class Handoff(Frozen):
    name: NonEmptyStr
    instructions: NonEmptyStr
    paragraphs: NonEmptyStr
    """SHA-256 of the paragraphs file the task was written from."""
    spots: tuple[Spot, ...]


class Decision(Frozen):
    spot: NonEmptyStr
    new_paragraph: bool


def _one_sentence(value: object) -> object:
    """One sentence, ``7`` or ``[7]``, as the range ``[7, 7]``."""
    if isinstance(value, int) and not isinstance(value, bool):
        return (value, value)
    if isinstance(value, list | tuple) and len(value) == 1:
        return (value[0], value[0])
    return value


Sentences = Annotated[
    tuple[Annotated[int, Field(ge=1)], Annotated[int, Field(ge=1)]],
    BeforeValidator(_one_sentence),
]
"""First and last sentence, counted from 1, both included; one sentence may
be given as one number."""


class Split(Frozen):
    """A new paragraph starts at sentence ``before``."""

    fix: Literal["split"]
    paragraph: NonEmptyStr
    before: Annotated[int, Field(ge=2)]


class Join(Frozen):
    """The paragraph goes on in the next one."""

    fix: Literal["join"]
    paragraph: NonEmptyStr


class ToLegend(Frozen):
    """These sentences (the whole paragraph if none) belong to a legend."""

    fix: Literal["legend"]
    paragraph: NonEmptyStr
    sentences: Sentences | None = None
    of: NonEmptyStr
    """The figure or table: ``"Figure 3"``, ``"Table 1"``."""


class Heading(Frozen):
    """The paragraph is a heading: of a main section (1) or a subsection (2)."""

    fix: Literal["heading"]
    paragraph: NonEmptyStr
    level: Literal[1, 2]


class NotHeading(Frozen):
    """A section's heading is the start of its first paragraph."""

    fix: Literal["not_heading"]
    section: NonEmptyStr
    """The section's ID in the task, ``S4``."""


class ToSection(Frozen):
    """The paragraph belongs at the start or end of another section."""

    fix: Literal["section"]
    paragraph: NonEmptyStr
    to: NonEmptyStr
    """The section's ID in the task."""
    where: Literal["start", "end"] = "end"


class Clutter(Frozen):
    """These sentences (the whole paragraph if none) are page clutter."""

    fix: Literal["clutter"]
    paragraph: NonEmptyStr
    sentences: Sentences | None = None


class Missing(Frozen):
    """Text seems to be missing here."""

    fix: Literal["missing"]
    paragraph: NonEmptyStr
    note: Annotated[str, Field(pattern=r"\S", max_length=300)]


Fix = Annotated[
    Split | Join | ToLegend | Heading | NotHeading | ToSection | Clutter | Missing,
    Field(discriminator="fix"),
]


class LayoutAnswer(Frozen):
    instructions: NonEmptyStr
    """The instructions the answer followed, e.g. ``"layout v3"``."""
    decisions: tuple[Decision, ...] = ()
    fixes: tuple[Fix, ...] = ()


class Accepted(Frozen):
    handoff: NonEmptyStr
    drafted_by: NonEmptyStr
    imported: NonEmptyStr
    """Date the answer was accepted, ``YYYY-MM-DD``."""
    changes: tuple[str, ...]
    """What the tool changed, one line for each kind of change."""
    for_you: tuple[str, ...]
    """What it left for the user, with what to do."""
    answer: LayoutAnswer


def parse_answer(text: str) -> LayoutAnswer:
    """Read an answer: bare JSON, or the first fenced block in a reply."""
    return handoffs.parse_reply(text, LayoutAnswer, NOUNS)


def _references(section: str) -> bool:
    """Whether a section is the reference list (or a part of it the tool
    took for a section): no claim comes from it, so the task leaves it out."""
    return compact(section.split(SEPARATOR)[0]) in LEFT_OUT


def _place(entry: dict) -> str:
    return f"{entry['section']} ¶{entry['paragraph']}"


def find_spots(entries: list[dict]) -> list[Spot]:
    """The places in the paragraphs file where a break is in doubt."""
    spots: list[Spot] = []

    def add(index: int, offset: int, before: str, after: str) -> None:
        spots.append(
            Spot(
                id=f"B{len(spots) + 1}",
                index=index,
                offset=offset,
                place=_place(entries[index]),
                before=before[-CONTEXT:],
                after=after[:CONTEXT],
            )
        )

    for i, entry in enumerate(entries):
        if (
            not entry.get("approximate")
            or entry["section"] == FRONT
            or _references(entry["section"])
        ):
            continue
        before = entries[i - 1] if i else None
        title = entry["section"].endswith(LEGENDS) and entry["paragraph"] == 2
        if (
            before is not None
            and not title
            and before.get("approximate")
            and before["section"] == entry["section"]
            and not (
                ENDS_SENTENCE.search(before["text"].rstrip())
                and STARTS_SENTENCE.match(entry["text"])
            )
        ):
            add(i, 0, before["text"], entry["text"])
        text = entry["text"]
        for offset in entry.get("doubts", []):
            add(i, offset, text[:offset].rstrip(), text[offset:])
    return spots


def rough_note(workspace: Path) -> str:
    """A warning if the paragraphs have many spots in doubt, else ``""``."""
    entries = json.loads((workspace / PARAGRAPHS).read_text(encoding="utf-8"))
    n = sum(
        bool(e.get("approximate"))
        and e["section"] != FRONT
        and not _references(e["section"])
        for e in entries
    )
    spots = len(find_spots(entries))
    if not n or spots <= ROUGH * n:
        return ""
    return (
        f"This PDF did not come out cleanly: the tool is unsure about "
        f"{plural(spots, 'paragraph break')} in {n} paragraphs, more than "
        "usual, and in papers like this some text can also come out of order. "
        "Finding the article's XML file is worth the effort here."
    )


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_accepted(workspace: Path) -> list[Accepted]:
    return handoffs.read_answers(workspace, STEP, Accepted)


def plan_handoffs(workspace: Path) -> list[Handoff]:
    """The handoff still needed: none once answered, once segment has begun,
    or when no paragraph was read from the PDF."""
    path = workspace / PARAGRAPHS
    if read_accepted(workspace) or segment.read_accepted(workspace):
        return []
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not any(e.get("approximate") for e in entries):
        return []
    return [
        Handoff(
            name=NAME,
            instructions=instructions.load(STEP).label,
            paragraphs=_digest(path),
            spots=tuple(find_spots(entries)),
        )
    ]


def _sections(entries: list[dict]) -> dict[str, str]:
    """Each section's ID in the task (``S1``, ...), in reading order."""
    order = list(dict.fromkeys(e["section"] for e in entries))
    return {f"S{n}": s for n, s in enumerate(order, 1)}


def _legend_of(section: str) -> Figure | None:
    if m := LEGEND.match(section):
        kind, number, supplement = m.groups()
        return (
            "table" if kind.lower() == "table" else "figure",
            int(number),
            int(supplement) if supplement else None,
        )
    return None


def _name(figure: Figure) -> str:
    kind, number, supplement = figure
    if kind == "table":
        return f"Table {number}"
    return f"Figure {number}" + (
        f"—figure supplement {supplement}" if supplement else ""
    )


def _no_legend(entries: list[dict]) -> list[str]:
    """The figures and tables the text cites whose legend was not found."""
    have = {f for e in entries if (f := _legend_of(e["section"]))}
    cited: set[Figure] = set()
    for e in entries:
        if not _legend_of(e["section"]):
            cited |= figures_named(e["text"])
    return [_name(f) for f in sorted(cited - have)]


def render_handoff(handoff: Handoff, entries: list[dict], labels: list[str]) -> str:
    """The text to paste: the instructions, the places in doubt, the
    sections, the legends not found, and every paragraph by sentence."""
    body: list[str] = []
    if handoff.spots:
        body += ["", "## Places"]
        for s in handoff.spots:
            body += ["", f"### {s.id} ({s.place})", "", f"> …{s.before} ‖ {s.after}…"]
    body += ["", "## Sections", ""]
    first = {}
    for e, label in zip(entries, labels, strict=True):
        first.setdefault(e["section"], label)
    body += [
        f"- {sid}: {s} (from {first[s]})"
        for sid, s in _sections(entries).items()
        if not _references(s)
    ]
    if missing := _no_legend(entries):
        body += ["", "## Cited, but no legend found", "", ", ".join(missing)]
    body += ["", "## Paragraphs"]
    if left := sum(_references(e["section"]) for e in entries):
        body += ["", f"(The reference list, {plural(left, 'paragraph')}, is left out.)"]
    for e, label in zip(entries, labels, strict=True):
        if _references(e["section"]):
            continue
        pages = sorted(e.get("pages") or ([e["page"]] if e.get("page") else []))
        where = ""
        if pages:
            where = f", p. {pages[0]}" + (
                f"–{pages[-1]}" if pages[-1] != pages[0] else ""
            )
        body += ["", f"### {label} ({e['section']}{where})", ""]
        body += [
            f"[{n}] {e['text'][a:b].strip()}"
            for n, (a, b) in enumerate(sentences(e["text"]), 1)
        ]
    what = "the paragraphs below"
    return handoffs.render(STEP, handoff.name, handoff.instructions, what, body)


def write_handoffs(workspace: Path) -> list[Path]:
    """Write the handoff if one is needed; return the file to paste."""
    planned = plan_handoffs(workspace)
    path = workspace / PARAGRAPHS
    entries = json.loads(path.read_text(encoding="utf-8")) if planned else []
    labels = [p.label for p in read_paragraphs(path)] if planned else []
    return handoffs.write_handoffs(
        workspace,
        STEP,
        ((h.name, h, render_handoff(h, entries, labels)) for h in planned),
        answered={a.handoff for a in read_accepted(workspace)},
    )


def pending_handoffs(workspace: Path) -> list[Handoff]:
    answered = {a.handoff for a in read_accepted(workspace)}
    return handoffs.read_pending(workspace, STEP, Handoff, answered)


@dataclass
class _Unit:
    """A piece of a paragraph: a sentence, or the part of one on either side
    of a spot. Fixes act on units; the paragraphs are made from them again."""

    entry: int
    start: int
    text: str
    page: int | None
    section: str
    new: bool
    """A paragraph starts here."""
    gone: bool = False
    para: int = 0


class _Paper:
    """The paragraphs file as units, with what the task numbered in it."""

    def __init__(self, entries: list[dict], labels: list[str]):
        self.entries = entries
        self.labels = {label: i for i, label in enumerate(labels)}
        self.label_of = labels
        self.sections = _sections(entries)
        self.units: list[_Unit] = []
        self.first: list[int] = []
        """Each paragraph's first unit."""
        self.sentence: dict[tuple[int, int], list[int]] = {}
        """``(paragraph, sentence)``: its units."""
        for i, e in enumerate(entries):
            text = e["text"]
            spans = sentences(text)
            cuts = (
                sorted(
                    {
                        c + len(text[c:]) - len(text[c:].lstrip())  # at its first word
                        for c in (0, *(a for a, _ in spans), *e.get("doubts", []))
                        if text[c:].strip()
                    }
                )
                or [0]
            )
            self.first.append(len(self.units))
            for j, start in enumerate(cuts):
                end = cuts[j + 1] if j + 1 < len(cuts) else len(text)
                n = 1 + sum(a <= start for a, _ in spans[1:])
                self.sentence.setdefault((i, n), []).append(len(self.units))
                self.units.append(
                    _Unit(
                        i,
                        start,
                        text[start:end].strip(),
                        _page_at(e, start),
                        e["section"],
                        new=j == 0,
                    )
                )
        self.counts = [
            max([n for (i2, n) in self.sentence if i2 == i], default=1)
            for i in range(len(entries))
        ]

    def of(self, i: int, span: Sentences | None) -> list[int]:
        """The units of these sentences of paragraph ``i`` (all if none)."""
        a, b = span or (1, self.counts[i])
        return [u for n in range(a, b + 1) for u in self.sentence[(i, n)]]


def _page_at(entry: dict, offset: int) -> int | None:
    pages = entry.get("pages") or ([entry["page"]] if entry.get("page") else [None])
    page = pages[0]
    for start, p in entry.get("page_starts", []):
        if start > offset:
            break
        page = p
    return page


def _figure(of: str) -> Figure | None:
    """The figure or table an answer names (``"Figure 3"``)."""
    m = FIGURE_REF.fullmatch(of.strip())
    if not m:
        return None
    kind, number, supplement = m.groups()
    return (
        "table" if kind.lower().startswith("tab") else "figure",
        int(number),
        int(supplement) if supplement else None,
    )


def _span_problem(paper: _Paper, label: str, span: Sentences | None) -> str:
    if span is None:
        return ""
    n = paper.counts[paper.labels[label]]
    a, b = span
    if a > b or b > n:
        return f"{label} has sentences 1 to {n}; {a} to {b} is not among them."
    return ""


def check_answer(answer: LayoutAnswer, handoff: Handoff, paper: _Paper) -> Problems:
    """Everything wrong with an answer: every place decided exactly once,
    every fix naming paragraphs, sentences, and sections the task has, and
    no two fixes disagreeing about the same text."""
    problems = handoffs.version_problem(STEP, answer.instructions)
    given = Counter(d.spot for d in answer.decisions)
    ids = [s.id for s in handoff.spots]
    for spot in sorted(set(given) - set(ids)):
        problems.add("unknown-spot", f"There is no place {spot} in this task.")
    for spot in ids:
        if not given[spot]:
            problems.add("missing-spot", f"Place {spot} has no decision.")
        elif given[spot] > 1:
            problems.add("repeated-spot", f"Place {spot} has more than one decision.")
    undone = {f.section for f in answer.fixes if isinstance(f, NotHeading)}
    claimed: dict[int, str] = {}
    """Unit: the fix that removes or moves it."""
    whole: dict[str, str] = {}
    """Paragraph: the fix that takes it whole (heading, section)."""
    edges: dict[str, str] = {}
    """Paragraph: a split or join on it."""
    for k, fix in enumerate(answer.fixes, 1):
        name = f"Fix {k} ({fix.fix})"
        if isinstance(fix, NotHeading):
            section = paper.sections.get(fix.section)
            if section is None:
                problems.add(
                    "unknown-section", f"{name}: there is no section {fix.section}."
                )
            elif (
                section == FRONT
                or _legend_of(section)
                or section == next(iter(paper.sections.values()))
            ):
                problems.add(
                    "fixed-section",
                    f"{name}: {fix.section} ({section}) has no section before it "
                    "to join, or is not a heading of the paper's text.",
                )
            continue
        if fix.paragraph not in paper.labels:
            problems.add(
                "unknown-paragraph", f"{name}: there is no paragraph {fix.paragraph}."
            )
            continue
        i = paper.labels[fix.paragraph]
        if isinstance(fix, Split):
            if fix.before > paper.counts[i]:
                problems.add(
                    "unknown-sentence",
                    f"{name}: {fix.paragraph} has {plural(paper.counts[i], 'sentence')}.",
                )
            edges[fix.paragraph] = name
        elif isinstance(fix, Join):
            nxt = paper.entries[i + 1] if i + 1 < len(paper.entries) else None
            put_back = (
                nxt is not None
                and nxt["paragraph"] == 1
                and any(paper.sections.get(sid) == nxt["section"] for sid in undone)
            )
            if nxt is None or (
                nxt["section"] != paper.entries[i]["section"] and not put_back
            ):
                problems.add(
                    "join-across",
                    f"{name}: {fix.paragraph} is the last paragraph of its section; "
                    "to join paragraphs across a heading, use not_heading, or move "
                    "one with a section fix.",
                )
            edges[fix.paragraph] = name
        elif isinstance(fix, ToSection):
            if fix.to not in paper.sections:
                problems.add(
                    "unknown-section", f"{name}: there is no section {fix.to}."
                )
            elif fix.to in undone:
                problems.add(
                    "fixes-disagree",
                    f"{name} moves {fix.paragraph} into {fix.to}, which another fix "
                    "says is not a heading.",
                )
            whole[fix.paragraph] = name
        elif isinstance(fix, Heading):
            words = len(paper.entries[i]["text"].split())
            if words > HEADING_WORDS:
                problems.add(
                    "long-heading",
                    f"{name}: {fix.paragraph} has {words} words, too many for a "
                    "heading. Leave it out if you are unsure.",
                )
            whole[fix.paragraph] = name
        elif isinstance(fix, ToLegend) and _figure(fix.of) is None:
            problems.add(
                "unknown-figure",
                f'{name}: name the figure or table as "Figure 3" or "Table 1", '
                f"not {fix.of!r}.",
            )
        if isinstance(fix, ToLegend | Clutter):
            if problem := _span_problem(paper, fix.paragraph, fix.sentences):
                problems.add("unknown-sentence", f"{name}: {problem}")
                continue
            for u in paper.of(i, fix.sentences):
                if u in claimed:
                    problems.add(
                        "fixes-disagree",
                        f"{name} and {claimed[u]} both take text of {fix.paragraph}.",
                    )
                    break
                claimed[u] = name
    for label, name in whole.items():
        i = paper.labels[label]
        clash = edges.get(label) or next(
            (claimed[u] for u in paper.of(i, None) if u in claimed), None
        )
        if clash:
            problems.add(
                "fixes-disagree", f"{name} and {clash} both change {label}; keep one."
            )
    named = Counter(
        f.paragraph for f in answer.fixes if isinstance(f, Heading | ToSection)
    )
    for label, n in named.items():
        if n > 1:
            problems.add("fixes-disagree", f"More than one fix takes {label} whole.")
    return problems


def _clutter_ok(text: str, pages: list[str]) -> bool:
    """Whether the tool may remove this as clutter: a bare page or line
    number, or short text printed on more than one page."""
    if PAGE_NUMBER.fullmatch(text):
        return True
    if len(text.split()) > CLUTTER_WORDS:
        return False
    norm = " ".join(text.lower().split())
    return sum(norm in " ".join(p.lower().split()) for p in pages) > 1


def apply(
    entries: list[dict],
    labels: list[str],
    answer: LayoutAnswer,
    spots: tuple[Spot, ...],
    pages: list[str],
) -> tuple[list[dict], tuple[str, ...], tuple[str, ...]]:
    """The paragraphs with the answer's decisions and fixes made; also what
    changed, and what is left for the user. Paragraphs are numbered again
    within each section, and the doubts, now decided, are dropped."""
    paper = _Paper(entries, labels)
    units = paper.units
    done: Counter[str] = Counter()
    for_you: list[str] = []
    new = {d.spot: d.new_paragraph for d in answer.decisions}
    for s in spots:
        if s.broken and not new[s.id]:
            units[paper.first[s.index]].new = False
            done["joined"] += 1
        elif not s.broken and new[s.id]:
            text = entries[s.index]["text"]
            offset = s.offset + len(text[s.offset :]) - len(text[s.offset :].lstrip())
            for u in units[paper.first[s.index] :]:
                if u.entry == s.index and u.start == offset:
                    u.new = True
                    done["split"] += 1
                    break

    def at(label: str) -> int:
        return paper.labels[label]

    moves: list[ToLegend | ToSection] = []
    for fix in answer.fixes:
        if isinstance(fix, Split):
            units[paper.sentence[(at(fix.paragraph), fix.before)][0]].new = True
            done["split"] += 1
        elif isinstance(fix, Join):
            units[paper.first[at(fix.paragraph) + 1]].new = False
            done["joined"] += 1
        elif isinstance(fix, Clutter):
            these = paper.of(at(fix.paragraph), fix.sentences)
            text = " ".join(units[u].text for u in these)
            if _clutter_ok(text, pages):
                for u in these:
                    units[u].gone = True
                done["clutter"] += 1
            else:
                for_you.append(
                    f"{fix.paragraph}{_which(fix.sentences)}: the assistant took "
                    "this for page clutter (a running header, a page number), but "
                    "the tool removes only short text printed on other pages too. "
                    f"If it is clutter, delete it from {PARAGRAPHS}."
                )
        elif isinstance(fix, Missing):
            for_you.append(
                f"{fix.paragraph}: {fix.note.strip()} Check the PDF and, if text is "
                f'missing, add it to {PARAGRAPHS} (text typed in from a figure gets "transcribed": true).'
            )
        elif isinstance(fix, Heading):
            i = at(fix.paragraph)
            old = entries[i]["section"]
            title = entries[i]["text"].strip().rstrip(".:")
            parts = old.split(SEPARATOR)
            section = (
                title
                if fix.level == 1 or parts[0] == FRONT
                else (f"{parts[0]}{SEPARATOR}{title}")
            )
            for u in paper.of(i, None):
                units[u].gone = True
            k = paper.of(i, None)[-1] + 1
            if k < len(units):
                units[k].new = True
            while k < len(units) and units[k].section == old:
                units[k].section = section
                k += 1
            done["heading"] += 1
        elif isinstance(fix, NotHeading):
            section = paper.sections[fix.section]
            these = [k for k, u in enumerate(units) if u.section == section]
            before = next(
                (u.section for u in reversed(units[: these[0]]) if not u.gone), None
            )
            if before is None:
                continue
            title = section.split(SEPARATOR)[-1]
            units[these[0]].text = f"{title} {units[these[0]].text}"
            for k in these:
                units[k].section = before
            done["not_heading"] += 1
        else:
            moves.append(fix)
    # paragraphs, before anything moves
    para = 0
    for k, u in enumerate(units):
        if k and (u.new or u.section != units[k - 1].section):
            para += 1
        u.para = para
    order = list(range(len(units)))
    fresh = itertools.count(para + 1)
    for fix in moves:
        i = at(fix.paragraph)
        para = next(fresh)
        if isinstance(fix, ToSection):
            target = paper.sections[fix.to]
            these = [u for u in paper.of(i, None) if not units[u].gone]
            order = [k for k in order if k not in these]
            inside = [n for n, k in enumerate(order) if units[k].section == target]
            where = (
                (inside[0] if fix.where == "start" else inside[-1] + 1)
                if inside
                else len(order)
            )
            done["moved"] += 1
        else:
            figure = _figure(fix.of)
            these = [u for u in paper.of(i, fix.sentences) if not units[u].gone]
            order = [k for k in order if k not in these]
            inside = [
                n for n, k in enumerate(order) if _legend_of(units[k].section) == figure
            ]
            if inside:
                target = units[order[inside[-1]]].section
                para = units[order[inside[-1]]].para
                where = inside[-1] + 1
            else:
                target = (
                    f"{_name(figure)} {'caption' if figure[0] == 'table' else 'legend'}"
                )
                legends = [
                    n for n, k in enumerate(order) if _legend_of(units[k].section)
                ]
                where = legends[-1] + 1 if legends else len(order)
            done["legend"] += 1
        for u in these:
            units[u].section, units[u].para = target, para
        order[where:where] = these
    out = _rebuild(entries, [units[k] for k in order if not units[k].gone])
    return out, _describe(done), tuple(for_you)


def _which(span: Sentences | None) -> str:
    if span is None:
        return ""
    a, b = span
    return f", sentence {a}" if a == b else f", sentences {a}–{b}"


def _rebuild(entries: list[dict], units: list[_Unit]) -> list[dict]:
    """The paragraphs made from units in order: one for each run of units of
    the same paragraph, numbered within its section."""
    out: list[dict] = []
    runs: list[list[_Unit]] = []
    for u in units:
        if runs and runs[-1][-1].para == u.para and runs[-1][-1].section == u.section:
            runs[-1].append(u)
        else:
            runs.append([u])
    count: Counter[str] = Counter()
    for run in runs:
        base = {
            k: v
            for k, v in entries[run[0].entry].items()
            if k not in ("text", "paragraph", "page", "pages", "page_starts", "doubts")
        }
        text, starts = "", []
        for u in run:
            if text:
                text += " "
            if u.page is not None and (not starts or starts[-1][1] != u.page):
                starts.append([len(text), u.page])
            text += u.text
        section = run[0].section
        count[section] += 1
        entry = {**base, "section": section, "paragraph": count[section], "text": text}
        if starts:
            entry["pages"] = sorted({p for _, p in starts})
        if len(starts) > 1:
            entry["page_starts"] = starts
        out.append(entry)
    return out


_SAID = {
    "split": "paragraph split in two",
    "joined": "pair of paragraphs joined",
    "legend": "passage moved to a legend",
    "heading": "paragraph made a heading",
    "not_heading": "heading put back into the text",
    "moved": "paragraph moved to another section",
    "clutter": "piece of page clutter removed",
}


def _describe(done: Counter[str]) -> tuple[str, ...]:
    return tuple(
        f"{plural(done[key], said.split()[0])} {said.split(' ', 1)[1]}"
        for key, said in _SAID.items()
        if done[key]
    )


def import_answer(
    workspace: Path,
    reply: str,
    drafted_by: str,
    handoff: str | None = None,
    today: datetime.date | None = None,
) -> tuple[Path | None, list[Problem]]:
    """Check a reply and, if it has no problems, apply it and save it.

    Returns the saved answer, or ``None`` and the problems to give back to the
    assistant.
    """
    try:
        answer = parse_answer(reply)
    except AnswerError as e:
        return None, e.problems
    pending = [h for h in pending_handoffs(workspace) if handoff in (None, h.name)]
    if not pending:
        return None, [
            Problem(
                "no-handoff-waiting",
                "No handoff is waiting for an answer; run miragold handoff layout.",
            )
        ]
    chosen = pending[0]
    path = workspace / PARAGRAPHS
    if segment.read_accepted(workspace):
        return None, [
            Problem(
                "segment-begun",
                "Segment already has accepted answers, whose claim IDs follow the "
                "paragraph numbers, so the paragraphs can no longer change here.",
            )
        ]
    if _digest(path) != chosen.paragraphs:
        return None, [
            Problem(
                "paragraphs-changed",
                f"{PARAGRAPHS} has changed since the handoff was written; run "
                "miragold handoff layout again and give the assistant the new file.",
            )
        ]
    entries = json.loads(path.read_text(encoding="utf-8"))
    labels = [p.label for p in read_paragraphs(path)]
    problems = check_answer(answer, chosen, _Paper(entries, labels))
    if problems:
        return None, problems
    text = workspace / TEXT
    pages = read_pages(text) if text.is_file() else []
    new, changes, for_you = apply(entries, labels, answer, chosen.spots, pages)
    before = workspace / BEFORE
    before.parent.mkdir(parents=True, exist_ok=True)
    before.write_bytes(path.read_bytes())
    path.write_text(
        json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    graph.write_text(workspace)
    record = Accepted(
        handoff=chosen.name,
        drafted_by=drafted_by,
        imported=(today or datetime.date.today()).isoformat(),
        changes=changes,
        for_you=for_you,
        answer=answer,
    )
    return handoffs.save_answer(workspace, STEP, chosen.name, record), []
