# 0025 — Paragraphs from the XML, the Word file, or the PDF; quotes checked against the PDF

**Status:** accepted (2026-12-08). Recorded after it was built; the
choices below date from 2026-11-03 to 2026-12-08.

## Problem

Claim IDs are built from paragraph numbers, and every quote is checked
against the paper, so the paragraphs have to be right before segment
runs. A PDF does not mark paragraphs: the tool has to guess them from
the layout, and on some layouts it guesses badly. A PDF saved from Word
also puts spaces inside words and numbers ("collap sed", "3 7"), and a
number printed that way cannot be read for a claim's value.

## Decision

1. **Three routes, best first.** `miragold extract` reads the paragraphs
   from the publisher's XML if `materials/manuscript/` has one; otherwise
   from the authors' Word file (`.docx`); otherwise from the PDF, by the
   tool's own reading or, if the manifest names a server, GROBID's.
2. **The PDF stays the copy of record.** Whatever the route, each
   sentence is found in the PDF for its page, and quotes are checked
   against the PDF's text. Characters the XML or Word file leave out but
   the PDF prints are put in from the PDF; any other sentence not found
   is listed for the user.
3. **The PDF route mends what it can from the paper's own words.** A
   space inside a word is taken out where the paper has the joined word
   elsewhere; a hyphen at a line's end is kept where the paper writes the
   word with one. What still looks wrong is named at the end of the step,
   with what to do.
4. **Doubtful breaks go to an assistant, as yes or no** (`breaks`, an
   optional step before segment). The handoff holds only the places where
   a break is in doubt, with the text around each; the answer says
   whether a new paragraph starts there and holds no text, so no word can
   change. The tool makes the splits and joins. The step is not offered
   once segment has an accepted answer.
5. **Extracting again is safe.** Each build of the record finds every
   quote again in the paragraphs as now extracted, so `extract --replace`
   after later steps keeps the record, as long as paragraphs keep their
   numbers.

## Why

The XML and the Word file mark every paragraph, heading, and legend, so
their breaks are exact; the Word file does this for a paper not yet
typeset. But either can differ from what was printed, and the PDF is
what readers see, so it is what quotes are checked against. An assistant
asked about breaks could rewrite the text it is shown; asking only yes or
no keeps the paper's words the tool's own.

## Notes

- 2026-12-12: The PDF route is kept as the last resort, not made as good
  as the XML. Scored against the publisher's XML on the PDF test set
  (`../pdf_testset/`, 32 papers), 89% of body paragraphs come out exactly
  and 94% of sentences are found; most of the misses are in papers never
  opened while the tool was developed. Further work on the PDF reading is
  done only for a fault that affects many papers, or that an audit runs
  into; the remaining breaks are for the `breaks` step and the list of
  what looks wrong. Legends are the exception that may need more: since
  [0029](0029-cited-legends-are-text.md) a cited legend counts as a
  claim's text, and the PDF route misses legends in several layouts.

- 2026-12-12: Point 4 is changed by
  [0034](0034-paragraphs-looked-over.md): the `breaks` step is replaced by
  `layout`, which keeps the yes-or-no question about each doubtful break
  and adds a look-over of the whole paper, whose fixes the tool makes.
