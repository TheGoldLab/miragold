# 0034 — Paragraphs read from a PDF are looked over by an assistant, which names fixes the tool makes

**Status:** accepted (2026-12-12). Changes
[0025](0025-extraction-routes.md), point 4.

## Problem

Without the publisher's XML or the authors' Word file, the tool guesses
paragraphs, headings, and legends from the PDF's layout. The checks it
has catch only the faults it already suspects: the list at the end of
extract names the kinds of fault it knows how to spot, and the `breaks`
step asks about the breaks it is unsure of. The faults found since then
are mostly ones it does not suspect: a legend that runs across a page
break merged into a Results paragraph, a legend's line taken for a
heading, a running header left in the text, a panel label such as "(A)"
standing as a paragraph of its own. Each layout fails in its own way, so
fixing the reading for each one does not end (0025, note of 2026-12-12).
The guide tells the user to fix the rest by hand in `paragraphs.json`,
which is slow, easy to get wrong, and not something every scientist
does readily.

## Decision

1. **One optional step, `layout`, replaces `breaks`.** It is offered
   before segment when the paragraphs were read from the PDF (by the
   tool or by GROBID), and not with the XML or a Word file. As with
   `breaks`, it is not offered once segment has an accepted answer, since
   claim IDs follow the paragraph numbers.
2. **The handoff has two parts.**
   - *Doubtful breaks*, as in `breaks`: each place where the tool is
     unsure, marked in the text, needs a yes or no. A reply that leaves
     one out is sent back.
   - *A look-over*: the whole paragraphs list, each paragraph with its
     label, section, pages, and its sentences numbered, and the outline.
     The tool also lists what it can tell is missing, such as a figure
     the text cites with no legend found. The assistant names what looks
     wrong, using only the fixes below.
3. **Fixes come from a fixed list, and name places, not text.** Each
   names a paragraph by its label and, where needed, sentences by number:
   - *split* a paragraph before a sentence;
   - *join* a paragraph to the next;
   - *legend*: these sentences belong to the legend of Figure or Table N;
   - *heading*: this paragraph is a heading, or a heading is the start of
     the paragraph after it;
   - *section*: this paragraph belongs to another section already in the
     outline;
   - *clutter*: these sentences are page clutter (a running header or
     footer, a page or line number, a journal's banner);
   - *missing*: text seems to be missing here, with a short note.
   The reply holds no words of the paper, so the assistant cannot change
   one.
4. **The tool checks the reply and makes the fixes.** It refuses a fix
   whose labels or sentences do not exist, or two fixes that disagree
   about the same text. It removes clutter only where the text is short
   and recurs on other pages; any other clutter, and every *missing*, is
   listed for the user with what to do. It then keeps the paragraphs file
   as it was before (`work/layout/before.json`), writes the new one, and
   lists each change.
5. **Fixing the PDF reading itself** is done only for a fault that
   affects many papers, or that an audit runs into (0025, note of
   2026-12-12); everything else is left to this step.

## Why

An assistant reading the paragraphs as a whole sees at once what a rule
written for one layout misses: a sentence about mice in the middle of a
figure legend, a heading that is a sentence. It takes one reading of the
paper, which segment does anyway, and only when there is no XML or Word
file. Naming fixes from a list keeps the rule of 0025 that the paper's
words stay the tool's own, and saves the user editing the file by hand.

Keeping `breaks` and adding the look-over as a second step was
considered. `breaks` is small and its yes-or-no question is answered
reliably, but two steps would both split and join paragraphs, the second
would depend on the first having run, and each doubtful break would be
judged from a few lines of text on either side. Keeping its question as
the first, required part of one handoff keeps what it does well, with
the whole paper in view.

Having the assistant only report problems, for the user to fix by hand,
was considered. It finds the faults but leaves the slow part to the
user, and a hand edit is more likely to break the file than a checked
fix.

Offering the step for a Word file as well was considered. Its breaks
are exact and the faults above have not been seen there; it can be added
if an audit runs into one.

## Notes

- 2026-12-12: First tried with a real assistant, on a PDF test-set paper
  whose reference list the tool had read as text. Most places in doubt
  were in the reference list, and the assistant left most of its breaks
  as they were, rightly finding a fix for each one out of proportion. The
  reference list is now left out of the task, as no claim comes from it
  (layout v2). A sentence range may also be one number, which the
  assistant gave for one sentence of clutter; the table showed
  `[first, last]` only for legends.
- 2026-12-12: In a second run with a real assistant, the assistant asked
  whether sentence numbers count before or after a join of the same two
  paragraphs. The tool takes them as shown in the task, before any fix,
  and the instructions now say so (layout v3).
