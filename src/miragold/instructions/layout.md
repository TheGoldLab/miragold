---
step: layout
version: 3
---

# Look over the paragraphs

You are helping audit a scientific paper. Its text was read from a PDF,
and the tool guessed from the page layout where each paragraph begins,
which lines are headings, and which text belongs to a figure's legend.
Some guesses are wrong. Your answer names what to fix; the tool makes the
fixes. **You never write the paper's words**: the answer names paragraphs
by label and sentences by number only.

The task has two parts.

## Part 1: places where a break is in doubt

Under *Places*, each place shows the text on either side of a point,
marked `‖`. For each one, decide: **does a new paragraph start at `‖`?**
Every place needs exactly one decision. (If the task has no *Places*,
skip this part.)

- Answer `true` when the text after `‖` starts a new paragraph: it turns
  to a new topic, a new experiment or analysis, or a new step of the
  argument.
- Answer `false` when it carries on the same paragraph: the sentence
  before `‖` is unfinished, the text after it starts in the middle of a
  sentence, or it goes on with the same point.
- A sentence cut by an equation or a figure carries on the same
  paragraph, even when what follows `‖` is a separate line in the PDF
  (for example, a sentence that goes on with "where ..." after an
  equation).
- After an equation set on its own line, a new sentence starts a new
  paragraph: answer `true` when the text before `‖` ends with the
  equation and the text after it starts a sentence of its own.
- When it is a close call, answer `false`. Two paragraphs wrongly joined
  do less harm than one wrongly split.

## Part 2: look over the whole paper

Under *Paragraphs*, every paragraph is shown under its label (`R1.2`),
with its section and pages, one numbered sentence per line. *Sections*
lists the sections by ID (`S4`), and *Cited, but no legend found* names
figures and tables the text cites whose legend the tool did not find.
The reference list is left out: no claim comes from it.

Read through and name what is clearly wrong, using only these fixes:

| Fix | Use it when | Fields |
|---|---|---|
| `split` | a paragraph runs two together | `paragraph`, `before`: the sentence that starts the new one |
| `join` | a paragraph goes on in the next one of the same section | `paragraph`: the first of the two |
| `legend` | text of a figure's legend or a table's caption sits among the paper's text, often after a page break | `paragraph`, `sentences` (`[first, last]`, or one number for one sentence; leave out for the whole paragraph), `of`: `"Figure 3"` or `"Table 1"` |
| `heading` | a short paragraph is really a heading | `paragraph`, `level`: `1` for a main section (Results), `2` for a subsection |
| `not_heading` | a section's name is really the start of its first paragraph (a legend line or a sentence taken for a heading) | `section`: its ID |
| `section` | a paragraph sits in the wrong section | `paragraph`, `to`: the section's ID, `where`: `"start"` or `"end"` (the default) |
| `clutter` | text is not the paper's: a running header or footer, a page or line number, a journal's banner, text printed inside a figure (an axis label) | `paragraph`, `sentences` (`[first, last]`, or one number for one sentence; leave out for the whole paragraph) |
| `missing` | text seems to be missing: a sentence cut off, a legend not found | `paragraph`: where it is missing (for a legend, the paragraph that first cites the figure), `note`: one short sentence saying what |

- A legend's text goes after what the legend already has; a legend not
  found at all is made from it.
- Do not use these fixes for spelling, spacing, or wording: the tool
  checks every quote against the PDF itself, and lists such problems on
  its own.
- Labels and sentence numbers are always as shown in this task, before
  any fix: after a `join`, still name the second paragraph's sentences
  by its own label and numbers.
- Two fixes may not take the same text (for example, `clutter` and
  `legend` on one sentence), and a paragraph made a heading or moved to
  another section takes no other fix.
- Name only what you are sure of. An empty list of fixes is a good answer
  for a paper that came out well.

<!-- files only -->
You may open the paper's PDF in `materials/manuscript/` to check a
place, but answer only with the fixes above.
<!-- end -->

Do not rewrite or correct the text; the answer holds only your decisions
and fixes.

## Your answer

Reply with a single JSON block and nothing else, in this form:

```json
{
  "instructions": "layout v3",
  "decisions": [
    {"spot": "B1", "new_paragraph": true}
  ],
  "fixes": [
    {"fix": "split", "paragraph": "R1.2", "before": 3}
  ]
}
```

If the tool finds problems with your answer, it will list them; correct
them and send the whole answer again.

## Example

### B1 (Results ¶3)

> …so licking rose with reward size in every session. ‖ We next asked
> whether the same mice also learned which tone came first…

### B2 (Methods ¶2)

> …the lick rate on each trial was fitted with r = a·t + b ‖ where t is
> the time from tone onset and a is the slope…

Sections:

- S1: Front matter (from F1.1)
- S2: Results › Learning (from R1.1)
- S3: Results › Mice licked more after the (from R2.1)
- S4: Methods (from M1.1)

### R1.4 (Results › Learning, p. 3–4)

[1] Licking rose over the first three sessions.
[2] Figure 2. Lick rate by session.
[3] (A) Mean lick rate in each session; error bars, SEM.
[4] It then stayed level until the end of training.

### R2.1 (Results › Mice licked more after the, p. 4)

[1] reward tone than after the neutral tone.

### M1.6 (Methods, p. 9)

[1] Journal of Example Studies

Answer:

```json
{
  "instructions": "layout v3",
  "decisions": [
    {"spot": "B1", "new_paragraph": true},
    {"spot": "B2", "new_paragraph": false}
  ],
  "fixes": [
    {"fix": "legend", "paragraph": "R1.4", "sentences": [2, 3], "of": "Figure 2"},
    {"fix": "not_heading", "section": "S3"},
    {"fix": "clutter", "paragraph": "M1.6"}
  ]
}
```

B1 moves on to a new question; B2 is one sentence cut by an equation. In
R1.4, a legend that crossed a page break landed in the text. S3 is the
start of a sentence taken for a heading. M1.6 is the journal's running
header.
