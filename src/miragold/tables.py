# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Tables kept as Excel files beside the manuscript (decision 0035).

Some manuscripts keep their tables in separate Excel files, which neither
the PDF's text nor the Word file holds. The manifest lists them under
``materials: manuscript: tables:``, and the extract step adds each to the
paragraphs as section ``Table N caption`` (:func:`table_paragraphs`): its
title, then one paragraph per row with each value named by its column,
then each note under the table. Their text is typed in from the file
(``"transcribed": true``), so their quotes are not looked for in the PDF.

The first sheet of each file is read, with the standard library only
(an ``.xlsx`` file is a zip of XML files). A value merged down a column
holds for each row it spans.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path, PurePosixPath

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PACKAGE = "{http://schemas.openxmlformats.org/package/2006/relationships}"
TITLE = re.compile(r"Table\s+(\d+)\s*[.:]?\s*")
"""A table's title, as its first row prints it: ``Table 2. Model fits``."""
NOTE_LENGTH = 20
"""A row with a single value longer than this, not a number, is a note."""


class TableError(ValueError):
    """A table file the tool cannot read; the message says what to do."""


def _column(ref: str) -> int:
    """The 0-based column of a cell reference such as ``"C12"``.

    >>> _column("C12"), _column("AA1")
    (2, 26)
    """
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group():  # type: ignore[union-attr]
        n = 26 * n + ord(ch) - 64
    return n - 1


def _row(ref: str) -> int:
    return int(re.search(r"\d+", ref).group()) - 1  # type: ignore[union-attr]


def _first_sheet(z: zipfile.ZipFile) -> str:
    """The path in the file of the workbook's first sheet."""
    book = ET.fromstring(z.read("xl/workbook.xml"))
    sheet = next(book.iter(NS + "sheet"))
    rid = sheet.get(REL + "id")
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = next(
        r.get("Target")
        for r in rels.iter(PACKAGE + "Relationship")
        if r.get("Id") == rid
    )
    assert target is not None
    return (
        target.lstrip("/")
        if target.startswith("/")
        else str(PurePosixPath("xl") / target)
    )


def read_rows(path: Path) -> list[list[str]]:
    """The first sheet's rows as lists of cell texts, a value merged down a
    column filled in for each row it spans."""
    try:
        with zipfile.ZipFile(path) as z:
            strings = []
            if "xl/sharedStrings.xml" in z.namelist():
                root = ET.fromstring(z.read("xl/sharedStrings.xml"))
                strings = [
                    "".join(t.text or "" for t in si.iter(NS + "t"))
                    for si in root.iter(NS + "si")
                ]
            sheet = ET.fromstring(z.read(_first_sheet(z)))
    except (zipfile.BadZipFile, KeyError, StopIteration, ET.ParseError) as e:
        raise TableError(
            f"{path.name} cannot be read as an Excel (.xlsx) file ({e}). Save it "
            "from Excel as .xlsx, then run miragold extract --replace."
        ) from None
    cells: dict[tuple[int, int], str] = {}
    for c in sheet.iter(NS + "c"):
        v, kind = c.find(NS + "v"), c.get("t")
        if kind == "s" and v is not None:
            text = strings[int(v.text or 0)]
        elif kind == "inlineStr":
            text = "".join(t.text or "" for t in c.iter(NS + "t"))
        else:
            text = (v.text or "") if v is not None else ""
        if text.strip():
            ref = c.get("r", "")
            cells[(_row(ref), _column(ref))] = text.strip()
    for m in sheet.iter(NS + "mergeCell"):
        first, last = m.get("ref", "").split(":")
        if _column(first) != _column(last):
            continue  # merged across columns: one value, kept where it is
        value = cells.get((_row(first), _column(first)))
        for r in range(_row(first) + 1, _row(last) + 1):
            if value is not None:
                cells[(r, _column(first))] = value
    if not cells:
        return []
    n_rows = max(r for r, _ in cells) + 1
    n_cols = max(c for _, c in cells) + 1
    return [[cells.get((r, c), "") for c in range(n_cols)] for r in range(n_rows)]


def table_paragraphs(path: Path) -> list[dict]:
    """A table file's paragraphs, as section ``Table N caption``: the title
    (from the first row, which must start "Table N"), one paragraph per row
    after the header row, each value named by its column ("Model: full;
    AIC: 120"), and each note (a row with one value only, longer than
    :data:`NOTE_LENGTH` and not a number)."""
    rows = [r for r in read_rows(path) if any(r)]
    title = next((v for v in rows[0] if v), "") if rows else ""
    label = TITLE.match(title)
    if label is None or len(rows) < 2:
        raise TableError(
            f"The first row of {path.name} should be the table's title, starting "
            "'Table' and its number ('Table 1. ...'), and the second its column "
            "headings. Correct the file's copy in materials/ or ask the authors, "
            "then run miragold extract --replace."
        )
    texts = [title[label.end() :] or title]
    header = rows[1]
    for row in rows[2:]:
        filled = [v for v in row if v]
        if (
            len(filled) == 1
            and len(filled[0]) > NOTE_LENGTH
            and not re.fullmatch(r"[-−+.,\d\s%]+", filled[0])
        ):
            texts.append(filled[0])
        else:
            texts.append(
                "; ".join(
                    f"{h.strip()}: {v}" if h.strip() else v
                    for h, v in zip(header, row, strict=True)
                    if v
                )
            )
    section = f"Table {label.group(1)} caption"
    return [
        {"section": section, "paragraph": k, "text": t, "transcribed": True}
        for k, t in enumerate(texts, 1)
    ]
