# 0026 — Display equations: a mark in the text, a picture as printed

**Status:** accepted (2026-12-08). Recorded after it was built.

## Problem

A display equation's layout is lost in a PDF's text, and often in the
XML too (some journals give it only as a picture). Read as text, it
breaks the quotes around it and gives values that are not in the paper.
An auditor who types an equation in for a derivation can also make a
slip that looks like a slip in the paper.

## Decision

1. **The paragraphs hold a mark, not the equation.** A mark such as
   `[Equation 3]` stands where each display equation is set. The check
   finds the words on each side of a mark and does not compare the
   equation.
2. **Each equation is kept as a picture.** `work/extract/equations.json`
   lists each one, with its page and place, and `work/extract/equations/`
   holds its picture as printed. The report shows the picture after the
   mark.
3. **An equation is known by its printed number, or by its place.** One
   without a number is keyed by page and height (`p22@233`). A number
   read out of order is not used, and a gap is noted, not filled. The
   auditor's corrections are in `derivations/equation_numbers.yaml`.
4. **Typed equations are compared by eye.** The auditor's LaTeX, in
   `derivations/equations.yaml`, is drawn beside each picture by
   `miragold equations`, in one page that opens without a connection.

## Why

The tool cannot read an equation's meaning reliably, and a wrong reading
would look like a finding. A picture beside the auditor's version lets a
person tell a typing slip from a slip in the paper.
