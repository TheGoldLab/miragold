# 0030 — Passages and cross-claim values as cards; no Whole paper tab

**Status:** accepted (2026-12-08)

## Problem

The Whole paper tab ([0024](0024-review-section-and-whole-paper.md), item
5) held three lists, each hard to use there:

- **Passages not counted as claims** were a long list cut off from the
  text, though a reader checks each one by reading it in place, beside the
  claims around it.
- **Values printed in more than one claim** could not be filtered with
  the claims, so a reader looking at what differs met them only by
  opening another tab.
- **What could not be checked** (gaps in the materials) is about the
  materials, not about any passage, and sat apart from the coverage notes
  in About.

The name *Whole paper* said none of this.

## Decision

1. **The Whole paper tab goes.** The tabs are About, Claims, and Claim
   graph (if the audit has one).

2. **Each passage not counted as a claim is a card in Claims**, at its
   place in reading order, numbered N1, N2, … in that order. The card
   shows the passage, why the audit set it aside, and the claims it
   repeats. The passage is marked in the text in grey; clicking the mark
   opens the card. A new outcome button, **Not a claim**, shows or hides
   these cards; it counts passages. They are not claims, so the claim-type
   menu does not apply to them.

3. **Each group of values printed in more than one claim is a card in
   Claims**, of a new type, **Across claims**, numbered X1, X2, … in
   reading order. It sits right after the card of the first claim it
   involves. It shows the group's outcome (Consistent or Differs), the
   sentence saying what differs, each value with its claim and place, and
   why the values were joined. The outcome buttons count and filter it
   like any finding. The card of each claim involved still lists the
   values, linked to the group's card. Until crosscheck is done, About
   says the values are not compared yet.

4. **Outcomes are always listed in one order**: Consistent, Differs, Not
   described, Not verifiable, Not traced, Not a claim (buttons and the
   counts on each card).

5. **About holds what is about the whole audit**: the header, the counts,
   a table of outcomes by section, the status paragraph, coverage, and
   *What could not be checked* (the gaps, and the files the code reads
   that are not in the materials).

## Why

Everything a reader checks against the text is now a card in the text's
order, filtered by the same buttons, so nothing is missed by staying in
one tab. "Not a claim" says what the audit decided, in plain words. A
group of values has no single place in the paper; putting it after its
first claim means a reader going in order meets it as soon as one of its
values is in view. The table by section shows where problems cluster.
