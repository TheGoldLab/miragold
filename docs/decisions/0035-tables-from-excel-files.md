# 0035 — Tables kept as Excel files are read by extract, as typed-in text

**Status:** accepted (2026-12-13).

## Problem

A manuscript before typesetting sometimes keeps its tables in separate
Excel files. Neither the PDF saved from the Word file nor the Word file
holds them, so the extract step found no table, and the claims a table
makes were never audited. The only way round was a script in the
workspace that added the tables to `paragraphs.json`, which had to be
run again after each `miragold extract --replace`, and which each audit
would have to write for itself.

## Decision

1. **The manifest lists the table files** under the manuscript, as
   `tables:`, each with its path and checksum, so `miragold check`
   notices if one changes.
2. **Extract reads each file's first sheet** with the standard library (an
   `.xlsx` file is a zip of XML files): no new dependency. The first row
   is the table's title, which must start "Table" and its number; the
   second, the column headings.
3. **Each table becomes section `Table N caption`**, as a table from the
   XML or the Word file does: the title, then one paragraph per row with
   each value named by its column ("Model: full; AIC: 120"), then each
   note under the table (a row with one long value only). A value merged
   down a column holds for each row it spans. These paragraphs replace
   any the manuscript has for the same table.
4. **The text is typed in** (`"transcribed": true`), as for text in a
   figure: the PDF does not print it, so its quotes are reported as not
   checked rather than looked for.

## Why

A table read row by row, each value named by its column, gives each
claim a quote that says what the value is, which a grid of cells does not.
Other spreadsheet formats (`.xls`, `.csv`, `.ods`) are left out until an
audit needs them; a file that cannot be read gets a message saying to
save it as `.xlsx`.
