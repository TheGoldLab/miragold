# 0032 — Each *Not verifiable* finding names one of four kinds of reason

**Status:** accepted (2026-12-08).

## Problem

*Not verifiable* was one outcome with a reason in free text. In one
audit it was the largest outcome after *Consistent*, and a reader saw
that many open questions about the paper. But the reasons were of
different kinds, and only some say anything about the paper:

- the text uses a word with no threshold ("a close match"), which no
  check can settle and the reader has to judge;
- the audit did not recompute the value, though the materials would
  allow it, which is a gap in the audit, not in the paper;
- the check needs data or code that were not shared;
- no data or code could show it at all (an ethics approval, how
  participants were recruited).

The report could not tell these apart or count them, because the reasons
were free text.

## Decision

1. **Every *Not verifiable* finding gives a kind of reason**
   (`Finding.unverifiable`, schema version 6), one of:
   - `wording`: the text gives nothing exact to check: a word with no
     threshold, or a number printed as approximate. The reader judges, from
     the values shown ([0008](0008-wording-thresholds.md), rule 4).
   - `not_recomputed`: the materials would allow the check, but the
     audit did not make it. This includes a test the tool cannot yet work
     out, or a setting it does not compare.
   - `not_in_materials`: the check needs data or code that were not
     shared.
   - `outside_materials`: no data or code could show it.

   The free-text reason stays and says the rest. The kind is required for
   *Not verifiable* and refused for any other status.
2. **The kind is part of the outcome, not a new outcome.** The four
   statuses stay as they are, so the buttons, the review, and the counts by
   status do not change.
3. **Who gives it.** Compare's assistant gives it with the reason; the
   tool gives it for its own findings on tests; a reviewer gives it when
   marking a finding, or adding one, as *Not verifiable*.
4. **The report shows it.** Each such finding names its kind, with the
   reason when the summary does not already say it, and About counts the
   *Not verifiable* findings by kind.

## Why

The four kinds call for different responses: a reader's judgment, more
work by the audit, more materials from the authors, or none. Counting
them shows how much of *Not verifiable* the audit itself could still
close.

A separate outcome for *Not recomputed* was considered. It would make
the audit's own gaps more visible, but would add a status to every part
of the tool that lists them, and the count by kind in About shows the same
thing.

Values the authors' notebooks print, which the audit did not recompute,
are not given a kind of their own here; how those outputs enter the record
is a separate decision.

2026-12-08: That decision is [0033](0033-printed-notebook-output.md): a
printed value is quoted from the notebook's saved output, and the finding
rests on it instead of being *Not verifiable*.
