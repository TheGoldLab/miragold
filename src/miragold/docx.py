# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""The manuscript's paragraphs, from the authors' Word file (``.docx``).

A Word file marks every paragraph, so its breaks are exact, and its text has
none of the spaces a PDF made from it can put inside words and numbers
("collap sed", "3 7"). It is read much as the publisher's XML is
(:func:`miragold.extract.jats_paragraphs`):

- **Headings.** A paragraph in a heading style, or all in bold, short, and
  not ending a sentence, is a heading. One that names a standard section
  (:func:`miragold.sections.standard_kind`: "Results", "Methods",
  "Supplemental Figures") starts a major section; any other, a subsection
  of the current one. A paragraph that starts with a few words in bold or
  italic ending in a full stop ("Fitting. Block-specific ...") has
  a run-in heading: those words name a subsection, and the rest is its
  first paragraph. Text before the first major heading is in
  ``"Front matter"``.
- **Legends.** A paragraph starting ``"Figure 3:"``, ``"Figure 3."``, or
  ``"Figure 3–figure supplement 1:"`` is a legend (``"Figure 3 legend"``,
  ``"Figure 3—figure supplement 1 legend"``), wherever it is, including in
  a text box anchored to another paragraph; its first sentence, the title,
  is its first paragraph. ``"Table 1:"`` starts a table's caption, and a
  table's rows follow as ``"Table 1 rows"``, each row's cells joined.
- **Symbols.** A symbol inserted in the Symbol font is stored as the
  font's code ("t" for τ); it is read as the letter it shows.
- **Left out:** the reference list, deleted text (tracked changes),
  comments, field codes, and the fallback copy Word keeps of each text box.
- **Display equations.** A paragraph holding only an equation is not a
  paragraph: a mark stands for it at the end of the one before
  (``"[Equation 2]"``, numbered if a number such as ``"(2)"`` is printed
  beside it), and a paragraph after it that starts in lower case or with
  punctuation goes on with the one before.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

from miragold.paragraphs import equation_mark
from miragold.sections import SEPARATOR, compact, standard_kind

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
REFERENCES = {"references", "bibliography", "literaturecited"}
LEGEND = re.compile(
    r"^(Figure|Fig\.|Table)\s+(\d+)"
    r"(?:\s*[–—-]\s*figure\s+supplement\s+(\d+))?\s*[.:|](?!\s*[a-z]{3,}\b)\s*"
)
"""A legend's label: ``"Figure 3:"``, ``"Table 1."``, or a figure
supplement's own, ``"Figure 3–figure supplement 1:"``; not if a sentence
goes on after it (``"Figure 2. shows"``)."""
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(Α-Ωα-ω])")
ENDS_SENTENCE = re.compile(r"[.!?][\"'”’)\]]*$")
EQUATION_NUMBER = re.compile(r"^\(?(\d+[a-z]?)\)?$")
HEADING_STYLE = re.compile(r"^(?:heading|title)", re.IGNORECASE)
LONGEST_HEADING = 200
"""Characters in the longest paragraph taken for a heading."""
RUN_IN_WORDS = 12
"""Words in the longest run-in heading."""
SKIPPED = {"delText", "instrText", "delInstrText", "commentReference",
           "footnoteReference", "endnoteReference", "annotationRef"}  # fmt: skip
SYMBOL_FONT = dict(
    zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
        "ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖαβχδεφγηιϕκλμνοπθρστυϖωξψζ",
        strict=True,
    )
) | {
    "\x22": "∀", "\x24": "∃", "\x27": "∋", "\x2a": "∗", "\x2d": "−", "\x40": "≅",
    "\x5c": "∴", "\x5e": "⊥", "\x7e": "∼", "\xa2": "′", "\xa3": "≤", "\xa5": "∞",
    "\xab": "↔", "\xac": "←", "\xad": "↑", "\xae": "→", "\xaf": "↓", "\xb0": "°",
    "\xb1": "±", "\xb2": "″", "\xb3": "≥", "\xb4": "×", "\xb5": "∝", "\xb6": "∂",
    "\xb7": "•", "\xb8": "÷", "\xb9": "≠", "\xba": "≡", "\xbb": "≈", "\xbc": "…",
    "\xc5": "⊕", "\xc6": "∅", "\xc7": "∩", "\xc8": "∪", "\xce": "∈", "\xcf": "∉",
    "\xd5": "∏", "\xd6": "√", "\xd7": "⋅", "\xd8": "¬", "\xd9": "∧", "\xda": "∨",
    "\xe5": "∑", "\xf2": "∫",
}  # fmt: skip
"""The Symbol font's characters that differ from their codes: a symbol Word
inserts in that font (``<w:sym w:font="Symbol" w:char="F074"/>``) is stored
as the font's code, here ``t``, not as the letter it shows, τ."""


def _symbol(e: ET.Element) -> str:
    """The character a ``<w:sym>`` shows: in the Symbol font, the letter its
    code stands for; in any other font, the code itself (Word adds F000 to
    a symbol font's codes)."""
    try:
        code = int(e.get(W + "char", ""), 16)
    except ValueError:
        return ""
    char = chr(code - 0xF000 if code >= 0xF000 else code)
    if e.get(W + "font", "").lower() == "symbol":
        return SYMBOL_FONT.get(char, char if " " <= char <= "~" else "")
    return char


class _Run:
    """A piece of a paragraph's text and whether it is bold and italic."""

    def __init__(self, text: str, bold: bool, italic: bool, math: bool) -> None:
        self.text, self.bold, self.italic, self.math = text, bold, italic, math


def _on(props: ET.Element | None, name: str) -> bool:
    e = props.find(W + name) if props is not None else None
    return e is not None and e.get(W + "val", "true").lower() not in ("0", "false")


def _walk(e: ET.Element, runs: list[_Run], boxes: list[ET.Element]) -> None:
    """The text of ``e`` into ``runs``, in order; text boxes into ``boxes``."""
    tag = e.tag.rsplit("}", 1)[-1]
    if tag in SKIPPED or tag == "Fallback" or e.tag == W + "del":
        return
    if tag == "AlternateContent":  # Word keeps a fallback copy; read one
        choice = e.find(MC + "Choice")
        if choice is not None:
            _walk(choice, runs, boxes)
        return
    if tag == "txbxContent":
        boxes.extend(c for c in e if c.tag in (W + "p", W + "tbl"))
        return
    if e.tag == W + "r":
        props = e.find(W + "rPr")
        bold, italic = _on(props, "b"), _on(props, "i")
        for c in e:
            ctag = c.tag.rsplit("}", 1)[-1]
            if c.tag == W + "t":
                runs.append(_Run(c.text or "", bold, italic, False))
            elif ctag in ("tab", "br", "cr"):
                runs.append(_Run(" ", bold, italic, False))
            elif ctag == "noBreakHyphen":
                runs.append(_Run("-", bold, italic, False))
            elif ctag == "sym":
                runs.append(_Run(_symbol(c), bold, italic, False))
            elif ctag in ("drawing", "pict", "AlternateContent"):
                _walk(c, runs, boxes)
        return
    if e.tag == M + "t":
        runs.append(_Run(e.text or "", False, False, True))
        return
    for c in e:
        _walk(c, runs, boxes)


def _style(p: ET.Element) -> str:
    s = p.find(f"{W}pPr/{W}pStyle")
    return s.get(W + "val", "") if s is not None else ""


class _Reader:
    """Paragraphs in reading order, numbered within each section, and the
    display equations."""

    def __init__(self) -> None:
        self.out: list[dict] = []
        self.equations: list[dict] = []
        self.count: Counter[str] = Counter()
        self.major = ""
        self.minor = ""
        self.skipping = False  # in the reference list
        self.after_equation = False
        self.table = ""

    def where(self) -> str:
        if not self.major:
            return "Front matter"
        return self.major + (SEPARATOR + self.minor if self.minor else "")

    def add(self, section: str, text: str) -> None:
        text = " ".join(text.split())
        if text:
            self.count[section] += 1
            self.out.append(
                {"section": section, "paragraph": self.count[section], "text": text}
            )

    def legend(self, text: str) -> bool:
        m = LEGEND.match(text)
        if not m:
            return False
        kind, number, supplement = m.groups()
        if kind == "Table":
            self.table = f"Table {number}"
            section = f"{self.table} caption"
        elif supplement:
            section = f"Figure {number}—figure supplement {supplement} legend"
        else:
            section = f"Figure {number} legend"
        title, *rest = SENTENCE.split(text[m.end() :].strip(), maxsplit=1)
        self.add(section, title)
        if rest:
            self.add(section, rest[0])
        return True

    def heading(self, text: str) -> None:
        kind = standard_kind(text)
        if kind is not None:
            self.major, self.minor = text, ""
            self.skipping = kind == "Other" and compact(text) in REFERENCES
        elif self.major:
            self.minor = text
        else:  # a title or an author line in bold
            self.add(self.where(), text)
        self.after_equation = False

    def paragraph(self, p: ET.Element) -> None:
        runs: list[_Run] = []
        boxes: list[ET.Element] = []
        _walk(p, runs, boxes)
        text = "".join(r.text for r in runs)
        words = [r for r in runs if r.text.strip() and not r.math]
        plain = " ".join("".join(r.text for r in runs if not r.math).split())
        style = _style(p)
        if plain and (
            HEADING_STYLE.match(style)
            or (
                all(r.bold for r in words)
                and len(plain) <= LONGEST_HEADING
                and not ENDS_SENTENCE.search(plain)
                and not LEGEND.match(plain)
            )
        ):
            self.heading(plain)
        elif self.skipping:
            pass
        elif any(r.math for r in runs) and not re.sub(r"[\s.,;:()\d]", "", plain):
            self.equation(runs, plain)
        elif plain and not self.legend(plain):
            self.body(runs, text)
        for box in boxes:  # legends in text boxes, after their anchor
            if box.tag == W + "tbl":
                self.rows(box)
            else:
                self.paragraph(box)

    def body(self, runs: list[_Run], text: str) -> None:
        text = text.strip()
        if self.after_equation and self.out and re.match(r"[a-z,.;:)]", text):
            last = self.out[-1]
            last["text"] = " ".join(f"{last['text']} {text}".split())
            self.after_equation = False
            return
        self.after_equation = False
        if self.major:
            lead = ""
            for r in runs:
                if not r.text.strip() and not lead:
                    continue
                if r.math or not (r.bold or r.italic):
                    break
                lead += r.text
            lead = lead.strip()
            stop = (
                re.match(r"\s*\.", text[len(lead) :]) if text.startswith(lead) else None
            )
            if stop and lead[-1:] != ".":
                lead += stop.group().strip()
            rest = text[len(lead) :].strip() if text.startswith(lead) else ""
            if (
                lead[-1:] == "."
                and len(lead.split()) <= RUN_IN_WORDS
                and rest
                and not LEGEND.match(lead)
            ):
                self.minor = lead[:-1].strip()
                text = rest
        self.add(self.where(), text)

    def equation(self, runs: list[_Run], plain: str) -> None:
        number = EQUATION_NUMBER.match(re.sub(r"[\s.,;:]", "", plain))
        number = number.group(1) if number else None
        last = self.out[-1] if self.out else None
        if last is not None:
            mark = equation_mark(number)
            at = len(last["text"]) + 1
            last["text"] += " " + mark
            self.equations.append(
                {
                    "number": number,
                    "section": last["section"],
                    "paragraph": last["paragraph"],
                    "at": at,
                    "text": " ".join("".join(r.text for r in runs if r.math).split()),
                }
            )
        self.after_equation = True

    def rows(self, table: ET.Element) -> None:
        section = f"{self.table or 'Table'} rows"
        for tr in table.iter(W + "tr"):
            cells = []
            for tc in tr.findall(W + "tc"):
                runs: list[_Run] = []
                _walk(tc, runs, [])
                cells.append(" ".join("".join(r.text for r in runs).split()))
            self.add(section, " ".join(c for c in cells if c))


def read(path: Path) -> tuple[list[dict], list[dict]]:
    """The Word file's paragraphs and display equations.

    Paragraphs are in the form :mod:`miragold.paragraphs` reads, without
    pages (:func:`miragold.extract.locate` adds them from the PDF);
    equations in the form of :func:`miragold.extract.jats_equations`.
    Raises ``ValueError`` if the file is not a Word document.
    """
    try:
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        raise ValueError(f"{path.name} is not a Word document ({e})") from e
    reader = _Reader()
    body = root.find(W + "body")
    for e in body if body is not None else ():
        if e.tag == W + "p":
            reader.paragraph(e)
        elif e.tag == W + "tbl" and not reader.skipping:
            reader.rows(e)
    return reader.out, reader.equations
