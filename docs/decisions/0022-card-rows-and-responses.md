# 0022 — Claim cards: a row per facet, review marks, and responses

**Status:** accepted (2026-12-08)

## Problem

A claim card ([0019](0019-report-layout.md) left its layout open) shows a
table of facets against sources, then each finding again below it in full.
On a long paper, reviewing it has four problems:

- **The same thing twice.** The table and the list below it both show each
  facet's outcome, so a card with several findings is long.
- **No way to see what has been reviewed.** The page showed a reviewer's
  Override but not a Confirm ([0010](0010-provenance-and-review.md)), so a
  confirmed finding looked unreviewed.
- **One reason, typed many times.** One fix often covers several findings
  of a claim, for example a threshold printed wrongly once, which is found
  as a different quantity, analysis, and population. Each finding had to
  be confirmed separately, with the same reason each time.
- **Nowhere to say what was done about it.** A Confirm says the finding is
  right. A note such as "changed in the next version" is about the claim,
  and is the authors' response that 0010 (rule 2) foresaw but did not
  give a form.

## Decision

1. **The table is the list.** A card has one table, one row per facet
   (and scope), with what each source says. Each row opens to its
   findings, and each finding to its evidence. Rows are closed at first,
   so a card shows the table alone.

2. **Rows are named short.** A row is named by its facet (quantity,
   population, analysis, condition, display, or *whole claim*); a facet with
   several scopes is numbered (quantity 1, quantity 2), and its scope is
   shown when the row is opened.

3. **Each row has a review mark** to the left of its name, explained in a
   key above the cards: not reviewed, partly reviewed, confirmed, status
   changed by a reviewer, or needs re-review because the finding has
   changed since.

4. **A Confirm counts.** The latest Confirm or Override of a finding is the
   review in force, as for cross-claim findings; the page, `miragold
   show`, and the MIRA export give either one.

5. **Several findings, one reason.** *Review findings*, under a claim's
   table, gives one Confirm, or one status, with one reason, to each finding
   ticked. The findings that differ or are not described and are not yet
   reviewed are ticked at first. The log still holds one entry per finding,
   so each is marked stale on its own if it changes. A reason shared by
   several findings is shown once, under the table, naming their rows.

6. **A Response is a note on a claim.** A new operation on claims, with
   the note as its text: who wrote it, when, and what it says, such as
   what was changed in a later version. It changes nothing in the record
   and does not count as reviewing the claim; the status paragraph counts
   claims with a response apart. The latest one is shown at the top of the
   card, and marked for re-review if the claim changes.

## Why

Review is mostly a matter of going down the rows that differ and saying
whether each is right. One table, with the review state on each row, shows
that at a glance and puts the detail one click away, which keeps the card
short. One entry per finding keeps the log exact (a finding that changes
is re-reviewed on its own) while the reviewer types the reason once.
Keeping a response apart from Confirm keeps "the audit is right" separate
from "this is what the authors did about it", which a reader of a later
version needs to tell apart.

## Not decided here

- Whether a response should say who it is from (an author, a reviewer, an
  editor).
- How responses carry over to an audit of a later version of the paper.
