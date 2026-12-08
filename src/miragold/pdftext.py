# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""The PDF's text layer, as :mod:`miragold.extract` writes and every check reads it.

``work/extract/published.txt`` holds the PDF's text, each page after a
line ``=== PAGE n ===``; quotes are checked against it, since the PDF is
the manuscript of record. A supplement's pages follow, numbered on and
marked with its file's name (``=== PAGE n (figures.pdf) ===``). Symbols in
typesetters' maths fonts are given as printed (``"p = 0.03"``, not
``"p ¼ 0.03"``; :data:`MATH_FONTS`). ``outline.json`` holds the PDF's
outline (bookmarks), the section headings.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from collections.abc import Sequence
from pathlib import Path

from pypdf import PdfReader

from miragold.paragraphs import (
    FOLDER,
)
from miragold.sections import (
    Heading,
)
from miragold.verify import ManuscriptText

TEXT = FOLDER / "published.txt"


OUTLINE = FOLDER / "outline.json"


PAGE = re.compile(r"\n=== PAGE \d+(?: \(([^\n)]*)\))? ===\n")
"""A page's first line; a supplement's pages name their file in brackets."""


# --- The PDF -----------------------------------------------------------------

_SYMBOLS = {str(i): s for i, s in enumerate("−·×∗÷⋄±∓⊕⊖⊗⊘⊙○°∙≍≡⊆⊇≤≥⪯⪰∼≈⊂⊃≪≫≺≻←→↑↓↔")}
"""A TeX symbol font's first characters, by number (``/C0`` is a minus
sign). Number 14 is a small circle, nearly always a degree sign."""


_DELIMITERS = {"0": "(", "1": ")", "2": "[", "3": "]", "8": "{", "9": "}", "14": "/"}
_DELIMITERS |= {"16": "(", "17": ")", "18": "(", "19": ")", "20": "[", "21": "]"}
_DELIMITERS |= {"26": "{", "27": "}", "32": "(", "33": ")"}
"""A TeX large-delimiter font's brackets, by number."""


_MATH_PI = {"ð": "(", "Þ": ")", "¼": "=", "þ": "+", "½": "["}


_GREEK = {"d": "δ", "m": "μ", "s": "σ", "t": "τ", "w": "ω", "O": "Ω"}


_PIECES = {"0": "(", "1": ")", "2": "[", "3": "]", "8": "{", "9": "}"}
"""Top pieces of brackets built up from parts; the other parts print as
nothing."""


MATH_FONTS: dict[str, dict[str, str]] = {
    "AdvP4C4E74": _MATH_PI
    | {f"/C{n}": s for n, s in _SYMBOLS.items()}
    | {"/C138": "]", "j": "|", "f": "{", "g": "}", "p": "√", "0": "′"},
    "AdvP4C4E46": {f"/C{n}": s for n, s in _DELIMITERS.items()}
    | _PIECES
    | dict.fromkeys("<>:@ABCﬃ", "")
    | {"P": "∑", "X": "∑", "r": "√", "ð": "∫", "Ð": "∫"},
    "AdvP4C4E51": {";": ",", ":": ".", "=": "/"},
    "AdvP80675": {f"/C{n}": s for n, s in _SYMBOLS.items()}
    | {";": "∼", ",": "<", ".": ">", "1": "+"},
    "AdvP40798": {"~": "=", "{": "−", "z": "+"},
    "AdvPSSym": {"ª": "©", "˛": "∈"},
    "AdvEls-ent4": {"o": "<"},
    "AdvPi1": _GREEK | {"4": ">"},
    "AdvPi2": _GREEK,
    "AdvMacMthSyN": _MATH_PI,
    "TeX_CM_Maths_Symbols": _MATH_PI,
}
"""Fonts that typesetters use for mathematics, whose characters the PDF's
text gives as other characters (``"p ¼ 0.03"`` for ``"p = 0.03"``) or as
character numbers (``"/C0"``), and what each stands for."""


_CHARACTER = re.compile(r"/C\d+|.", re.DOTALL)


def font_name(font) -> str:
    """A PDF font's name, without its subset tag (``"ABCDEF+"``)."""
    return str(font.get("/BaseFont", "")).split("+")[-1].lstrip("/") if font else ""


def symbols(text: str, font: str) -> str:
    """Text drawn in ``font``, with a maths font's characters as printed
    (:data:`MATH_FONTS`)."""
    table = MATH_FONTS.get(font)
    if not table:
        return text
    return _CHARACTER.sub(lambda m: table.get(m[0], m[0]), text)


def _page_text(page) -> str:
    """A page's text: the pieces pypdf reads from it, joined (as its own
    ``extract_text`` joins them), with maths fonts' characters as printed."""
    pieces: list[str] = []

    def visit(text, cm, tm, font, size) -> None:
        pieces.append(symbols(text, font_name(font)))

    page.extract_text(visitor_text=visit)
    return "".join(pieces)


def _visible(title: str) -> str:
    """An outline title without the invisible characters some PDFs put in it
    (a byte-order mark, a zero-width joiner, an object placeholder)."""
    kept = (c for c in title if unicodedata.category(c) != "Cf" and c != "\ufffc")
    return " ".join("".join(kept).split())


def read_pdf(path: Path) -> tuple[list[str], tuple[Heading, ...]]:
    """The PDF's text, page by page (:func:`_page_text`), and its outline."""
    logging.getLogger("pypdf").setLevel(logging.ERROR)  # font notes, not errors
    reader = PdfReader(path)
    pages = [_page_text(p) for p in reader.pages]
    headings: list[Heading] = []

    def walk(items: list, level: int) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item, level + 1)
            else:
                page = reader.get_destination_page_number(item)
                if page is None:  # points at no page of this file
                    continue
                headings.append(Heading(_visible(str(item.title)), level, page + 1))

    walk(reader.outline, 0)
    return pages, tuple(headings)


def write_text_layer(
    folder: Path,
    pages: Sequence[str],
    outline: Sequence[Heading],
    source: str,
    supplement: tuple[str, Sequence[str]] | None = None,
) -> None:
    """Write ``published.txt`` and ``outline.json`` into ``folder``.

    A ``supplement`` (its file name and pages) follows the article's pages,
    numbered on from them, each marked with the file's name.
    """
    folder.mkdir(parents=True, exist_ok=True)
    name, more = supplement or ("", ())
    marks = [""] * len(pages) + [f" ({name})"] * len(more)
    (folder / TEXT.name).write_text(
        "".join(
            f"\n=== PAGE {i}{m} ===\n{p}"
            for i, (m, p) in enumerate(zip(marks, [*pages, *more]), 1)
        ),
        encoding="utf-8",
    )
    data = {"source": source, "headings": [h.__dict__ for h in outline]}
    (folder / OUTLINE.name).write_text(
        json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def _read_layer(path: Path) -> tuple[list[str], list[str]]:
    """The pages of a ``published.txt`` file, and the file each is in (``""``
    for the article)."""
    parts = PAGE.split(path.read_text(encoding="utf-8"))[1:]
    return parts[1::2], [f or "" for f in parts[::2]]


def read_pages(path: Path) -> list[str]:
    """The article's pages in a ``published.txt`` file; ``[0]`` is page 1."""
    pages, files = _read_layer(path)
    return [p for p, f in zip(pages, files) if not f]


def read_text(path: Path) -> ManuscriptText:
    """A ``published.txt`` file's pages, a supplement's included, to search."""
    return ManuscriptText(*_read_layer(path))
