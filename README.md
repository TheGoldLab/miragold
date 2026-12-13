# miragold: the gold standard for manuscript integrity and rigor audits

Audits a scientific paper together with its code and data. An audit finds
every claim the paper makes and the evidence behind it in the Methods, code,
and data (**transparency**), and checks whether each claim agrees with its
evidence (**consistency**).

An AI assistant does the steps that need judgment: splitting the paper into
claims, splitting each claim into parts that can be checked, finding the
Methods passages and code behind each part, and writing scripts that rerun
the code. (A person can do these by hand, slowly.) The tool's own code does
the rest: it checks every answer, compares claims with each other, and
writes the report.

The report shows the paper beside a card for each claim. Each card says
what the Results, Methods, code, and data show, quotes the text, code
lines, or values behind each statement, and says whether they agree and, if
not, how they differ. A reviewer can add to the record but not change it,
for example to note that a mismatch reflects expected variability across
samples.

The tool is not meant to run unattended. A person checks the claims at
several stages, and the report only describes: judgment is left to the
reader. It was built and tested mostly on neuroscience papers, so some
choices (such as what counts as a result) may fit that field best.

## How an audit works

1. **Collect materials.** Put the paper, code, and data in one folder (the
   audit's *workspace*), unchanged, and list them in a manifest,
   `audit.yaml`. The tool lists every file, what each data file holds, and
   what the code reads, so nothing is taken as missing without a look.
2. **Extract information.** The tool takes the paper's text, paragraph by
   paragraph, from the publisher's XML file, the authors' Word file, or the
   PDF.
3. **Parse claims.** An AI assistant splits the text into claims, splits
   each claim into the parts that can be checked, and finds the Methods
   passages and code lines behind each. The tool writes the instructions and
   checks every answer against the paper and the code before accepting it.
4. **Re-derive claims.** Where a number has to be reproduced, the
   assistant writes a short script that reruns the authors' code or
   recomputes it from the data, and the tool runs it.
5. **Record results.** The assistant says what each source states for
   each claim, and the tool assembles the answers into one record. Whether
   sources agree is computed from the values, never typed in.
6. **Check claims.** The assistant says which values, printed in
   different claims, are about the same thing. The tool checks every
   quote, code line, checksum, and value in the record against the
   materials, and lists numbers and comparisons in the paper that no claim
   covers.
7. **Report and review.** The tool writes the report; a person reviews it in
   the browser, confirming or correcting each claim and finding, with a
   reason if they choose to give one.

The tool guides every step (`miragold audit`), with whichever AI
assistant you have; the review in step 7 is yours. A chat or coding
assistant uses your own subscription; letting the tool ask Claude itself
costs money ([API mode](docs/guide.md#api-mode) says how much). The
[user guide](docs/guide.md) covers every step.

## What works, and what does not yet

This is a first version, for testing. Every step above works from start to
finish and has been tried on real papers, but expect rough edges, and
please [report them](docs/guide.md#feedback). Known limits:

- **Cited results are not checked.** A claim that rests on another paper is
  marked as such, and the cited paper is not read.
- **Paragraphs from a PDF alone are a best guess.** The publisher's XML or
  the authors' Word file gives exact paragraphs, but its text can still
  differ from the printed page; the quote check then reports a mismatch to
  look at.
- **A PDF saved from Word** can put spaces inside numbers ("3 7"), from
  which no value can be read. Give the Word file too.
- **Tables kept as Excel files** are read as typed-in text, so their quotes
  are not checked against the PDF.
- **A sentence continued after a full-page figure** is not found by the
  quote check.
- **Code:** Python, MATLAB, R, and Julia files and Jupyter notebooks are
  read. Of a notebook's saved output, only the text is read, not pictures.
  Files inside archives (`.zip`, `.tar.gz`) are listed, but trace does not
  read them.
- **Scripts:** a derivation script may start MATLAB without asking; one
  that starts any other program waits for you to read it and agree.
- **Audits run only on a Mac so far.** The tests pass on Windows and Linux
  too, but no real audit has been run on them yet.

## Working with MIRA

[MIRA](https://www.mira.science) is a draft standard for *claim graphs*:
maps of the argument a paper makes, built from quotes of the paper.
miragold works with it in both directions
([guide](docs/guide.md#for-mira-claim-graphs)):

- **Reading a graph.** Put a claim graph of the paper in
  `materials/mira/`. `miragold check` links each node to the claims whose
  quotes overlap it, and the report's Claim graph tab draws the graph as a
  tree, with each node's claims in their status colours.
- **Writing results.** `miragold export` writes the audit's findings as
  MIRA Verification records (JSON-LD), one for each checked claim.

The two stay separate: a graph maps the argument, and a miragold record
checks the text against the code and data
([0018](docs/decisions/0018-mira-claim-graphs.md)).

## Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), a
free tool that installs Python programs. Then, in a terminal, from a copy of
this repository:

```
uv tool install --editable .
```

This puts the `miragold` command on your path, so it runs from any folder.
Changes to the repository take effect without reinstalling.

To let the tool send tasks to Claude itself with your Anthropic API key
(optional, and it costs money: see [API mode](docs/guide.md#api-mode)),
install it with that option instead:

```
uv tool install --editable '.[api]'
```

## Try it

A complete small audit of a made-up paper is in
[examples/example-audit/](examples/example-audit/README.md). To rebuild it
and open it in the review page:

```
examples/example-audit/rebuild.sh
miragold review examples/example-audit
```

Then open http://127.0.0.1:8765/ in a browser. Press Ctrl-C in the terminal
to stop.

## Start an audit

```
miragold audit my-audit
```

makes the folder `my-audit` with a manifest to fill in, and then takes you
through each step in order. Run it again at any time to pick up where you
left off. See the [user guide](docs/guide.md).

## Commands

Each command works on the current folder, or on the workspace you name last
(e.g., `miragold check my-audit`). `miragold <command> --help` gives the
details.

| Command | Does |
|---|---|
| `audit` | The guided audit: takes you through every step in order |
| `materials` | Lists every file in the materials, what each data file holds, and what the code reads |
| `extract` | Writes the paper's paragraphs, from the publisher's XML, the authors' Word file, or the PDF |
| `handoff <step>` | Writes the files to give an AI assistant for a step: `layout`, `docs`, `segment`, `decompose`, `trace`, `derive`, `compare`, `crosscheck`, or `header` |
| `import <step> <reply>` | Checks an assistant's reply and saves it if it passes |
| `record` | Builds the record, `record/record.json`, from the accepted answers |
| `check` | Checks the record against the materials, lists what no claim covers, and, if it passes, writes the report again |
| `show <claim>` | Prints everything the audit holds on one claim, as text |
| `report` | Writes the report page, `report/audit.html` |
| `export` | Writes the findings for tools that read MIRA claim graphs, `report/verification.jsonld` |
| `review` | Shows the report in your browser, with review actions |
| `equations` | Shows each display equation as printed beside your typed-in version |
| `osf <link> <folder>` | Downloads an OSF project's files, checking each one |
| `feedback` | Shows where the feedback report is and how to send it (nothing is sent) |

## Documentation

- [User guide](docs/guide.md): every step of an audit, the workspace's
  layout, and the manifest.
- [Design](docs/design.md): the design as it stands, and
  [decisions](docs/decisions/README.md): why it is so.
- [Development](docs/development.md): changing the tool, and the rules for
  its code and documentation.
- [Feedback reports](docs/feedback.md) and [release](docs/release.md).

## License

Copyright (c) 2026, Joshua I. Gold. Released under the BSD 2-Clause License;
see [LICENSE](LICENSE). The package bundles KaTeX (`src/miragold/katex/`),
which draws the maths on the equations page, under the MIT License; see
[its license](src/miragold/katex/LICENSE).
