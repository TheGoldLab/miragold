# 0023 — Two review buttons per claim

**Status:** accepted (2026-12-08)

## Problem

After [0022](0022-card-rows-and-responses.md), a claim card on the review
page had seven buttons under it (Response, Confirm, Edit, Split, Merge,
Remove, Add finding), *Review findings* under its table, and four more
under each finding (Confirm, Override, Edit trace, Remove). Several did
the same thing: Review findings and a finding's own Confirm or Override,
or a response and a Confirm written for the same fix. Edit, Split, Merge,
and Remove are four ways of saying how the claim is drawn from the text.

A form could also fail to save without saying so: a required box left
empty was marked only by the browser's small bubble, and nothing after
the reload said what had been saved.

## Decision

1. **Two buttons under each claim.** *Review claim* asks whether the
   audit of the claim is right; *Edit claim* asks whether the claim is the
   right text and type. Findings have no buttons of their own.

2. **Review claim** lists the claim's findings to tick (those that differ
   or are not described, and not yet reviewed, are ticked at first, as in
   0022) and takes one decision with one reason: Confirm, a status
   (Override), Edit the evidence (one finding ticked), Remove, or Add a
   finding the audit missed. The log still holds one entry per finding.

3. **The response is part of Review claim:** an optional box, saved with
   the decision or on its own. It is still the claim-level note of 0022,
   not a review.

4. **Edit claim** takes one choice: the claim is right as drafted
   (Confirm), or change its type or quote, split it, merge other claims
   into it, or remove it.

5. **What is done together is saved together.** The entries of one form
   are checked in order, each against the record with the ones before it
   applied, and saved only if each one can be.

6. **A save is never silent.** The form names a missing reason, finding,
   or field beside Save. After the reload, the card stays open with a
   line saying what was saved, and a note at the foot of the page says it
   too, and whether the filters now hide the card.

Cross-claim findings keep their own Confirm and Override; *Add claim from
selection* is unchanged.

## Why

A reviewer works claim by claim and asks two questions of each: is the
audit right, and is the claim drawn right. One button per question keeps
the card short and puts every option for that question in one place.
Writing the response beside the decision fits how it is used: the fix
that makes a finding acceptable is usually the response.

## Notes

- 2026-12-08: The two buttons moved: *Edit claim* beside *Show in text*,
  *Review claim* at the top of a Review section that ends the card and
  holds the response and the reviews, each with an Edit button
  ([0024](0024-review-section-and-whole-paper.md)).
- 2026-12-08: Item 6 changed: after a save the page reloads where it was,
  with the card open, and no longer adds a line or a note saying what was
  saved; the change itself shows on the card.
