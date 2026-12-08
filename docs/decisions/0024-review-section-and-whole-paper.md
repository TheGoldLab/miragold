# 0024 — A Review section on each card, and the Whole paper tab

**Status:** accepted (2026-12-08)

## Problem

After [0023](0023-two-buttons-per-claim.md), three things on the report
page were hard to use:

- **An earlier note could not be changed.** *Review claim* opened empty.
  To change a reason or a response, the reviewer typed it again in full.
  Only the latest entry for a finding or claim is in force, so the card
  never shows more than one note for each. Opening the form empty made it
  look as if a new note would be added beside the old one.
- **The notes were in three places.** The response was at the top of the
  card, a finding's own review was inside its row, and a reason given to
  several findings was under the table. Both buttons were at the bottom.
- **The Issues tab held three unrelated lists** under one name: gaps in
  the materials, every value printed in more than one claim (most of them
  agree), and passages not counted as claims. Only the first are issues.

## Decision

1. ***Edit claim* sits on the line that says where the claim is**, beside
   *Show in text*, and its form opens under that line.

2. **Each card ends with a Review section.** *Review claim* is at its top,
   its form under the button. Below it are the claim's response and each
   review of its findings, in the order they were made. A reason given to
   several findings at once is one note naming their rows.

3. **Each note has an Edit button.** It opens *Review claim* with the
   note's findings ticked and its decision and reason filled in, or, for
   the response, with the response box ready. Saving adds an entry to the
   log as before; the new one is in force and the old one stays in the log.

4. **The response box holds the response in force.** A response is saved
   only if it was changed.

5. **The Issues tab becomes Whole paper**, with three sections: *What
   could not be checked* (the gaps in the materials), *Values that differ
   between claims* (those that agree are folded away under them), and
   *Passages not counted as claims*. Its count is unchanged: gaps and
   values that differ.

## Why

A reviewer looks for what has been said about a claim in one place, and
changes it there. The log keeps every entry, so editing a note loses no
history. The tab's name and headings now say what each list is for, and a
long list of values that agree no longer hides the few that differ.

## Notes

- 2026-12-08: The line under the claim no longer says where it is: it
  holds only *Show in text* and *Edit claim*, since *Show in text* shows
  the place.
