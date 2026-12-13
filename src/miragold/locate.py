# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Finding exact paragraphs (from the XML or the Word file) in the PDF's text.

:func:`locate` gives each paragraph the pages it is printed on, where in
its text each page starts, and the sentences not found in the PDF.
:func:`fill_in` puts back the few characters the PDF prints that the XML
leaves out (a "∼" before a number, a formula given only as a picture).
"""

from __future__ import annotations

import re

from miragold.paragraphs import (
    EQUATION_MARK,
)
from miragold.verify import ManuscriptText

SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\u0391-\u03a9\u03b1-\u03c9])")


def fill_in(
    paragraphs: list[dict], manuscript: ManuscriptText, equations: list[dict]
) -> int:
    """Put back the few characters the XML leaves out of a sentence that the
    PDF prints (``"∼50"`` for ``"50"``), and return how many sentences
    changed.

    Where the XML has a formula only as a picture (a paragraph's
    ``formulas``), the formula's text is put in from the PDF as well. A
    sentence with display equations' marks is filled in part by part. Each
    changed sentence or part is listed under ``from_pdf`` as the XML had it,
    and the places of later equations' marks in the paragraph move with the
    text. ``formulas`` is removed.
    """
    changed = 0
    for p in paragraphs:
        text, offset, was = p["text"], 0, []
        formulas, end = p.pop("formulas", []), 0
        for sentence in SENTENCE.split(p["text"]):
            found = manuscript.find(sentence, loose=True) or manuscript.find_split(
                sentence
            )
            # else the parts between display equations' marks, one by one
            pieces = (
                [sentence]
                if found
                else [x.strip() for x in EQUATION_MARK.sub("\0", sentence).split("\0")]
            )
            for s in pieces:
                if not s:
                    continue
                at = text.index(s, offset)
                offset = at + len(s)
                start = p["text"].index(s, end)
                end = start + len(s)
                if found or manuscript.find(s, loose=True):
                    continue
                here = [f - start for f in formulas if start <= f <= start + len(s)]
                new = manuscript.filled(s, here)
                if new is None:
                    continue
                grown = len(new) - len(s)
                for e in equations:
                    here = (e["section"], e["paragraph"]) == (
                        p["section"],
                        p["paragraph"],
                    )
                    if here and e["at"] is not None and e["at"] >= offset:
                        e["at"] += grown
                text = text[:at] + new + text[offset:]
                offset += grown
                was.append(s)
        if was:
            p["text"], p["from_pdf"] = text, was
            changed += len(was)
    return changed


def locate(paragraphs: list[dict], manuscript: ManuscriptText) -> None:
    """Add each paragraph's PDF pages, where in its text each page starts,
    and the sentences not found there. A sentence broken by a page turn,
    or by a legend placed inside it, is found.

    The pages are the ones the paragraph runs over, from its first; a
    sentence also printed elsewhere (a legend's sentence repeated in
    another legend) does not add that page. The first page is set by the
    first sentence printed on one page only: a short sentence printed on
    many (``"A."``) counts only on that page or, if not there, the nearest
    of the two before it.
    """
    for p in paragraphs:
        starts: list[list[int]] = []
        missing = []
        offset = 0
        pieces = []
        for s in SENTENCE.split(p["text"]):
            at, offset = p["text"].index(s, offset), offset + len(s)
            found = (
                manuscript.find(s, loose=True)
                or manuscript.find_split(s)
                or manuscript.find_around_legend(s)
            )
            if found:
                pieces.append((at, s, found))
            else:  # place it by its runs of words the PDF has
                missing.append(s)
                pieces += [(at + i, run, f) for i, run, f in _runs(s, manuscript)]
        first = next((i for i, piece in enumerate(pieces) if len(piece[2]) == 1), 0)
        page = pieces[first][2][0] if pieces else 0
        for i, (at, s, found) in enumerate(pieces[:first]):
            near = [n for n in found if 0 <= page - n <= 2]
            pieces[i] = (at, s, [max(near)] if near else [])
        for at_piece, piece, found in pieces:
            # the piece's page: the one it is on from the last one on, at
            # most two on (past a page holding only a figure)
            later = [n for n in found if not starts or 0 <= n - starts[-1][1] <= 2]
            if later and (not starts or min(later) != starts[-1][1]):
                starts.append([0 if not starts else at_piece, min(later)])
            turn = (
                _next_page_starts(piece, starts[-1][1], manuscript) if starts else None
            )
            if turn is not None:
                starts.append([at_piece + turn[0], turn[1]])
        p["pages"] = sorted({page for _, page in starts})
        if len(starts) > 1:
            p["page_starts"] = starts
        p["not_in_pdf"] = missing


def _runs(
    sentence: str, manuscript: ManuscriptText
) -> list[tuple[int, str, list[int]]]:
    """Runs of whole words, of at least :data:`RUN` characters, that make up
    ``sentence``, each with where it starts and the pages the PDF has it
    on; runs the PDF writes differently (a symbol, a formula) are left out."""
    out, start = [], None
    for m in re.finditer(r"\S+", sentence):
        start = m.start() if start is None else start
        if m.end() - start >= RUN or m.end() == len(sentence):
            run = sentence[start : m.end()]
            if found := manuscript.find(run, loose=True) or manuscript.find_split(run):
                out.append((start, run, found))
            start = None
    return out


RUN = 40
"""Characters in a run of words :func:`_runs` looks for."""


def _next_page_starts(
    sentence: str, page: int, manuscript: ManuscriptText
) -> tuple[int, int] | None:
    """Where in a sentence printed from ``page`` the next page starts, if it
    runs onto it, and that page: the earliest word from which the rest is on
    the next page, or the one after past a page holding only a figure."""
    words = [m.start() for m in re.finditer(r"\S+", sentence)]
    ending = next((i for i in reversed(words) if len(sentence) - i >= TAIL), None)
    if not ending:
        return None
    found = manuscript.find(sentence[ending:], loose=True)
    later = [n for n in found if page < n <= page + 2]
    if not later or page in found:
        return None
    to = min(later)
    cut = next(
        (i for i in words[1:] if to in manuscript.find(sentence[i:], loose=True)),
        ending,
    )
    return cut, to


TAIL = 15
"""Characters at a sentence's end looked for on the next page."""
