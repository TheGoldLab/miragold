# 0033 — A value the authors' notebook printed can be quoted from its saved output

**Status:** accepted (2026-12-08).

## Problem

A Jupyter notebook saves what each code cell printed when the authors
last ran it. The tool read only a notebook's code and text cells, so a
number the paper reports could be in plain sight in a saved output and
still be marked *Not verifiable* when the audit could not recompute it:
the data were not shared, a pickle was waiting for the auditor, or the
simulation behind it would take hours. Those findings told the reader
nothing was there to check, when the authors' own output was.

A saved output is not a recomputation. It shows what the code printed
on the authors' computer, at some point, from their copy of the data. It
does not show that the code still prints it, or that the shared data give
it.

## Decision

1. **The derive step can quote a saved output** (`in_output`, beside
   `values`, `in_code`, and `cannot`): the notebook, the code cell's
   number among the code cells, the whole lines of its saved output that
   show the value, and the value. The tool checks that the cell's saved
   output holds those lines, and that they show the value, as it checks a
   setting's lines (`in_code`).
2. **Only when the value cannot be recomputed.** A value a script can
   recompute is recomputed; `in_output` comes before `cannot`, not before
   `values`.
3. **It is an output observation, obtained as *printed*** (`Obtained.PRINTED`),
   with its own anchor (`OutputAnchor`: file, cell, commit, quote). The
   check (`verify`) reads the notebook at the code's commit again. The
   report says "printed by the authors' notebook, not run by the audit"
   beside the quote, so a *Consistent* finding that rests on it reads as
   what it is.
4. **The derive task shows the saved output** of each notebook cell the
   trace cites, up to 40 lines a cell, below the cited lines, so the
   assistant does not have to open the notebook to find it.
5. **Text only.** What a cell printed, and the plain text of what it
   returned or displayed. Pictures (a plotted figure), HTML with no plain
   text, and errors are left out.

## Why

The finding then says what is true: the paper's number matches what the
authors' code printed, though that code was not run again. The reader can
weigh that, which *Not verifiable* did not allow.

A new outcome, *consistent with the printed output*, was considered. It
would add a status that every part of the tool lists; the label on the
observation says the same thing where the finding is read.

Reading saved outputs in the trace step instead was considered. Trace
finds where the code does what a claim says; derive is where a value is
obtained, and where the alternative to a printed output, *cannot*, is
given.

## Notes

**2026-12-13.** A notebook often prints a p value as a bound
(`p<0.001`). The value could only be entered with "=", so it was saved
as p = 0.001 and compared with the paper's "p < 0.001": 0.001 is not
below 0.001, and each such finding was marked as differing when nothing
differed. Now `in_output` takes the `relation` the output prints, and
the tool sends back a value whose quote shows a bound the answer leaves
out. A printed bound agrees with a stated inequality in the same
direction when every value it allows satisfies it (`< 0.001` agrees with
`< 0.001` and `< 0.01`; `≤ 0.01` does not agree with `< 0.01`). It
cannot confirm a stated value or a bound the other way, so the compare
step gives such a finding as not verifiable. Derive v10, compare v11.
