# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Paragraphs and display equations from the publisher's XML (JATS).

Journals that publish an article as XML mark every section, paragraph,
figure legend, and table. :func:`jats_paragraphs` reads the paragraphs,
with a mark (``"[Equation 3]"``) where each display equation is set, and
:func:`jats_equations` the equations. Peer reviews and replies published
with the article, and the reference list, are left out.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections import Counter

from miragold.numbering import NUMBER
from miragold.paragraphs import (
    EQUATION_MARK,
    equation_mark,
)
from miragold.sections import (
    SEPARATOR,
)

# --- Route 1: publisher's XML (JATS) ----------------------------------------

MATH = "math"


INVISIBLE = dict.fromkeys(range(0x2061, 0x2065))
"""MathML's invisible operators (function application, times, separator,
plus), which print as nothing."""


OUT_OF_LINE = {
    "fig", "fig-group", "table-wrap", "table-wrap-group", "boxed-text",
    "supplementary-material", "media", "fn", "disp-formula",
}  # fmt: skip
"""Elements whose text is not printed where they sit in a paragraph; figure
and table captions get their own sections, display equations their own
list."""


REFERENCES = {"ref-list"}


ATTACHED = {"sub-article", "response"}
"""Documents published with the article, such as peer reviews and the
authors' replies; they are not part of the manuscript."""


ATTACHED_SECTIONS = {"synthesis-author-response"}
"""Section types that hold such a document inside the article (eNeuro's
reviewers' "Synthesis" and the authors' reply)."""


def _local(tag: object) -> str:
    """An element's name without its namespace ("" for comments)."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _chars(e: ET.Element) -> str:
    name = _local(e.tag)
    if name == "alternatives":
        # the same formula several ways: keep the MathML, else the first
        kids = list(e)
        chosen = next(
            (c for c in kids if _local(c.tag) == MATH), kids[0] if kids else None
        )
        return _chars(chosen) if chosen is not None else ""
    if name == "msubsup" and len(e) == 3:
        # PDFs print the superscript before the subscript
        base, sub, sup = (_chars(c) for c in e)
        return base + sup + sub
    inner = e.text or ""
    for c in e:
        if _local(c.tag) not in OUT_OF_LINE:
            inner += _chars(c)
        elif _local(c.tag) == "disp-formula":
            inner += f" {equation_mark(_number(c))} "
        inner += c.tail or ""
    if name == "inline-formula" and not inner.strip():
        return FORMULA_PICTURE
    return inner


FORMULA_PICTURE = "\ufffc"
"""Stands, while the XML is read, for a formula given only as a picture."""


def _number(formula: ET.Element) -> str | None:
    """A display formula's number, from its label, without brackets; with no
    label, from an id such as ``"eqnA1"`` (bioRxiv's XML gives numbered
    equations only that, and unnumbered ones ``"ueqn1"``)."""
    found = re.search(NUMBER, text_of(_child(formula, "label")))
    if found is None:
        found = re.fullmatch(rf"eqn({NUMBER})", formula.get("id", ""))
        return found.group(1) if found else None
    return found.group()


def text_of(e: ET.Element | None) -> str:
    """An element's printed text, with whitespace collapsed."""
    return _text_and_formulas(e)[0]


def _text_and_formulas(e: ET.Element | None) -> tuple[str, list[int]]:
    """An element's printed text, with whitespace collapsed, and the places
    in it of formulas given only as pictures (which it leaves out)."""
    if e is None:
        return "", []
    text, formulas = "", []
    for n, part in enumerate(_chars(e).translate(INVISIBLE).split(FORMULA_PICTURE)):
        part = " ".join(part.split())
        if n:
            formulas.append(len(text) + (1 if text and part else 0))
        text = " ".join(t for t in (text, part) if t)
    return text, formulas


def _article(root: ET.Element):
    """Every element of the article itself, in document order."""
    yield root
    for c in root:
        if _local(c.tag) not in ATTACHED and c.get("sec-type") not in ATTACHED_SECTIONS:
            yield from _article(c)


def _child(e: ET.Element, name: str) -> ET.Element | None:
    return next((c for c in e if _local(c.tag) == name), None)


class _Collector:
    """Paragraphs in reading order, numbered within each section, and the
    display equations set in or after them."""

    def __init__(self) -> None:
        self.out: list[dict] = []
        self.count: Counter[str] = Counter()
        self.equations: list[dict] = []

    def paragraph(self, section: str, e: ET.Element) -> None:
        """A paragraph and the equations in it, or an equation set between
        paragraphs, whose mark goes at the end of the one before."""
        last = self.out[-1] if self.out and self.count[section] else None
        if _local(e.tag) != "disp-formula":
            self.add(section, *_text_and_formulas(e))
            last = self.out[-1] if self.count[section] else None
        elif last is not None:
            last["text"] += " " + equation_mark(_number(e))
        formulas = [f for f in e.iter() if _local(f.tag) == "disp-formula"]
        # the formulas' marks are the last in the paragraph's text
        marks: list[re.Match | None] = (
            list(EQUATION_MARK.finditer(last["text"])) if last else []
        )
        marks = marks[len(marks) - len(formulas) :] if formulas else []
        marks += [None] * (len(formulas) - len(marks))
        for f, mark in zip(formulas, marks, strict=True):
            inner = (f.text or "") + "".join(
                (_chars(c) if _local(c.tag) != "label" else "") + (c.tail or "")
                for c in f
            )
            self.equations.append(
                {
                    "number": _number(f),
                    "section": section,
                    "paragraph": last["paragraph"] if last else None,
                    "at": mark.start() if mark else None,
                    "text": " ".join(inner.translate(INVISIBLE).split()),
                }
            )

    def add(self, section: str, text: str, formulas: list[int] | None = None) -> None:
        if text:
            self.count[section] += 1
            self.out.append(
                {"section": section, "paragraph": self.count[section], "text": text}
            )
            if formulas:
                self.out[-1]["formulas"] = formulas

    def section(self, e: ET.Element, path: list[str]) -> None:
        """A section and its subsections; an untitled one stays in ``path``."""
        if e.get("sec-type") in ATTACHED_SECTIONS:
            return
        title = text_of(_child(e, "title"))
        here = [*path, title] if title else path
        for c in e:
            name = _local(c.tag)
            if name in ("p", "list", "disp-quote", "def-list", "disp-formula"):
                self.paragraph(SEPARATOR.join(here) or "Main text", c)
            elif name in ("sec", "ack", "app", "app-group", "glossary"):
                self.section(c, here)

    def caption(self, e: ET.Element, label: str, kind: str) -> None:
        cap = _child(e, "caption")
        if cap is None:
            return
        self.add(f"{label} {kind}", text_of(_child(cap, "title")))
        for p in cap:
            if _local(p.tag) == "p":
                self.add(f"{label} {kind}", *_text_and_formulas(p))


def jats_paragraphs(root: ET.Element) -> list[dict]:
    """The article's paragraphs, from its JATS XML.

    Abstracts first, then the body and back matter (but not the reference
    list), then figure legends, table captions, and table rows. Sections are
    named by their titles, levels joined by ``" › "``. Peer reviews and
    replies published with the article are left out, and so are display
    equations (:func:`jats_equations`). Formulas given only as pictures are
    left out too; a paragraph with any lists their places in its text under
    ``formulas``, for :func:`fill_in`.
    """
    return _collect(root).out


def jats_equations(root: ET.Element) -> list[dict]:
    """The article's display equations, from its JATS XML: each one's
    number (without brackets), text (from its MathML, if it has any), and
    the paragraph it is set in or after."""
    return _collect(root).equations


def _collect(root: ET.Element) -> _Collector:
    elements = list(_article(root))
    c = _Collector()
    for e in elements:
        if _local(e.tag) == "abstract":
            kind = (e.get("abstract-type") or "").replace("-", " ")
            name = text_of(_child(e, "title")) or (kind.capitalize() or "Abstract")
            c.section(e, [name])
    for part in ("body", "back"):
        for e in elements:
            if _local(e.tag) == part:
                for sec in e:
                    if _local(sec.tag) in REFERENCES:
                        continue
                    if _local(sec.tag) in ("p", "list", "disp-formula"):
                        c.paragraph("Main text", sec)
                    elif _local(sec.tag) not in OUT_OF_LINE:
                        c.section(sec, [])
    for n, e in enumerate((e for e in elements if _local(e.tag) == "fig"), 1):
        c.caption(
            e, text_of(_child(e, "label")).rstrip(".:") or f"Figure ({n})", "legend"
        )
    tables = (e for e in elements if _local(e.tag) == "table-wrap")
    for n, e in enumerate(tables, 1):
        label = text_of(_child(e, "label")).rstrip(".:") or f"Table ({n})"
        c.caption(e, label, "caption")
        for tr in e.iter():
            if _local(tr.tag) == "tr":
                c.add(f"{label} rows", " ".join(t for x in tr if (t := text_of(x))))
    return c
