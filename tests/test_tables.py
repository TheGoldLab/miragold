# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Tables kept as Excel files. Every table here is made up."""

import json
import zipfile

import pytest
from conftest import make_pdf
from test_docx import BODY, write_docx

from miragold import extract, settings, tables
from miragold.paragraphs import PARAGRAPHS

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def write_xlsx(path, rows, merged=()):
    """A one-sheet workbook: ``rows`` of cell texts (empty for none), with
    shared strings for text and plain values for numbers, and ``merged``
    ranges such as ``"A3:A4"``."""
    strings: list[str] = []

    def cell(r, c, text):
        ref = f"{chr(65 + c)}{r + 1}"
        try:
            float(text)
        except ValueError:
            strings.append(text)
            return f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>'
        return f'<c r="{ref}"><v>{text}</v></c>'

    body = "".join(
        f'<row r="{r + 1}">'
        + "".join(cell(r, c, x) for c, x in enumerate(row) if x)
        + "</row>"
        for r, row in enumerate(rows)
    )
    merges = "".join(f'<mergeCell ref="{m}"/>' for m in merged)
    sheet = (
        f'<worksheet xmlns="{NS}"><sheetData>{body}</sheetData>'
        + (f"<mergeCells>{merges}</mergeCells>" if merges else "")
        + "</worksheet>"
    )
    shared = (
        f'<sst xmlns="{NS}">'
        + "".join(f"<si><t>{s}</t></si>" for s in strings)
        + "</sst>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{NS}" xmlns:r="{R}"><sheets>'
            '<sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
            'relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml" '
            'Type="worksheet"/></Relationships>',
        )
        z.writestr("xl/worksheets/sheet1.xml", sheet)
        z.writestr("xl/sharedStrings.xml", shared)


ROWS = [
    ["Table 2. Made-up fits of two models", "", ""],
    ["Group", "Model", "AIC"],
    ["Mice", "full", "120.5"],
    ["", "reduced", "131"],
    ["Lower AIC values mean a better made-up fit.", "", ""],
]


def test_a_table_is_its_title_its_rows_by_column_and_its_notes(tmp_path):
    path = tmp_path / "table2.xlsx"
    write_xlsx(path, ROWS, merged=["A3:A4"])
    assert [p["text"] for p in tables.table_paragraphs(path)] == [
        "Made-up fits of two models",
        "Group: Mice; Model: full; AIC: 120.5",
        "Group: Mice; Model: reduced; AIC: 131",  # merged down the column
        "Lower AIC values mean a better made-up fit.",
    ]
    [first, *_] = tables.table_paragraphs(path)
    assert first["section"] == "Table 2 caption" and first["transcribed"]


def test_a_file_that_is_not_a_table_says_what_to_do(tmp_path):
    path = tmp_path / "table.xlsx"
    path.write_text("not a zip file")
    with pytest.raises(tables.TableError, match="cannot be read as an Excel"):
        tables.table_paragraphs(path)
    write_xlsx(path, [["Model", "AIC"], ["full", "120"]])
    with pytest.raises(tables.TableError, match="should be the table's title"):
        tables.table_paragraphs(path)


def test_extract_adds_the_tables_the_manifest_lists(tmp_path):
    folder = tmp_path / "materials" / "manuscript"
    folder.mkdir(parents=True)
    write_docx(folder / "paper.docx", BODY[:3])
    (folder / "paper.pdf").write_bytes(
        make_pdf(
            [
                [
                    "A Made-Up Study of Example Things",
                    "Results",
                    "Rates rose by 3 7 spikes per second, a made-up result.",
                ],
                ["Figure 1: A made-up figure. Panel A shows rates."],
            ]
        )
    )
    write_xlsx(folder / "table2.xlsx", ROWS, merged=["A3:A4"])
    (tmp_path / "audit.yaml").write_text(
        "materials:\n  manuscript:\n    path: manuscript/paper.pdf\n    tables:\n"
        "      - path: manuscript/table2.xlsx\n        sha256: 0123abc\n",
        encoding="utf-8",
    )
    s = settings.load(tmp_path)
    assert s.tables == ("manuscript/table2.xlsx",)
    assert s.checksums["manuscript/table2.xlsx"] == "0123abc"
    result = extract.extract(tmp_path, s.manuscript, tables=s.tables)
    assert result.tables == 1 and result.paragraphs == 8
    assert "1 table came from Excel files" in extract.describe(result)
    paras = json.loads((tmp_path / PARAGRAPHS).read_text(encoding="utf-8"))
    assert [p["section"] for p in paras[-4:]] == ["Table 2 caption"] * 4
