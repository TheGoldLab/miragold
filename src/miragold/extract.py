# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""The extract step: the manuscript's paragraphs, from its files.

``miragold extract`` writes, in ``work/extract/``:

- ``published.txt``: the PDF's text layer, against which quotes are
  checked, followed by any supplement the manifest names, and
  ``outline.json``: the PDF's outline (:mod:`miragold.pdftext`).
- ``paragraphs.json``: the paragraphs, in the form :mod:`miragold.paragraphs`
  reads, each with the PDF pages it is on.
- ``equations.json``: the display equations, from the publisher's XML
  (:func:`~miragold.jats.jats_equations`, matched to the PDF's) or the PDF
  (:mod:`miragold.equations`), each with its number, the
  paragraph it is set in, and its page and place on the page. In the
  paragraphs' text a mark stands for each (``"[Equation 3]"``).
- ``equations/``: a picture of each equation as printed
  (:mod:`miragold.pictures`), ``001.png`` for the first.

There are four ways to find the paragraphs:

1. **Publisher's XML** (:mod:`miragold.jats`). When there is one ``.xml``
   file beside the manuscript, the paragraphs come from it, and each
   sentence is looked up in the PDF text layer for its pages
   (:mod:`miragold.locate`); sentences not found there are listed under
   ``not_in_pdf``.
2. **Authors' Word file.** When there is no XML but one ``.docx`` file
   beside the PDF (the authors' own manuscript, before typesetting), the
   paragraphs come from it (:mod:`miragold.docx`) and are looked up in the
   PDF text layer as in route 1. Its breaks and words are exact, which a
   PDF exported from Word does not always give: such a PDF's text can
   split words and numbers with spaces ("collap sed", "3 7").
3. **PDF only** (:mod:`miragold.pdfparagraphs`, from the printed lines
   of :mod:`miragold.pdflines`). These breaks are a best guess, so the
   paragraphs are marked ``approximate``.
4. **GROBID**, if the manifest names a GROBID server
   (:mod:`miragold.grobid`): it reads the PDF instead of route 3, and its
   paragraphs are looked up in the PDF text layer as in route 1. They are
   still a best guess, so they are marked ``approximate``. If the server
   does not answer, route 3 is used, and the result says why.

Paragraphs get the tool's own labels (no ``key``), so claim IDs follow the
manuscript's sections whatever the journal.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from miragold import docx, graph, grobid, numbering, pictures
from miragold.equations import (
    EQUATIONS_FILE,
    PICTURES,
    Equation,
    draw_equations,
    find_equations,
    match_equations,
    number_equations,
    number_records,
    numbering_note,
    record,
    write_equations,
)
from miragold.jats import jats_equations, jats_paragraphs
from miragold.locate import fill_in, locate
from miragold.paragraphs import (
    FOLDER,
    PARAGRAPHS,
)
from miragold.pdflines import ENDS_SENTENCE, read_lines
from miragold.pdfparagraphs import (
    EQUATIONS,
    MARKER,
    NOTE,
    OTHER,
    UNREADABLE,
    pdf_paragraphs,
)
from miragold.pdftext import TEXT, read_pdf, read_text, write_text_layer
from miragold.sections import (
    SEPARATOR,
    Heading,
    Sections,
    figure_number,
)
from miragold.tables import table_paragraphs
from miragold.words import plural

READ_ERRORS = (OSError, ValueError, ET.ParseError, PyPdfError)
"""What reading a damaged or wrong file can raise."""


SPLIT_NUMBER = re.compile(
    r"\d\.\s\d+"  # "0. 35"
    r"|(?<![\w.,/])\d+ \d+(?:/\d+)?(?=[\s,;:)\]%])"  # "3 7", "1 2/59"
    r"|\d\.\d+ \d+(?=[\s,;:)\]])"  # "−0.3 0"
)
"""A number the PDF's text splits with a space, as PDFs saved from Word can."""


EXAMPLES = 3
"""Examples given of each kind of suspect text."""


def suspects(paragraphs: Sequence[Mapping]) -> list[str]:
    """What in the extracted paragraphs looks wrong, each with what to do:
    numbers split by a space ("3 7", "0. 35"), from which no claim's value
    can be read; and a section's first paragraph that looks like the rest
    of its heading (short, starting in lower case, not ending a sentence)."""
    split = [
        m.group()
        for p in paragraphs
        if not p.get("transcribed")
        for m in SPLIT_NUMBER.finditer(p["text"])
    ]
    tails = [
        p["text"]
        for p in paragraphs
        if p["paragraph"] == 1
        and SEPARATOR in p["section"]
        and len(p["text"]) < 80
        and p["text"][:1].islower()
        and not ENDS_SENTENCE.search(p["text"])
    ]
    out = []
    if split:
        shown = ", ".join(f'"{s}"' for s in split[:EXAMPLES])
        out.append(
            f"{plural(len(split), 'number')} in the paragraphs "
            f"{'looks' if len(split) == 1 else 'look'} split by a "
            f"space ({shown}), so no value can be read from them. If the PDF "
            "was saved from Word, put the Word file beside it and run miragold "
            "extract --replace; otherwise fix them in paragraphs.json before "
            "segmenting."
        )
    if tails:
        shown = ", ".join(f'"{s}"' for s in tails[:EXAMPLES])
        out.append(
            f"{plural(len(tails), 'paragraph')} "
            f"{'looks' if len(tails) == 1 else 'look'} like the rest of a "
            f"heading ({shown}): join each to its section's name in "
            "paragraphs.json and remove it, before segmenting."
        )
    return out


# --- The step ----------------------------------------------------------------


@dataclass
class Result:
    route: str
    """``"xml"``, ``"docx"``, ``"pdf"``, or ``"grobid"``."""
    paragraphs: int
    not_found: int = 0
    """XML, Word, and GROBID routes: sentences not found in the PDF text
    layer."""
    filled: int = 0
    """XML and Word routes: sentences given characters the file leaves out,
    from the PDF (:func:`fill_in`)."""
    legends_not_found: int = 0
    """XML and Word routes, with no supplement named: those sentences in
    figure legends."""
    left_out: dict[str, int] = field(default_factory=dict)
    """PDF route: lines left out, by section (the reference list) or
    :data:`UNREADABLE`."""
    source: str | None = None
    """XML and Word routes: the file the paragraphs came from."""
    grobid: str | None = None
    """The GROBID server asked."""
    grobid_failed: str | None = None
    """Why GROBID's paragraphs were not used, if it was asked."""
    unplaced: int = 0
    """GROBID route: paragraphs in :data:`~miragold.grobid.UNPLACED`."""
    equations: int = 0
    """Display equations listed."""
    tables: int = 0
    """Tables read from Excel files (:mod:`miragold.tables`)."""
    pictured: int = 0
    """Equations with a picture."""
    pictures_failed: str | None = None
    """Why the equations have no pictures, if they have none."""
    numbering: str = ""
    suspects: list[str] = field(default_factory=list)
    """What looks wrong in the paragraphs (:func:`suspects`)."""
    sections: list[str] = field(default_factory=list)
    """The paragraphs' major sections, in reading order, for the manifest's
    ``settings: scope``; figure legends are counted as one entry."""
    """What to check in the equations' numbers (:func:`numbering_note`)."""


def find_xml(manuscript: Path) -> Path | None:
    """The publisher's XML: the manuscript itself, or the one beside it."""
    return _beside(manuscript, ".xml")


def find_docx(manuscript: Path) -> Path | None:
    """The authors' Word file: the manuscript itself, or the one beside it
    (not Word's ``~$`` lock files)."""
    return _beside(manuscript, ".docx")


def _beside(manuscript: Path, suffix: str) -> Path | None:
    if manuscript.suffix.lower() == suffix:
        return manuscript
    found = sorted(
        f for f in manuscript.parent.glob(f"*{suffix}") if not f.name.startswith("~$")
    )
    return found[0] if len(found) == 1 else None


def extract(
    workspace: Path,
    manuscript: str,
    server: str | None = None,
    supplement: str | None = None,
    tables: Sequence[str] = (),
) -> Result:
    """Write the text layer, outline, and paragraphs for the workspace.

    ``manuscript`` is the manuscript's path in ``materials/``, as the
    manifest gives it; ``server`` is a GROBID server to read the PDF with
    when there is no publisher's XML; ``supplement`` is a separate PDF
    printing what the article's PDF leaves out (often the figure
    supplements), whose text is added to the text layer. ``tables`` are
    tables kept as Excel files (:mod:`miragold.tables`): their paragraphs
    take the place of any the manuscript has for the same tables.
    """
    added = [p for t in tables for p in table_paragraphs(workspace / "materials" / t)]
    path = workspace / "materials" / manuscript
    xml = find_xml(path)
    word = find_docx(path) if xml is None else None
    pdf = path if path.suffix.lower() == ".pdf" else None
    folder = workspace / FOLDER
    fixes = numbering.read_corrections(workspace / numbering.CORRECTIONS)
    pages: list[str] = []
    outline: tuple[Heading, ...] = ()
    equations: list[Equation] = []
    if pdf is not None:
        pages, outline = read_pdf(pdf)
        more = None
        if supplement is not None:
            other = workspace / "materials" / supplement
            more = (other.name, read_pdf(other)[0])
        write_text_layer(folder, pages, outline, pdf.name, more)
        printed = read_lines(pdf)
        boxes = [p.mediabox for p in PdfReader(pdf).pages]
        width = max((float(b.width) for b in boxes), default=612)
        height = max((float(b.height) for b in boxes), default=792)
        equations = find_equations(printed, width, height)
        if xml is None and word is None:
            number_equations(equations, fixes)
    records = [record(e) for e in equations]
    if xml is not None or word is not None:
        if xml is not None:
            root = ET.parse(xml).getroot()
            paragraphs, listed = jats_paragraphs(root), jats_equations(root)
        else:
            paragraphs, listed = docx.read(word)
        records = match_equations(listed, equations)
        for r in records:
            r["read"], r["trusted"] = r["number"], True
        number_records(records, fixes)
        filled = 0
        if pages:
            text = read_text(workspace / TEXT)
            filled = fill_in(paragraphs, text, records)
            locate(paragraphs, text)
        for p in paragraphs:
            p.pop("formulas", None)
        result = Result(
            "xml" if xml is not None else "docx",
            len(paragraphs),
            sum(len(p.get("not_in_pdf", [])) for p in paragraphs),
            legends_not_found=0
            if supplement
            else sum(
                len(p.get("not_in_pdf", []))
                for p in paragraphs
                if figure_number(p["section"]) is not None
            ),
            source=(xml or word).name,
            filled=filled,
        )
    elif pdf is None:
        raise ValueError(
            f"materials/{manuscript} is not a PDF, a publisher's XML file, or "
            "a Word file"
        )
    else:
        failed = None
        if server is not None:
            try:
                tei = grobid.request(pdf, server)
                root = ET.fromstring(tei)
            except READ_ERRORS as e:
                failed = f"{type(e).__name__}: {e}"
            else:
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "grobid.tei.xml").write_bytes(tei)
                majors = tuple(Sections(outline, pages).majors)
                paragraphs = grobid.tei_paragraphs(root, majors)
                locate(paragraphs, read_text(workspace / TEXT))
                for p in paragraphs:
                    p["approximate"] = True
                result = Result(
                    "grobid",
                    len(paragraphs),
                    sum(len(p["not_in_pdf"]) for p in paragraphs),
                    grobid=server,
                    unplaced=sum(p["section"] == grobid.UNPLACED for p in paragraphs),
                )
        if server is None or failed is not None:
            paragraphs, left_out = pdf_paragraphs(printed, outline, equations)
            records = [record(e) for e in equations]
            result = Result(
                "pdf",
                len(paragraphs),
                left_out=dict(left_out),
                grobid=server,
                grobid_failed=failed,
            )
    if added:
        replaced = {p["section"] for p in added}
        paragraphs = [p for p in paragraphs if p["section"] not in replaced] + added
        result.paragraphs = len(paragraphs)
        result.tables = len(tables)
    folder.mkdir(parents=True, exist_ok=True)
    (workspace / PARAGRAPHS).write_text(
        json.dumps(paragraphs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    graph.write_text(workspace)
    if pdf is not None and any(r["box"] for r in records):
        try:
            draw_equations(folder, pdf, records)
        except pictures.pdfium.PdfiumError as e:
            result.pictures_failed = str(e)
    write_equations(folder, records)
    result.numbering = numbering_note(records, fixes)
    result.sections = section_names(paragraphs)
    result.suspects = suspects(paragraphs)
    result.equations = len(records)
    result.pictured = sum(bool(r.get("picture")) for r in records)
    return result


def section_names(paragraphs: Sequence[Mapping]) -> list[str]:
    """The major sections of ``paragraphs`` in reading order (a subsection
    counts as its section), with all figure legends as one entry and all
    table parts as another."""
    names: list[str] = []
    counts: Counter[str] = Counter()
    for p in paragraphs:
        name = p["section"].split(SEPARATOR)[0].strip()
        kind = re.match(r"(Figure|Table) (?:[A-Z]\.)?\d", name)
        if kind:
            name = f"{kind.group(1)} …"
            counts[name] += 1
        if name not in names:
            names.append(name)
    return [
        f"{n} ({plural(counts[n], 'paragraph')})" if counts[n] else n for n in names
    ]


def describe(result: Result) -> str:
    """What the extract step did, for the user, and what looks wrong."""
    return (
        _describe(result)
        + (
            f" {plural(result.tables, 'table')} came from Excel files; their text is "
            "typed in from those files, so their quotes are not checked against "
            "the PDF."
            if result.tables
            else ""
        )
        + "".join(" " + s for s in result.suspects)
        + (
            " Sections, as settings › scope in the manifest names them: "
            + "; ".join(result.sections)
            + "."
            if result.sections
            else ""
        )
    )


def _describe(result: Result) -> str:
    if result.route in ("xml", "docx"):
        name = "XML" if result.route == "xml" else "Word file"
        text = (
            f"Wrote {result.paragraphs} paragraphs to {PARAGRAPHS}, taken from the "
            + (
                f"publisher's XML file ({result.source})."
                if result.route == "xml"
                else f"authors' Word file ({result.source})."
            )
        )
        if result.filled:
            text += (
                f" {result.filled} sentences left out a few characters the PDF "
                f"prints (such as a '∼' before a number, or a formula the {name} "
                "has only as a picture); they were put in from the PDF, and each "
                f"sentence as the {name} had it is listed under from_pdf."
            )
        if result.not_found:
            text += (
                f" {result.not_found} sentences were not found in the PDF; they "
                "are listed under not_in_pdf. Usually that is a formula or "
                "symbol the two files write differently, but check them: quotes "
                "are checked against the PDF. Many of them mean the two files are "
                "different versions of the paper."
            )
        if result.legends_not_found:
            text += (
                f" {result.legends_not_found} of them are in figure legends. If "
                "the journal prints some legends (often the figure supplements') "
                "in a separate PDF, name it in the manifest (materials › "
                "manuscript › supplement) and run miragold extract --replace."
            )
        return text + _equations_note(result)
    if result.route == "grobid":
        text = (
            f"Wrote {result.paragraphs} paragraphs to {PARAGRAPHS}, read from the "
            f"PDF by GROBID ({result.grobid})."
        )
        if result.not_found:
            text += (
                f" {result.not_found} sentences were not found in the PDF text; "
                "they are listed under not_in_pdf. Usually that is a formula or "
                "symbol GROBID wrote differently, or text it took from a figure."
            )
        if result.unplaced:
            text += (
                f" GROBID could not place {result.unplaced} paragraphs; they are "
                f'at the end, in "{grobid.UNPLACED}". Move any that belong in '
                "the paper's text (most are), and delete the rest."
            )
    else:
        text = f"Wrote {result.paragraphs} paragraphs to {PARAGRAPHS}, cut from the PDF text."
        if result.grobid_failed:
            text = (
                f"The GROBID server ({result.grobid}) did not answer "
                f"({result.grobid_failed}), so the tool read the PDF itself. " + text
            )
    text += (
        " There was no publisher's XML or authors' Word file beside the PDF, "
        "so where one paragraph ends and the next begins is a best guess. Open "
        "the file and fix any paragraph that was split or run together before "
        "the next step: claim IDs are built from paragraph numbers. Better "
        "still, look for the article's XML file (PubMed Central, PLOS, and "
        "bioRxiv have one for many papers; the user guide, docs/guide.md, says "
        "where), or ask the authors for their Word file of the same version: "
        "put it beside the PDF and run miragold extract --replace, and the "
        "paragraphs will be exact."
    )
    for what, n in sorted(result.left_out.items()):
        what = (
            what
            if what in (UNREADABLE, OTHER, NOTE, MARKER, EQUATIONS)
            else f"the {what} section"
        )
        text += f" Left out {n} lines of {what}."
    return text + _equations_note(result)


def _equations_note(result: Result) -> str:
    if not result.equations:
        return ""
    source = {"xml": "the publisher's XML", "docx": "the authors' Word file"}.get(
        result.route, "the PDF"
    )
    text = (
        f" Listed {result.equations} display equations from {source} in "
        f"{EQUATIONS_FILE}, each with its number and the paragraph it is set "
        'in, where a mark such as "[Equation 3]" stands for it. '
    )
    if result.pictured == result.equations:
        text += f"{PICTURES}/ has a picture of each as printed."
    elif result.pictured:
        text += (
            f"{PICTURES}/ has a picture of {result.pictured} of them as "
            "printed; the others were not found in the PDF."
        )
    elif result.pictures_failed:
        text += (
            f"Their pictures could not be drawn ({result.pictures_failed}); "
            "check equations against the printed pages."
        )
    else:
        text += "None was found in the PDF, so none has a picture."
    text += (
        " An equation's text in the list is a rough guide: check it against "
        "its picture."
    )
    return text + (f" {result.numbering}" if result.numbering else "")
