# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause

import json
import zipfile

import pytest
from conftest import make_pdf

from miragold import docx, extract
from miragold.paragraphs import PARAGRAPHS

NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
)


def run(text, bold=False, italic=False):
    props = ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "")
    return f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def para(*runs, style=""):
    pstyle = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{pstyle}{''.join(runs)}</w:p>"


def box(*paragraphs):
    """A text box, with the fallback copy Word keeps beside it."""
    inner = "".join(paragraphs)
    return (
        "<w:r><mc:AlternateContent><mc:Choice><w:drawing><w:txbxContent>"
        f"{inner}</w:txbxContent></w:drawing></mc:Choice><mc:Fallback><w:pict>"
        f"<w:txbxContent>{inner}</w:txbxContent></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r>"
    )


BODY = [
    para(run("A Made-Up Study of Example Things", bold=True)),
    para(run("Results", bold=True)),
    para(
        run("Rates rose by 37 spikes per second, a made-up "),
        run("result"),
        "<w:del><w:r><w:delText>deleted words</w:delText></w:r></w:del>",
        run("."),
        box(para(run("Figure 1: A made-up figure. "), run("Panel A shows rates."))),
    ),
    para(run("A subsection that wraps over a long line", bold=True)),
    para(run("We fit a model"), run(", with this formulation,")),
    para("<m:oMathPara><m:oMath><m:r><m:t>y=a+b</m:t></m:r></m:oMath></m:oMathPara>"),
    para(run("where a is the slope.")),
    para(run("Methods", bold=True)),
    para(run("Fitting", italic=True), run(". Models were fit by hand.")),
    para(run("A second paragraph of the same subsection.")),
    para(run("Table 1: Made-up rates.")),
    "<w:tbl><w:tr><w:tc>"
    + para(run("Block"))
    + "</w:tc><w:tc>"
    + para(run("Rate"))
    + "</w:tc></w:tr><w:tr><w:tc>"
    + para(run("1"))
    + "</w:tc><w:tc>"
    + para(run("12"))
    + "</w:tc></w:tr></w:tbl>",
    para(run("References", bold=True)),
    para(run("Doe J (2020) A made-up reference."), style="Bibliography"),
    para(run("Supplemental Figures", bold=True)),
    para(run("Figure 1–figure supplement 1: Another title. It shows more.")),
]


def write_docx(path, body=BODY):
    xml = f"<w:document {NS}><w:body>{''.join(body)}</w:body></w:document>"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)
    return path


def test_word_paragraphs_sections_legends_and_tables(tmp_path):
    paras, equations = docx.read(write_docx(tmp_path / "paper.docx"))
    got = [(p["section"], p["paragraph"], p["text"]) for p in paras]
    assert got == [
        ("Front matter", 1, "A Made-Up Study of Example Things"),
        ("Results", 1, "Rates rose by 37 spikes per second, a made-up result."),
        ("Figure 1 legend", 1, "A made-up figure."),
        ("Figure 1 legend", 2, "Panel A shows rates."),
        (
            "Results › A subsection that wraps over a long line",
            1,
            "We fit a model, with this formulation, [Equation] where a is the slope.",
        ),
        ("Methods › Fitting", 1, "Models were fit by hand."),
        ("Methods › Fitting", 2, "A second paragraph of the same subsection."),
        ("Table 1 caption", 1, "Made-up rates."),
        ("Table 1 rows", 1, "Block Rate"),
        ("Table 1 rows", 2, "1 12"),
        ("Figure 1—figure supplement 1 legend", 1, "Another title."),
        ("Figure 1—figure supplement 1 legend", 2, "It shows more."),
    ]
    assert equations == [
        {
            "number": None,
            "section": "Results › A subsection that wraps over a long line",
            "paragraph": 1,
            "at": len("We fit a model, with this formulation, "),
            "text": "y=a+b",
        }
    ]


def test_symbols_are_read_as_the_letters_they_show(tmp_path):
    # Word stores a symbol inserted in the Symbol font as the font's code
    sym = '<w:r><w:sym w:font="{}" w:char="{}"/></w:r>'
    body = [
        para(run("Results", bold=True)),
        para(
            run("A time constant "),
            sym.format("Symbol", "F074"),
            run(" "),
            sym.format("Symbol", "F0B3"),
            run(" 4 and "),
            sym.format("Cambria Math", "03B1"),
            run("."),
        ),
    ]
    paras, _ = docx.read(write_docx(tmp_path / "paper.docx", body))
    assert paras[-1]["text"] == "A time constant τ ≥ 4 and α."


def test_not_a_word_file(tmp_path):
    path = tmp_path / "paper.docx"
    path.write_text("not a zip file")
    with pytest.raises(ValueError, match="not a Word document"):
        docx.read(path)


def test_extract_reads_the_word_file_beside_the_pdf(tmp_path):
    # the PDF made from the Word file splits a number with a space, as
    # Word's exports can; the paragraphs keep the Word file's text, and
    # each is placed on its page of the PDF
    folder = tmp_path / "materials" / "manuscript"
    folder.mkdir(parents=True)
    write_docx(folder / "paper.docx", BODY[:3])
    (folder / "~$paper.docx").write_bytes(b"Word's lock file")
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
    result = extract.extract(tmp_path, "manuscript/paper.pdf")
    assert (result.route, result.source, result.not_found) == ("docx", "paper.docx", 0)
    paras = json.loads((tmp_path / PARAGRAPHS).read_text(encoding="utf-8"))
    assert [(p["section"], p["pages"]) for p in paras] == [
        ("Front matter", [1]),
        ("Results", [1]),
        ("Figure 1 legend", [2]),
        ("Figure 1 legend", [2]),
    ]
    assert paras[1]["text"].startswith("Rates rose by 37 spikes")
