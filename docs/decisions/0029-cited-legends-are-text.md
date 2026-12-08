# 0029 — The legend of a figure a claim cites is part of its text

**Status:** accepted (2026-12-08).

## Problem

A Results sentence often ends with a figure reference: "Response times
fell across sessions (Figure 3A)." The figure's legend then says what the
sentence leaves out: that each point is one animal, which trials were kept,
which test was run. The tool looked for such details only in the claim's
own paragraph and in the Methods. So a finding could say "the text does
not say what one value is", marked *Not described*, when the legend of the
figure the claim cites says it plainly. Some claims followed by a figure
reference also had no display facet, so nothing recorded which figure they
cite.

## Decision

1. **A claim cites a legend** when its quote names a figure or table, when
   a reference to one follows the quote directly ("(Figure 3A)"), or when
   its display facet quotes one. A claim inside a legend cites the rest of
   that legend. A reference to "Figure 3" cites the main figure's legend,
   and "Figure 3–figure supplement 1" cites that supplement's legend
   (`paragraphs.cited_legends`).
2. **What that legend says about the claim is the paper's text about
   it.** Trace may cite it for a facet, a test's settings, or a check of an
   assumption, just as it cites a Methods passage. Derive may quote it for
   what one value is. In the record, a passage from a legend is a Results
   observation, so a finding can't say the Results are silent when the
   legend speaks. Each trace and derive task lists the legends its claims
   cite, with their text.
3. **A claim that cites a figure needs a display facet.** Decompose sends
   back a claim whose quote names a figure, or is followed directly by a
   reference to one, if it has no display facet.

## Why

Readers take a figure and its legend together with the sentence that
cites them, and authors write that way: the details go in the legend so
the sentence stays short. Calling such a detail *not described* is wrong,
and a reviewer would have to override every such finding by hand.
Counting the legend as Results text, not as Methods, keeps the record
honest about where the paper says it.
