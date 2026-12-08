# 0031 — Saying a source is silent rests on a search the tool repeats

**Status:** accepted (2026-12-08).

## Problem

A *Not described* finding says that the Methods, or the code, say nothing
about something. It is the one finding that claims an absence, and it came
from trace leaving a list empty. Since [0020](0020-ai-use-kept-small.md),
trace reads only the Methods paragraphs and code its own searches turn
up, which keeps each task small. But a search that misses (the claim says
"anticipatory responses", the Methods say "responses faster than 150 ms
were removed") left the list empty just the same, and nothing told the
miss from real silence. A review of one audit found *Not described*
findings whose passage was in the Methods all along, and code said not
to exist that did.

## Decision

1. **An empty list says what was searched for.** Where trace cites no
   Methods passage, or no code, for a facet or a procedure, its answer
   gives `searched`: the words and code names it looked for.
2. **The tool repeats each search over everything.** It searches the
   whole Methods, the legends the claim cites, and every code file for
   each term (ignoring case and spacing), and sends back every place found
   that the answer does not cite. The assistant reads those places and
   cites each, or rules it out with a reason (`ruled_out`). A term found
   in more than 8 places is sent back as too broad, since it rules out
   nothing; one shorter than 3 characters, likewise.
3. **What was searched for travels with the finding.** The compare task
   shows, under each facet, what trace searched for and ruled out, and a
   *Not described* summary says what was searched for.

## Why

The search is the tool's, so it costs no AI use and reads everything,
which an assistant keeping its reading small cannot. It cannot pick the
right words, so the assistant still chooses them; but the words are
written down, so a reviewer can see what *Not described* rests on and
judge whether the search was a fair one.

Other ways considered:

- **Have trace read the whole Methods for each task.** That is the cost
  0020 removed, and reading everything does not stop a reader from
  missing a passage.
- **Have the tool pick the terms (the claim's numbers and words).**
  Numbers are written many ways ("twelve", "12", "a dozen") and the
  short ones are everywhere in code; the tool would send back either
  too much or too little.

Test settings that the Methods leave unstated (tails, a correction) are
not covered yet: trace leaves out a silent setting rather than giving an
empty list.

## Notes

- 2026-12-08: The gap above is closed (trace v9). A test's settings and
  assumptions get the same search: where the Methods or the code say
  nothing of a setting the other states (or the printed test states), or
  of an assumption the test makes, the test's entry gives `searched` and
  `ruled_out`, the tool searches again, and the tool's finding says what
  was searched for.
