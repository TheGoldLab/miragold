# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Running headers, footers, and page numbers in a PDF's page texts.

Extraction leaves them out of paragraphs, and the check of quotes finds
where a page's body starts and ends without them.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence

EDGE = 3
"""Lines at the top and bottom of a page where running headers and footers
are looked for."""


def running_lines(pages: Sequence[str]) -> set[tuple[int, int]]:
    """(page index, line) of running headers, footers, and page numbers.

    A line near the top or bottom of a page counts if, with its digits and
    spaces ignored, it appears near the edge of at least half the pages (and
    at least three), or if it is only a number. A page number at either end
    is ignored too, since it moves from side to side on facing pages, and
    so are spaces, which some PDFs leave out on every other page
    (``"OPEN ACCESSArticle"``).
    """
    edges: dict[tuple[int, int], str] = {}
    for p, page in enumerate(pages):
        lines = page.splitlines()
        kept = [i for i, line in enumerate(lines) if line.strip()]
        for i in kept[:EDGE] + kept[-EDGE:]:
            key = re.sub(r"\s+", "", re.sub(r"\d+", "#", lines[i]))
            edges[(p, i)] = re.sub(r"^#(?=.)|(?<=.)#$", "", key)
    seen = Counter(key for _, key in {(p, key) for (p, _), key in edges.items()})
    common = max(3, (len(pages) + 1) // 2)
    return {at for at, key in edges.items() if seen[key] >= common or key == "#"}
