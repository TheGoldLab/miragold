# User guide

How to audit a paper with miragold, step by step. The [README](../README.md)
says how to install the tool and try the example audit first. Terms such as
*facet*, *observation*, and *finding* are defined in the
[Glossary](#glossary).

Contents: [What you need](#what-you-need) ·
[The guided audit](#the-guided-audit) ·
[1. Collect materials](#1-collect-materials) ·
[2. Extract information](#2-extract-information) ·
[3. Parse claims](#3-parse-claims) ·
[4. Re-derive claims](#4-re-derive-claims) ·
[5. Record results](#5-record-results) ·
[6. Check claims](#6-check-claims) ·
[7. Report and review](#7-report-and-review) ·
[Equations](#equations) ·
[Practical advice](#practical-advice) ·
[Feedback](#feedback) ·
[The workspace](#the-workspace) ·
[Glossary](#glossary)

## What you need

- The paper as a PDF, and the code and data in the versions the paper used
  (a git commit or archive for the code; checksums or a repository DOI for
  the data).
- If there is one, the article's XML file, beside the PDF
  ([Getting the article's XML](#getting-the-articles-xml)), or, for a
  paper not yet typeset, the authors' Word file of the same version
  ([The authors' Word file](#the-authors-word-file)). It is optional,
  but worth the few minutes it takes to look.
- Whatever the authors' code needs to run (MATLAB, R, Python packages), if
  values are to be reproduced, and enough memory and disk for it.
- An AI assistant. A website chat (such as Claude in a browser) is enough:
  the tool gives it one task at a time and checks every answer. A coding
  assistant (such as Claude Code) opened in the workspace folder can do
  more on its own: read every material, try a derivation and fix it, or
  write the record by hand ([step 5](#5-record-results)).

## The guided audit

```
miragold audit my-audit
```

takes you through the audit in order. Each run opens by naming the step it
picks up at, and lists what is done when it stops. On a folder with no
manifest, it makes the [workspace's folders](#the-workspace) and a
manifest, `audit.yaml`, to fill in. (A folder inside another audit's
workspace, such as its `work/`, gets neither: the guide names that
workspace and stops.)

Then, in this order, the guide:

1. checks that the paper is in `materials/`, and downloads the authors'
   code from the repository the manifest names, at the version the paper
   used;
2. extracts the paper's paragraphs. Paragraphs cut from a PDF are a best
   guess, so it offers to stop for you to look them over, unless a coding
   assistant does the tasks;
3. asks once which kind of assistant will do the tasks: a chat in your web
   browser, a coding assistant on your computer
   ([With a coding assistant](#with-a-coding-assistant)), or none, so that
   the tool asks Claude itself, which costs money ([API mode](#api-mode)).
   It then asks the assistant's name, for the record; the model is
   optional. If the authors' code includes MATLAB files, it also asks
   whether the assistant's scripts may start MATLAB without asking each
   time ([step 4](#4-re-derive-claims));
4. hands out each step that needs judgment: looking over the paragraphs
   (if the text came from the PDF and you agree), reading the authors'
   documentation, splitting the text into claims, splitting each claim
   into facets, and finding the Methods and code behind each facet
   ([step 3](#3-parse-claims));
5. for the claims with numbers, has the assistant write scripts that
   recompute them, and runs each; a script the checks flag runs only once
   you have read it and agreed ([step 4](#4-re-derive-claims));
6. for every claim, has the assistant compare what the sources say, and
   builds the record from the answers ([step 5](#5-record-results)); then
   has it say which values, printed in different claims, are about the
   same thing ([step 6](#6-check-claims));
7. if the audit has no `report/header.html` yet, has the assistant draft it
   from the manifest and the paper's first page ([The report](#the-report));
8. checks the record ([step 6](#6-check-claims)) and, if every check
   passes, writes the report ([step 7](#7-report-and-review)).

With a chat, the guide puts each task on your clipboard to paste into the
chat, and reads the reply you copy back. Before each task it says how far
the step has come, such as `segment: 3 of 11 tasks done` ("so far" while
answers can still open more tasks). Every reply is checked; a reply with
problems gets a note to paste back to the assistant, also on the
clipboard. Where the tool cannot use the clipboard, it gives you a file to
paste or attach, and asks for the path of the reply you saved.

Press Enter at any question to stop, except while a task is on your
clipboard: there Enter means you have copied the reply, and `q` stops.
Every step is also a command of its own, described below.

### With a coding assistant

A coding assistant on your computer (Claude Code, Codex, Cursor) can do the
tasks without any copying. Once you have answered the guide's first
questions, tell the assistant:

```
Run miragold audit my-audit and do the tasks it gives you.
```

If the assistant runs the guide before you have answered, the guide stops
at the first question and shows it. The assistant puts it to you and can
pass your answers on.

Each run lists the tasks waiting and where each reply goes:
`work/<step>/inbox/<task>.txt`. It checks every reply in the inbox and
keeps the good ones in `work/<step>/replies/`. For a reply with problems,
it writes the problems beside it (`<task>.problems.txt`) for the assistant
to correct, and the list of tasks names that reply. When a step is done,
the guide moves on to the next.

A coding assistant reads each step's instructions once, from
`work/<step>/instructions.md`, rather than in every task. The trace
instructions tell it to read only the parts of the Methods and the code
that each claim needs. This keeps an audit within a subscription's usage
limits ([Keeping AI use small](#keeping-ai-use-small)).

A coding assistant that can start helpers (such as Claude Code's
subagents) can share a step's tasks among them, and the guide tells it
how. Each helper takes a few tasks about the same figure, and checks each
reply as soon as it is written with
`miragold import <step> <reply> --handoff <task>`. Helpers do not run
`miragold audit`, which rewrites the task files while the others read
them. When all are done, one run of `miragold audit` keeps the accepted
replies with the others and goes on.

A script the assistant writes runs as soon as its reply passes the checks,
unless the script checks flag it ([step 4](#4-re-derive-claims)). Starting
MATLAB is not flagged if you allowed it when the guide asked. A flagged
script waits for you: run `miragold audit my-audit` yourself in a
terminal. It lists the scripts waiting and what was found in each, for you
to read, and asks once whether to run them.

### API mode

In API mode, the guide sends each task to Claude itself instead of giving
you files to paste. You need an Anthropic API key in `ANTHROPIC_API_KEY`,
and the tool installed with its `api` option (see the
[README](../README.md#install)). API mode is off unless you choose it
(answer 3) when the guide asks which kind of assistant you will use.

It costs a substantial amount: roughly a dollar or two per claim on the
default model, so hundreds of dollars for a whole paper, billed to your API
account (not a Claude subscription). The guide says so and asks you to
confirm before turning it on, and a spending limit in the Anthropic Console
caps what it can cost. What every task of a step shares (its instructions,
and in trace the Methods) is cached, so after the first task it costs about
a tenth as much.

The guide asks before each step, and before running a script the checks
flag. A reply with problems is sent back to the model with the problems,
up to three times; after that, or if the API cannot be reached, you take
over that step by hand. Every reply is kept in `work/<step>/replies/`.

The paper's text and passages of the authors' code and documentation are
sent to Anthropic, and the API's charges apply. The model is set in the
manifest:

```yaml
settings:
  assistant:
    model: claude-opus-5-5
```

A model asked this way cannot open the authors' repository, so the trace
step gives it an index of the code (as `code_access: index` does).

### Keeping AI use small

What an audit costs, in money or in a subscription's usage limits, is
mostly what the assistant reads, and an assistant re-reads its whole
conversation each time it answers. The tool keeps that small
([0020](decisions/0020-ai-use-kept-small.md)): a coding assistant gets
each step's instructions once, and the trace instructions tell it to read
only the parts of the Methods and the code that each claim needs. You can
help:

- Start a new conversation for each step (in Claude Code, `/clear`), so
  the assistant does not carry the last step's reading into the next.
- With helpers working at once, run only two or three at a time: each
  one's reading counts against the same usage limit, and many at once can
  use it all up before a step is done.
- With a chat, paste only the task the guide gives you, and nothing else
  from earlier tasks.

## 1. Collect materials

Copy the paper, code, and data into `materials/`, unchanged (large data can
be linked instead of copied). From then on nothing in `materials/` is
edited: the authors' code is run from a copy, or with its output paths
redirected, and anything the audit adds goes in `derivations/` or `work/`.

Then write the manifest, `audit.yaml` (an assistant can draft it): each
material, where it came from, its version and checksum, the gaps, and the
settings. The tool reads only a few entries; the rest is for people:

```yaml
materials:
  manuscript:
    path: manuscript/paper.pdf
    supplement: manuscript/figures.pdf  # optional (below)
  code:
    path: code
    repository: https://github.com/<owner>/<repo>
    commit: 0123abc...            # the version the paper used, 40 characters
  data:
    path: data
    files:                        # a checksum for each data file the record cites
      - path: data/trials.csv
        sha256: 0123abc...
gaps:
  - missing: The list of trials each figure uses.
    instead: Rebuilt from the selection rule in the Methods.
    claims: [R1.2.a, R1.3.b]
settings:
  scope: [Results, Figure, Table] # the audited sections (below)
```

Paths are relative to `materials/`. Any entry with both a `path` and a
`sha256` gives that file's checksum, which `miragold check` compares the
file against.

`settings: scope` lists the audited sections. Each entry is matched against
the start of a paragraph's section, so `Results` takes every Results
subsection. Patterns can be more exact: `'Figure \d+ legend$'` takes the
legends of the main figures only. The default is the Results, figure
legends, and tables. The extract step ends by naming the paper's sections,
to copy from.

### What the materials hold

The guide (or `miragold materials`) lists every file in `materials/` in
`work/materials/files.md`, wherever it is, including data saved inside the
code repository. For each data file, it gives what the file holds:

- a MATLAB file: its variables, and the fields of each structure;
- a table: its first row;
- a NumPy archive: its arrays;
- a JSON file: its keys;
- an archive (`.zip`, `.tar`, `.tar.gz`): the files inside.

A pickle (`.pkl`) is listed as not opened until you agree to open it (step
4), since opening one can run code saved in it.

The list also names each file the code reads by a name written in the
code, and says whether that file is in the materials, is made by the code
itself, or is neither. Only the last kind is missing. Reads that build the
file's name while the code runs are counted but not followed, so check
those by hand.

### Gaps

A gap is anything the audit could not run or check from the materials as
given: code the paper describes that is not included, functions the code
calls that are not provided, data or intermediate files not shared, or a
script that stops partway. Each gap says what is `missing`, what the audit
did `instead` (a stand-in, a rerun, or nothing), and which `claims` it
affects, if any. Add gaps as the audit finds them.

Before you record something as missing, look for it in
`work/materials/files.md`, by file name and by the names saved in the
files. Authors often keep results such as selected units or fitted values
next to the code that made them.

The report lists the gaps at the top, and each claim's card links to the
gaps that affect it. `miragold check` fails if a gap names a claim not in
the record.

### Text printed apart from the paper

Some journals print part of the paper in a separate PDF, often the legends
of figure supplements, which the paper's PDF gives only as titles. Name
that file as the manuscript's `supplement`, and its text is searched too.

Legends printed in the manuscript itself need nothing more; each becomes a
section of its own. This holds for legends printed at the end under a
heading such as "Supplemental Figures", each labeled in full ("Figure
2–figure supplement 1:"), and for an author manuscript that prints the
figures' legends after the references.

Read from the PDF, a box printed apart from the text in its own font, such
as an Author Summary or a Significance Statement, is also a section of its
own, named by its title.

### Code on OSF

If the authors shared their code on OSF (osf.io) rather than GitHub, give
the project's link as the code's `repository` (no commit is needed), and
the guide offers the download. Or run:

```
miragold osf https://osf.io/<id>/ materials/code --list   # see what is there
miragold osf https://osf.io/<id>/ materials/code          # download it
```

Files over 10 MB (usually data) are left out unless you add `--max-mb` or
`--all`. Every file is checked against OSF's checksum. Since OSF has no
commits, `osf_files.json` in the folder records what was downloaded
instead: each file's size, checksum, OSF version, and date, and the files
left out.

If a download stops, run it again: files already there are not downloaded
again. Only the project's own OSF storage is read, not its sub-projects or
linked storage such as Dropbox.

### Getting the article's XML

Many journals make a second copy of each article as an XML file: plain text
in which every heading, paragraph, figure legend, and table is marked as
such. With it, the tool gets every paragraph exactly right. With the PDF
alone, it has to guess where paragraphs begin and end from how the lines
are printed, and on some layouts it guesses badly, leaving more for you to
check.

- **PubMed Central** (most NIH-funded and open-access papers). Find the
  article's PMCID under its title on PubMed (it looks like `PMC1234567`),
  and open this address in a browser, with your PMCID in both places:
  `https://pmc-oa-opendata.s3.amazonaws.com/PMC1234567.1/PMC1234567.1.xml`.
  If the page says `NoSuchKey`, PubMed Central does not share that
  article's XML; try the journal.
- **PLOS journals:** the article page's Download menu has an "XML" link.
- **bioRxiv:** there is no link on the page, but bioRxiv makes the XML for
  every version of a preprint. Ask your assistant to get it for the version
  you are auditing, from `https://api.biorxiv.org/details/biorxiv/` followed
  by the preprint's DOI (the `jatsxml` entry for each version).

Some journals (the Journal of Neuroscience, for one) are free to read in
PubMed Central but do not share their XML, and older papers often have
none.

Put the file in `materials/manuscript/`, beside the PDF, as the only `.xml`
file there. It must be the same version as the PDF. PubMed Central often
has only the *author manuscript* (the accepted text before the journal's
copyediting), which can differ in small ways. The tool checks every
sentence against the PDF and lists those it cannot find. If it lists many,
the two are different versions: remove the XML and use the PDF alone.

### The authors' Word file

A paper audited before it is typeset (a submission or a revision) has no
publisher's XML. The authors' Word file (`.docx`) does the same job: it
marks every heading, paragraph, legend, and table, and its words are
exactly as typed.

A PDF saved from Word is worse than a typeset one. Its text can put spaces
inside words and numbers ("collap sed", "3 7"), and a number printed that
way cannot be read for a claim's value. So when the manuscript is a Word
file:

1. Export the PDF from it. The PDF is still the copy of record that quotes
   are checked against, and the manifest names it.
2. Put both in `materials/manuscript/`, with the `.docx` as the only one
   there (Word's `~$` lock files do not count).
3. Name the Word file in the manifest too, under the manuscript, so
   `miragold check` notices if it changes. The paragraphs, and so the claim
   IDs, come from it:

```yaml
  manuscript:
    path: manuscript/paper.pdf
    made_from:
      path: manuscript/paper.docx
      sha256: 0123abc...
      how: saved as PDF by Word
```

The tool reads the paragraphs from the Word file, including legends in
text boxes, and finds each sentence in the PDF for its page, as for the
XML. If there is also an XML file beside the PDF, it is used instead.

Tables are sometimes kept in separate Excel files (`.xlsx`), which neither
the PDF nor the Word file holds. List each under the manuscript, with its
checksum:

```yaml
    tables:
      - path: manuscript/table1.xlsx
        sha256: 0123abc...
```

The extract step reads each file's first sheet:

- the first row is the table's title ("Table 1. ...");
- the second row is the column headings;
- each later row becomes a paragraph of section `Table 1 caption`, with
  each value named by its column ("Model: full; AIC: 120");
- a row with only one long value is a note under the table.

These paragraphs replace any the Word file has for the same table. Their
text is typed in from the file (`"transcribed": true`), so their quotes are
not checked against the PDF
([0035](decisions/0035-tables-from-excel-files.md)).

## 2. Extract information

```
miragold extract
```

(the guide runs it for you) writes, in `work/extract/`:

- `published.txt`: the PDF's text, page by page. Every quote in the record
  is checked against it. A supplement's pages follow the paper's, numbered
  on from them and marked with the file's name (`=== PAGE 31
  (figures.pdf) ===`); the check and the report name them as in that file
  ("page 1 of figures.pdf").
- `outline.json`: the section headings; the report is laid out by them.
- `paragraphs.json`: the paragraphs, in reading order, each with its
  section (`Results › Learning`), its number in the section, its pages,
  and its text. A paragraph that runs onto another page also records where
  in its text each page starts, so each quote names the page it is printed
  on. Each paragraph gets a short label, such as `R1.2` for the second
  paragraph of the first Results subsection, and claim IDs are built from
  it (`R1.2.a`).

**With the XML or the Word file**, the paragraph breaks are exact, but the
words can still differ from the printed PDF, and quotes are checked against
the PDF. Where the XML only leaves out a few characters the PDF prints (a
"∼" before a number, a "θ̂", an item's "2.", or a formula it has only as a
picture), the tool puts them in from the PDF and lists the sentence as the
XML had it under `from_pdf`. Any other sentence not found in the PDF is
listed under `not_in_pdf`: check those, and fix the paragraph before
segmenting.

**With the PDF alone**, the breaks between paragraphs, the headings, and
which text belongs to a legend are a best guess. Spaces the PDF puts inside
words ("collap sed") are taken out where the paper has the word elsewhere,
and a hyphen at a line's end is kept where the paper writes the word with
one. Since claim IDs follow the paragraph numbers, have an assistant look
the paragraphs over ([Looking over the paragraphs](#looking-over-the-paragraphs)),
or fix the file by hand, before segmenting.

If you find the XML or the Word file later, put it beside the PDF and run
`miragold extract --replace`. Without `--replace`, an existing paragraphs
file, which may hold your corrections, is left alone.

The extract step ends by naming what looks wrong in the paragraphs, if
anything, each with what to do. It looks for numbers split by a space ("3
7", which a PDF saved from Word can print, and from which no claim's value
can be read), and for a section's first paragraph that looks like the rest
of its heading. Deal with these before segmenting.

Extracting again after later steps is safe as long as the paragraphs keep
their numbers. The next time the record is built (`miragold record`, or the
guide's last step), each quote is found again in its paragraph, and takes
in what the new text puts in from the PDF (a "∼", an "x̄", an item's "2.",
a formula; never a word). A quote whose words changed stops the build and
is named, with what to do. The cross-claim step then asks again about
values whose quotes changed.

A paragraph you type in yourself, such as text printed inside a figure, is
marked `"transcribed": true`. Its quotes cannot be found in the PDF's text,
so the check reports them as unchecked rather than as mismatches.

Display equations (set on lines of their own) are not in the paragraphs'
text: a mark such as `[Equation 3]` stands where each is set. See
[Equations](#equations).

### Looking over the paragraphs

With the PDF alone, the guide offers to have your assistant look over the
paragraphs (`miragold handoff layout`; decision 0034). The task holds the
whole list of paragraphs, each under its label with its sentences
numbered, except the reference list, from which no claim comes. It asks
two things:

- at each place where the tool is unsure of a break, whether a new
  paragraph starts there;
- what else looks wrong, named with a fixed list of fixes: split a
  paragraph, join it to the next, move sentences to a figure's legend,
  make a paragraph a heading or put a heading back into its paragraph,
  move a paragraph to another section, remove page clutter (a running
  header, a page number), or say that text seems to be missing.

The answer names paragraphs and sentences by number and holds none of the
paper's words, so no word can change. `miragold import layout` checks it,
makes the fixes, and says what changed. The paragraphs file as it was
before is kept in `work/layout/before.json`.

Clutter is removed only where it is short and printed on other pages too,
or is a bare page number. Other clutter, and any text said to be missing,
is listed for you to deal with in the paragraphs file before going on. The
step is not offered once segment has an accepted answer.

**GROBID.** Without the XML or a Word file, GROBID (a free program that reads scientific
PDFs) finds paragraph breaks better than the tool does, most of all in
two-column layouts. Run it yourself as a server (its Docker image is the
easiest way) and name it in the manifest,

```yaml
settings:
  extract:
    grobid: http://localhost:8070
```

or add `--grobid http://localhost:8070` to `miragold extract`. The PDF is
sent to that server, so use one you run. Anything GROBID could not place is
put at the end under "Unplaced text", for you to move. If the server does
not answer, the tool reads the PDF itself and says so.

## 3. Parse claims

Each step that needs judgment is done by an assistant, one task file at a
time. The guide runs these commands for you:

```
miragold handoff segment             # writes work/segment/handoffs/*.md
# paste or attach each file in the chat; save the reply as a text file
miragold import segment reply.txt --by "<assistant>"
```

A reply with problems is not saved: the tool prints them in a block to
paste back to the assistant. Accepted replies are kept in
`work/<step>/answers/`, with who wrote them and when.

**Redoing an answer.** When a step's instructions change, answers accepted
under the older version stay in use; the guide lists them each time it
runs. To redo one, delete its file in `work/<step>/answers/` and run
`miragold audit` again. To correct an accepted answer with a new reply, add
`--replace --handoff <task>` to `miragold import`: the new reply takes the
old one's place only if it passes. Later steps keep what they built from
the old answer until they are redone.

### docs: the authors' documentation

Before anyone runs the authors' code, an assistant reads their
documentation: every README and dependency file, the text cells of each
Jupyter notebook, and the opening comment of each script the run will
start (`settings: run: scripts:` in the manifest, or `--script`). Its notes
quote the documentation word for word. Record in `audit.yaml` wherever the
run departs from it.

### segment: the text into claims

The audited paragraphs are split into claims: the smallest statements that
could be true or false on their own. Each gets a type: new result,
referenced result, comparison, interpretation, procedure, or no stated
support.

Results paragraphs come first. Legends and tables follow in a second
round, once the Results are accepted, and may say which Results claims they
restate. Only a sentence that repeats a nearby claim with nothing that
could differ is left out. A sentence that sums a result up in other words
("a tendency", "most") is a claim of its own that restates it.

Every number, comparison word, and test name must be in a claim or left
out with a reason; the left-out items are the coverage check's exclusions
(step 6). To look the claims over as a whole before decompose, run
`miragold show` ([One claim](#one-claim)).

### decompose: claims into facets

Each new-result claim is split into facets: quantity, population, analysis,
condition, and display. A claim that names a figure or table, or is
followed directly by a reference to one ("(Figure 3A)"), must have a
display facet.

**Numbers.** The assistant copies each number as printed, and the tool
reads the value from it, including powers of ten whose superscript the
PDF's text flattens (`p<10−5`). A number printed without a unit takes the
unit of the next one when the two are joined by ±, a dash, or "to"
(`168.25 ± 4.1 ms`, `5–10%`).

**Statistical tests.** The assistant also copies each test the claim
reports, part by part: the statistic, its degrees of freedom, p, N, the
tails and whether the test is paired (only if the text says), and the
effect size. A test printed with p only ("permutation test, p = 0.003") is
copied by its name and p.

From these parts the tool works out p, the N the degrees of freedom imply,
and the effect size, and compares each with what is printed, allowing for
the rounding of the printed statistic. Every p is compared to 3 decimal
places, so any p below 0.0005 counts as 0.000: a printed p = 10⁻³⁰⁰ agrees
with any p below 0.0005, and so does p < 10⁻³⁰⁰. A test the tool cannot
work out (a rank test, say, or one printed without its degrees of freedom)
is *not verifiable*, with the reason. These findings are the tool's own;
`miragold record` adds them to the record
([0015](decisions/0015-statistical-tests.md)).

### trace: the Methods and code behind each facet

For each facet, the assistant finds the passages that describe it and the
code lines that compute it. The passages come from the Methods, or from the
legend of a figure the claim cites, which the task lists with the claim. A
passage from a legend counts as the Results', so a finding can't call the
Results silent on what the legend says
([0029](decisions/0029-cited-legends-are-text.md)).

**Reading the code.** A coding assistant reads the code in `materials/`
itself. Any other assistant browses the authors' public repository at the
manifest's commit. When it cannot (or when the manifest says
`settings: trace: code_access: index`), the handoff carries an index of the
code instead, and the assistant asks for the lines it wants, for up to four
rounds. Every quoted line is checked against the local copy in
`materials/`.

The claims in a task are about one figure or table where they can be (its
legend, its citations, its own words, or its paragraph name it). The task
lists the code files that name that figure, so its code is read once.

**Notebooks.** A Jupyter notebook counts as its code cells only, laid end
to end, each headed by a comment line; line numbers in a notebook are those
of this view. The index lists the headings of a notebook's text cells,
each with the line where the code after it starts. A browser shows a
notebook differently, so when the code holds one, trace sends the index
(unless the manifest says `code_access: repository`). A coding assistant
reads the view in `work/trace/notebooks/`.

**Silence rests on a search.** Where the assistant cites no Methods
passage, or no code, it says what it searched for. The tool searches the
whole Methods, the legends the claim cites, and all the code for the same
words. It sends back each place it finds that the answer neither cites nor
rules out with a reason. A word found in more than 8 places is too broad to
count as a search. The compare task, and so a *not described* finding,
says what was searched for
([0031](decisions/0031-silence-rests-on-a-search.md)).

**Test settings.** For each test that decompose copied, the assistant also
cites where the Methods and the code state its settings, and any check of
normality or equal variances. The settings are: paired or not, tails,
Welch's version, a correction for multiple tests, and, for a bootstrap or
permutation test, the number of resamples, what is resampled, the method
for the confidence interval, and the seed. The assistant names what each
place says in fixed words, and the tool compares them itself:

- the same in text and code is *consistent*, and different is *differs*,
  except that paired and one-sample count as the same (a paired test is a
  one-sample test of the per-pair differences);
- a setting only the code shows is *not described*;
- a setting the text states, with no code found, is *not verifiable*;
- a check of an assumption that only the text names is *not verifiable*
  (it may have been run outside the shared code);
- an assumption the test makes that neither addresses is *not described*
  (a rank test, such as Spearman's ρ, makes no normality assumption).

Each of these silences also rests on a search, given for the test as a
whole, and the finding says what was searched for
([0015](decisions/0015-statistical-tests.md)).

**Procedures.** Procedure claims are not decomposed: trace takes them
whole, beside the result claims about the same figure (a procedure counts
as half a claim toward a task's size of 8). The assistant copies the
numbers each claim states, and cites the Methods and the code lines that
carry the step out, with the values those lines set. Where the code works
in another unit (s for ms, a fraction for %), it names that unit, and the
tool works out the claim's value in it
([0017](decisions/0017-procedures-traced-whole.md)).

## 4. Re-derive claims

Where a value has to be reproduced, a derivation recomputes it: a script in
`derivations/` that runs the authors' code or recomputes the value from
the data. An assistant writes one for every ten claims or so. Before
running the authors' code, read [Practical advice](#practical-advice):
code rarely runs as received.

```
miragold handoff derive              # writes work/derive/handoffs/*.md
miragold import derive reply.txt --by "<assistant>"
```

Each handoff covers up to ten claims. It gives the numbers each claim
prints, the legends it cites, the passages and code lines trace found, the
notes on the authors' documentation, and a list of the materials. (A
coding assistant gets the notes and the list once, in
`work/derive/docs.md` and `work/materials/files.md`.) Below each notebook
cell the trace cites, the handoff shows what the cell printed when the
authors last ran it (up to 40 lines; pictures and errors left out).

The reply gives one script for all the claims, which saves each claim's
values to `derivations/output/values/<claim>.json`. For each number, the
reply says one of:

- where the script saves its value;
- which lines of code set it (a setting such as a time window, which
  nothing computes);
- which lines of a notebook cell's saved output print it, for a value no
  script can recompute ([0033](decisions/0033-printed-notebook-output.md)).
  The report marks such a value as printed by the authors' notebook, not
  run by the audit;
- why it cannot be recomputed.

A setting or printed value in another unit than the paper's (s for ms, a
fraction for %) names its unit, and the compare task then gives the
paper's value in that unit too. A count out of a total ("13/16") is two
values, the count and the total, so each can be compared with what the
data count.

The tool checks the reply, saves the script in `derivations/` (named for
the claims it covers, such as `R1.1.a_to_R1.3.b.py`), and runs it. The
reply is sent back, with what went wrong, if:

- the script fails, does not save a value it promised, or saves a printed
  number as anything but a number;
- a setting's lines do not show its value;
- a printed value's lines are not in the cell's saved output, do not show
  it, or leave out the bound the output prints (`p<0.001` is given with
  its "<").

### Statistical tests

For each statistical test a claim reports that the script recomputes, the
reply also says:

- where the script saves the N behind it;
- what one of those values is, in fixed words (a trial, a block, a
  session, a cell, an animal, a participant), with the words of the text
  that state it, if any (in the claim's paragraph, a legend it cites, or
  the Methods), or that the text does not say;
- optionally, where it saves the values in each group, and, if the script
  reruns the test, the p it gets.

The tool compares the N with the N the text states, and the unit with the
text's: different is *differs*. Where the text does not say what one value
is, the unit is *not described*. It is *not verifiable* instead if the
claim's own words name the unit the script uses ("in 9 of 12 rats"), so a
person reads it.

A rerun's p is compared with the printed p, to 3 decimal places. A
bootstrap or permutation test draws at random, so for one, the reply also
says where the script saves how many resamples it drew. The comparison is
then widened by twice the chance difference between two such runs,
2·√(p(1 − p)(1/n₁ + 1/n₂)) for n₁ and n₂ resamples (about ±0.02 for
p = 0.05 at 1,000 each). The authors' number of resamples is the one trace
found; if none was found, the rerun's is assumed, and the finding says so.
When the rerun runs the authors' code and trace found that it sets a seed,
the comparison is not widened.

From the values in each group, the claim card shows, with no status: N and
skew in each group, the ratio of the largest variance to the smallest, the
share of tied values for a rank test, and the share at a floor or ceiling.
It also shows, for every copied test, what the test assumes. The reader
judges these ([0015](decisions/0015-statistical-tests.md), items 6, 9, and
11).

When a claim reports several tests, the findings call them "test 1", "test
2", and so on, and the card lists each, as the text prints it, under the
claim's location.

### Running scripts safely

A script is a program that could change or delete files on your computer.
Before running one, the tool reads it (without running it) and flags, line
by line, anything a derivation should not need:

- importing a module that can start programs, change files, or reach the
  network (such as `os`, `shutil`, or `subprocess`, which running MATLAB
  or R needs);
- writing outside `derivations/`, or where the check cannot tell;
- deleting or renaming a file;
- running text as code;
- opening a pickle (a `.pkl` file, such as a table of fitted results saved
  by pandas), which can run code saved in the file, unless it is one you
  agreed to (below);
- paths outside the workspace.

A flagged script runs only once you have read it and agreed; open it in a
text editor, or ask your assistant to explain it. Until then the reply is
not saved. `miragold import` asks only at a terminal: run by an assistant,
it does not wait, and prints the command for you to run. The check catches
mistakes, not a script written to get past it.

**MATLAB.** A script runs the authors' MATLAB code through
`miragold.matlab`, which finds MATLAB on the computer. If the code includes
MATLAB files, the guide asks once whether scripts may start MATLAB without
asking each time, and saves the answer in the manifest. The check still
flags anything else in the script, but it does not read MATLAB code:
whatever the authors' code does, MATLAB does.

**Pickles.** Before the derive step, if the materials hold pickles, the
guide lists them and asks whether the tool and the scripts may open them
([0021](decisions/0021-pickles-approved-once.md)). Agree only if they came
from the authors: a pickle that stores classes from the authors' own code
runs that code when it is opened.

Once you agree, the tool opens each pickle in a separate Python process and
writes what it holds (a table's columns and their types, a dictionary's
keys) to `work/materials/files.md`. A script that opens one by a path the
check can work out is not flagged for it. The manifest keeps each file with
its checksum, and a file that changes is asked about again. Without a
terminal (an assistant running the guide), the guide only says that
pickles wait for you.

### Settings and saved values

Everything a script uses must be inside the workspace. Output from a run of
the authors' code made elsewhere goes in `derivations/output/`, or is
linked there.

The manifest's settings for this step:

```yaml
settings:
  derive:
    run: ask            # ask before every script; the default, auto, runs
                        # a script the checks do not flag
    programs: [matlab]  # start MATLAB without asking; [] to ask each time
  pickles:              # pickles you agreed may be opened (the guide
    - path: code/results/fits.pkl   # writes these)
      sha256: 0123abc...
```

A derivation saves its results with `miragold.values.write_values`. It
records the script's checksum and its inputs', so the check can tell when a
value is out of date:

```python
write_values(
    HERE / "output" / "values" / "trials.json",
    {"trials": {"all": len(trials)}, "accuracy_pct": {"session_1": 60.1}},
    script=Path(__file__),
    inputs=[DATA],
    workspace=WORKSPACE,
)
```

The record cites each value by its key (`accuracy_pct/session_1`), so every
number in a finding can be regenerated. Stand-ins for toolbox functions the
audit's computer lacks go in `derivations/` too, each named in the
manifest's gaps.

## 5. Record results

The record (`record/record.json`) holds the claims, the observations of each
source, and the findings that compare them. An assistant writes the
findings, up to ten claims at a time:

```
miragold handoff compare             # writes work/compare/handoffs/*.md
miragold import compare reply.txt --by "<assistant>"
miragold record                      # builds record/record.json
```

Each handoff lists, for each facet of each claim, what each source says,
with a label on every item and value: the Results quote, the Methods
passages, the code lines, and the recomputed values. It also lists what the
tool has already checked for each claim (p, N, and effect size from the
printed test; the test's settings and assumption checks). The assistant
does not check those again, and a facet the tool covered needs no other
finding.

Procedures come in tasks of their own, up to 15 each. They get findings for
the claim as a whole, with no facet: the claim's values beside the values
the code sets, compared exactly.

The reply gives the findings by those labels: which items each compares,
the basis, and the comparisons. The tool computes each status from the
values. A finding the record's rules refuse (a comparison with one source,
a status that contradicts the values) is sent back with the reason. Two
kinds of comparison need more:

- **Opposite signs.** Where two sources use opposite sign conventions (a
  loss printed as −5, stored in the code as a cost of 5), a comparison can
  say so, and the observed values are compared with their sign reversed.
  The report states it beside the tolerance.
- **Ranges.** A stated range ("~2–4 steps") is compared as one range with
  the values it describes, such as the quartiles. Each end is judged at the
  decimals shown ("20–40%" holds 19.6). A hedged range is also widened at
  each end by the amount the reply gives, and the report prints both the
  range and the widening.

A *not verifiable* finding gives its reason and one of four kinds of reason
([0032](decisions/0032-kinds-of-not-verifiable.md)):

- *wording*: a word with no threshold, such as "comparable", for the reader
  to judge from the values shown;
- *not recomputed*: the materials would allow the check, but the audit did
  not make it;
- *not in the materials*: it needs data or code that were not shared;
- *outside the materials*: no data or code could show it, such as an
  ethics approval.

The tool's own findings on tests give a kind of reason too.

`miragold record` then puts together every claim of step 3, these findings,
and the tool's findings on each copied test, with the lines shown beside
each test (the record's `context`).

### A record built in code

A record can also be built by a Python script of the audit's own,
`record/record.py`, which constructs it with `miragold.schema`. The guide
and `miragold record` then leave the record to it. Building it in code
means a malformed record is rejected at once: an unknown claim type, a
claim marked traced with no findings, a status set by hand. The accepted
answers of steps 3 and 4 can be turned into record items with
`segment.record_claims`, `decompose.results_observations`,
`trace.trace_observations`, and `derive.derived_observations`.

A made-up claim, built by hand:

```python
from miragold.schema import Claim, ClaimType, ManuscriptAnchor

text = paragraphs[("Results › Learning", 2)]
quote = "accuracy rose from 62% to 81% over 12 sessions"
start = text.index(quote)
claim = Claim(
    id="R1.2.a",
    type=ClaimType.NEW_RESULT,
    anchor=ManuscriptAnchor(
        file="manuscript.pdf",
        section="Results › Learning",
        paragraph=2,
        char_start=start,
        char_end=start + len(quote),
        page=4,
        quote=quote,
    ),
)
```

For each facet, compare the sources and choose how they should agree:
exactly, to the reported precision, or in direction
([0006](decisions/0006-comparison-rules.md)). Numeric comparisons store the
values and the tolerance, and the tool computes the status from them
([0007](decisions/0007-structured-values.md)). The example audit's
[`record.py`](../examples/example-audit/record/record.py) shows every kind
of item, with helpers worth copying.

## 6. Check claims

The checks are of three kinds: the record matches the materials (quotes,
code, data, and values), every number in the audited text is in a claim,
and a value printed in more than one claim is the same each time. The first
two need no assistant; the third needs one to say which values are about
the same thing.

```
miragold check
```

checks the record (with the review log applied) against the materials:

- every manuscript quote is in the PDF's text, on the page it states, and
  at the character positions it states in its paragraph;
- every code quote matches the cited lines, at the cited commit;
- every data file, and every file in a data folder, matches its checksum
  in the manifest;
- every value is the one its derivation last wrote, and the derivation's
  script and inputs have not changed since.

It also lists every number, comparison word ("higher", "differed"), and
named statistical test in the audited sections that no claim covers. The
text the segment step left out, each piece with its reason, counts as
covered. For anything else, add a claim, or list it in
`record/coverage_exclusions.json` with the reason it holds no checkable
claim (a label, a prediction, a restatement):

```json
{"exclusions": [
  {"paragraph": "R1.1", "quote": "(4 and 8 kHz)",
   "reason": "Describes the task, as the Methods do; it reports no result."}
]}
```

`paragraph` is the paragraph's label, and `restates` (optional) lists the
claims the text repeats, e.g. `["R1.2.a"]`.

Fix each problem the check reports and run it again until it passes. The
results are saved in `work/checks.json`. When the check passes, it writes
the report again, so the report shows them; the report's status paragraph
says whether the results are current.

**Gaps.** The check fails if a gap in the manifest names a claim the record
does not have. It says LOOK AGAIN, without failing, when a gap names
something that is in the materials: a data file, a name saved in one, a
function defined inside another code file, or a package folder. Gaps often
name things that are there on purpose ("each session has its trial lists
but not these"); then there is nothing to do. If not, make sure what the
gap calls missing is not there.

### Values across claims

The check also sets side by side the values the paper prints in more than
one claim, such as a count in the Results and again in a figure legend
([0016](decisions/0016-cross-claim-checks.md)). An assistant first says
which values are about the same thing: the same quantity, for the same
population and condition:

```
miragold handoff crosscheck          # writes work/crosscheck/handoffs/crosscheck.md
miragold import crosscheck reply.txt --by "<assistant>"
```

The handoff lists every printed value, claim by claim, and candidate groups
proposed by three rules:

- one claim restates the other;
- their findings cite the same code lines, data, or Methods paragraph;
- the values have the same name, subject, and unit.

The assistant confirms, splits, or sets aside each candidate, with a
reason, and adds groups the rules missed (a count called "subjects" in one
claim and "participants" in another).

The tool then compares the values of each group at the coarser of the two
printed precisions. A value printed as approximate ("∼50") agrees with one
within 10% of it, and a threshold ("significance threshold 0.05") agrees
with a bound at the same number ("p < 0.05"). The results are written to
`work/crosscheck/findings.json` and shown in the report; a difference does
not fail the check.

The answer is used only for the values it was given. If the record changes,
the step is handed off again, and until it is answered, the check and the
report say it is not done.

## 7. Report and review

### The report

```
miragold report
```

writes `report/audit.html` from the record with the review log applied, and
prints the file's full path to open in your browser
([0019](decisions/0019-report-layout.md)). It has three columns:

- on the left, the paper's sections; click one to go to it;
- in the middle, the whole paper, from its title and authors, with each
  claim marked in the colour of its outcome. Text outside the audited
  sections (`settings: scope`) is grey, and a heading with nothing audited
  under it says *not audited*;
- on the right, three tabs
  ([0030](decisions/0030-whole-paper-into-claims.md)):
  - **About**: the audit's header and footer; the counts; a table of
    outcomes by section, with the *not verifiable* findings counted by
    kind of reason; the status paragraph; coverage; how many groups of
    values across claims were compared and how many differ; and *What
    could not be checked* (the gaps in the materials, each also noted on
    the cards of the claims it affects);
  - **Claims**: a card for each claim (below);
  - **Claim graph**, if the audit has one ([below](#for-mira-claim-graphs)).

**Cards.** A claim's card sets out what the Results, Methods, code, and
data say, with the evidence behind each statement. A finding that differs
names, in bold, the printed values that do not agree with what was found
(`miragold show` marks those comparisons in bold too). Two more kinds of
card sit among the claims, in reading order:

- a passage not counted as a claim (N1, N2, …; marked in the text with a
  dotted grey line), to check that none should be one;
- a group of values printed in more than one claim (*Across claims*, X1,
  X2, …; step 6), right after the card of its first claim. Each claim it
  involves links to it.

**Filters.** Above the cards:

- buttons show or hide each outcome, always in the order Consistent,
  Differs, Not described, Not verifiable, Not traced, Not a claim;
- a menu picks card types;
- *Open all* opens (or closes) every card shown;
- *Go to* finds a card by its ID (press `/` to get there);
- with *follow the text* on, scrolling the paper moves the cards to the
  section you are reading.

Click a marked claim to open its card; open a card, or click *Show in
text*, to see its place in the paper. Pointing at any claim ID shows its
words. The tab and filters are kept in the page's address, so a view can
be bookmarked. Without scripts, the page shows everything in one column.

**The header.** The page's header is the audit's own, in
`report/header.html`: a heading with the paper, what the audit covers, and
where each material came from (the example audit's
[header](../examples/example-audit/report/header.html) shows the form).
Write it yourself, or have an assistant draft it:

```
miragold handoff header              # writes work/header/handoffs/header.md
miragold import header reply.txt --by "<assistant>"
```

The assistant answers with the parts in plain text, from the manifest's
audit and materials parts and the paper's first page. If that page prints
no year, the year comes from the manifest's `year`. The tool checks that
the paper's title is on that page word for word and that the manuscript
and the code each have a line, then writes the file. Edit it as you like:
once the file is there, the step is done.

Text in `report/footer.html` is added to the footer. The report also puts
its status paragraph in the workspace's `README.md`, between markers.

### Review

```
miragold review
```

shows the report at http://127.0.0.1:8765/ (on this computer only). Each
claim card has two buttons
([0023](decisions/0023-two-buttons-per-claim.md)): *Edit claim* beside
*Show in text*, and *Review claim* at the top of the Review section that
ends the card
([0024](decisions/0024-review-section-and-whole-paper.md)).

- *Review claim*: is the audit of this claim right? Select the findings
  (those that differ or are not described, and not yet reviewed, are
  selected for you), choose one decision, and, if you like, write the
  reason once. The decision can:
  - confirm that the selected findings are correct;
  - give them a new status (*not verifiable* also asks for the kind of
    reason);
  - edit the evidence (one finding selected);
  - remove them;
  - add a finding the audit missed.

  The optional *Response* box is a note on the whole claim, such as what
  was changed in a later version of the paper. It does not count as
  reviewing the claim. It can be saved with the decision or on its own,
  and the box holds the response already given.
- *Edit claim*: is the claim the right text and type? Confirm it as
  drafted, or change its type or quote, split it, merge other claims into
  it, or remove it.

The Review section lists the response and each review, in the order made.
To change one, click its *Edit*: the form opens with its findings selected
and its decision and reason filled in. The new note replaces the old one on
the card; the log keeps both.

Each value under *Values that differ between claims* has Confirm and
Override.

A card's table has a row for each facet of the claim, with what each source
says; click a row to see its findings and their evidence. The mark at the
left of each row says whether it has been reviewed (the key is above the
cards). If something needed is missing, the form says so beside Save.
After a save, the page reloads where it was, with the card open, and the
change shows on the card.

Selecting text in a paragraph gives the quote for an edited claim or a
split's parts, and offers *Add claim from selection*. Editing the evidence
keeps or drops each piece of a finding's evidence and adds new evidence: a
passage selected in the paper, or lines of the code by file and line
numbers. A finding that compares numbers, or rests on data, names the
derivation behind it, so it is added in the record, not the page. A change
that would leave a finding invalid is refused, with the reason.

Each action is saved in the review log, `review/log.json`, with its
optional reason, and the report then shows the reviewed record. The review
never edits the record itself. If the record is rebuilt with changes, an
action whose claim or finding changed is marked as needing re-review,
unless it is an override to the status the finding now has anyway, or a
later action replaced it. Actions on claims or findings no longer in the
record are counted apart ([0010](decisions/0010-provenance-and-review.md)).

### One claim

```
miragold show R1.2.a
```

prints everything the audit holds on claim R1.2.a, as text: the claim; what
each source says about each facet, labelled `O1`, `O2`, … as in the compare
step; the values that could not be recomputed and why; the findings, with
their comparisons; the gaps that name it; and the review actions on it.

It works at any step after segment, from the accepted answers, so it shows
the latest even before `miragold record`, and says when
`record/record.json` is older than them. An audit with its own
`record/record.py` is shown from `record/record.json`.

With no claim named, `miragold show` lists every claim, one line each: its
ID, its type, and the start of its quote.

### For MIRA claim graphs

```
miragold export
```

writes `report/verification.jsonld`, for tools that read
[MIRA](https://www.mira.science) claim graphs: maps of the argument a
paper makes. It holds one *Verification record* for each claim with
findings: the claim's quote and place, each finding's status and the
evidence it cites, who drafted it, and any reviewer's override, beside the
computed status, as in the report. It says nothing the report does not; it
says it in terms other tools can read (JSON-LD, with MIRA's and PROV's
vocabulary where they have a term,
[0018](decisions/0018-mira-claim-graphs.md)).

**Naming the audit.** Outside the audit, claims are named from a short name
you give the audit in the manifest, under `audit:`, as
`id: tone-learning-2026` (lowercase letters and digits joined by hyphens).
Claim R1.2.a is then `urn:miragold:tone-learning-2026:R1.2.a`. The export
asks for the name if it is missing. Give the paper's DOI there too, as
`doi: 10.xxxx/...`, so tools can tell which paper the quotes come from.

**Adding a claim graph.** If someone has made a claim graph of the paper,
copy it, as received, into `materials/mira/`, and list it in the manifest
with its checksum, under `materials: mira:`, as for data. It may be in the
claim-graphs JSON format (nodes with an `anchor`, the paper's words each
comes from) or in MIRA's JSON-LD.

**Making one yourself.** Keep the claim-graphs tools in their own
environment: from a terminal where miragold's is active, start them with
`env -u VIRTUAL_ENV`, or their packages are installed into miragold's.
Give them the paper's text as `work/mira/text.txt`, so the graph quotes the
same text the nodes are matched against. `miragold extract` writes this
file from the extracted paragraphs, and rewrites it when the layout step
changes them.

**Linking nodes to claims.** `miragold check` finds each node's quotes in
the paper and links the node to every claim whose quote shares at least 10
characters with it, ignoring case, spacing, and the style of quote marks
and dashes. Each link says whether the claim is inside the node's quote,
the node inside the claim's, or each holds part of the other. The links are
saved in `work/mira/links.json`, and the export names the nodes each claim
is linked to.

A quote not found in the paper, as when it was copied from another version
or pieced together with "…", is listed as not found, not matched by
guesswork. The check counts these nodes and says why, and the report marks
each such quote, since what rests on its node is unknown. To link them, ask
the graph's maker for one quoting this version of the paper. The node for
the paper itself (a SourceDocument with the paper's DOI) is shown as such;
its quote is not looked for. A graph of another paper (its DOI is not the
manifest's) is pointed out.

**The Claim graph tab.** The report's Claim graph tab shows each node, with
where in the paper it quotes and the claims under it in their status
colours; clicking a node marks the paragraphs its quotes are in. A key
above the tree (under *About this graph*, folded until opened) says what
each letter of the node IDs stands for. The IDs are the graph maker's,
numbered in the order it made the nodes, and are not printed in the paper.
A node is named by its subtype when the graph gives one (Hypothesis,
Alternative, Check, Cited). The tree opens two levels deep; the triangle
beside a node folds or opens its branch, and *Show levels* opens the whole
tree to a depth.

**Edges.** The graph's edges (an Evidence node *supports* a Claim, a Claim
*addresses* a Question) are saved with the links, and the tab draws the
tree from them: a node sits under the node it supports, opposes,
addresses, grounds, or follows. A node under several others is drawn in
full once and named, with a link to it, in the other places. Other edges,
such as a request for more work, are listed on the nodes at both ends. An
edge naming a node the graph does not have is pointed out. The edges are
the graph maker's reading of the argument; the audit does not check them
or turn them into `depends_on`.

## Equations

Each display equation is listed in `work/extract/equations.json`, with its
number, the paragraph its mark is in, its page, and where it is on the
page. `work/extract/equations/` has a picture of each as printed (`001.png`
for the first). An equation's text in the list is only a rough guide, since
a formula's layout is lost: check an equation against its picture.

A quote may include a mark such as `[Equation 3]`; the check then finds the
words on each side of it, and does not compare the equation itself. In the
report, each mark is followed by its equation's picture, small; click it to
see it full size, and again to make it small.

**Numbering.** An equation printed with a number is known by that number.
One printed without a number is known by where it is: `p22@233` is on page
22, its top 233 points (about 8 cm) down the page. One in the XML that is
not found in the PDF is known by the number before it: `A12+1` is the first
after A12.

A number read from the PDF that is out of order with the rest is not used,
and a gap in the numbers is noted, not filled. Where the tool has a number
wrong, give the printed one (or `null` for none) in
`derivations/equation_numbers.yaml`, by the equation's place key. A key a
few points off still matches the nearest equation:

```yaml
p26@412: A14
p26@530: null
```

**Checking typed-in equations.** To check equations used in a derivation,
type them in LaTeX in `derivations/equations.yaml`, by number or place key,
and run `miragold equations`:

```yaml
"3": '\frac{dx}{dt} = -\lambda x'
A12:
  latex: 'p(x \mid \theta) = \mathcal{N}(\mu, \sigma^2)'
  note: typed from page 21; the printed subscript is unclear
p22@233: 'y = a + b'
```

It writes `work/equations.html`, which opens in a browser without a
connection. Each equation's picture as printed sits beside your version
drawn as maths, so a slip in the typing can be told from a slip in the
paper. The page lists typed keys that match no equation, and LaTeX it could
not draw. The command also applies `equation_numbers.yaml` to
`equations.json`; the marks in the paragraphs change at the next
`miragold extract --replace`.

## Practical advice

- Read the authors' documentation before running their code, and run it
  the way it says ([0013](decisions/0013-authors-documentation.md)).
- Expect the authors' code not to run as received. It often calls helper
  functions or toolboxes it does not include, hard-codes the authors'
  paths, or needs more memory than you have. Record each problem in
  `audit.yaml`, prefer the authors' own published helpers over stand-ins,
  and check that a stand-in gives identical output where it can be
  compared.
- Never drop or alter data quietly to make code run. Report what was
  excluded and why.
- Ask the assistant to report a surprising result plainly, not to adjust
  the analysis until it matches the paper.
- Keep notes on open questions in `notes/`, and a `README.md` in the
  workspace saying what is there and how to rebuild it.
- Keep the workspace out of any public repository: it holds the paper, the
  data, and the audit's findings.

## Feedback

Each `miragold audit`, `handoff`, `import`, and `extract` adds to the
audit's one feedback report, `work/feedback/report.md`. It records the
tool's version, the steps run and how each ended, and the kinds of problems
found in assistants' answers. Its summary at the top says this in plain
sentences, and whether the report is worth sending.

The report holds no text, values, or file names from your materials, and
the tool never sends it. If you, or an assistant for you, add words under
*In your words*, describe what happened without quoting the paper, code,
or data.

`miragold feedback` shows where the report is and how to send it, if you
choose to; `--include <file>` adds a file you want the developers to see,
marked as audit material. How the developers read reports is in
[feedback.md](feedback.md).

## The workspace

Every audit has its own folder, outside this repository. The tool finds
everything in it by these fixed paths:

| Path | Holds |
|---|---|
| `audit.yaml` | The manifest: the materials, their versions and checksums, the gaps, and the settings |
| `materials/` | The paper, code, and data, as received; never edited. Claim graphs of the paper, if any, in `materials/mira/` |
| `work/materials/files.md` | Every file in `materials/`, what each data file holds, and what the code reads (step 1; written at every run of the guide) |
| `work/extract/` | The paper's text, outline, paragraphs, and equations (step 2) |
| `work/<step>/` | For each assistant step (steps 3 to 6, and the report's header in step 7): the handoffs, the accepted answers, every reply (`replies/`, unless you saved them as files yourself), and a coding assistant's replies still to check (`inbox/`) |
| `work/<step>/instructions.md` | For a coding assistant, the step's instructions. `work/trace/` also holds what every trace task shares: the Methods (`methods.md`), a map of the code (`code.md`), and each notebook's code cells (`notebooks/`). `work/derive/docs.md` holds the notes on the authors' documentation |
| `work/checks.json` | The results of the latest `miragold check` |
| `work/crosscheck/findings.json` | Values printed in more than one claim, compared (step 6); the handoff and answer that grouped them are beside it, as for every step |
| `work/mira/text.txt` | The extracted paragraphs as plain text, for making a claim graph from (from `miragold extract`) |
| `work/mira/links.json` | Each claim graph's nodes and edges, and the claims the nodes are linked to (from `miragold check`, when `materials/mira/` has a graph) |
| `work/feedback/` | The feedback report and its log |
| `derivations/` | Scripts that rerun the authors' code or recompute values (one for each task an assistant did, named for its claims, step 4); their outputs in `derivations/output/` |
| `record/` | `record.json` (written by `miragold record`, or by the audit's own `record.py`), and `coverage_exclusions.json` |
| `review/log.json` | Every review action |
| `report/` | `audit.html`, `verification.jsonld` (from `miragold export`), and the audit's own `header.html` and `footer.html` |
| `notes/` | The auditor's notes |
| `README.md` | What is in the workspace, how to rebuild it, and the generated status paragraph |

To see and undo every change made to a workspace, by you, an assistant, or
a command, you can keep it in a local git repository. Leave `materials/`
and `derivations/output/` out of it by listing them in `.git/info/exclude`:
the code's own history is then still the one miragold reads.

## Glossary

| Term | Meaning |
|---|---|
| Workspace | One audit's folder ([0001](decisions/0001-workspaces.md)) |
| Materials | The paper, code, and data as received; never modified |
| Manifest | `audit.yaml`: what each material is, where it came from, its checksum, the gaps, and the settings |
| Record | The audit's claims, observations, and findings (`record/record.json`) |
| Claim | The smallest statement that could be true or false on its own, with a single source of evidence ([0002](decisions/0002-claims.md)) |
| Facet | One checkable part of a new-result claim: quantity, population, analysis, condition, or display. Procedures are checked whole, with no facets |
| Anchor | An exact location with a verbatim quote: paper text, code lines at a commit, or a data or output value |
| Observation | What one source (Methods, Results, code, data, output) states or does, with its anchor and how it was obtained |
| Obtained | How an observation was got: *quoted* (paper), *read* (code inspected), *executed* (authors' code run), *printed* (the output the authors' notebook saved, quoted, not run), *recomputed* (the audit's own computation), or *computed* (worked out by the tool from numbers the paper prints, such as p from t) |
| Derivation | A script in `derivations/` that runs the authors' code or recomputes a value; its outputs are read back by key |
| Finding | The comparison of sources for one facet, or for a whole procedure: a status, a neutral summary, the observations compared, and the potential effect on the result |
| Status | *Consistent*, *Differs*, *Not described*, or *Not verifiable* (with a reason, and its kind: wording, not recomputed, not in the materials, or outside the materials). In the report, resting the pointer on a status says what it means |
| Basis, tolerance | How sources were compared (exact, reported precision, design vs realization, direction) and how far they may differ ([0006](decisions/0006-comparison-rules.md)) |
| Computed status | A status that follows from the stored values and tolerance, never set by hand ([0007](decisions/0007-structured-values.md)) |
| Trace state | Whether a claim is *pending*, *traced*, traced *via dependencies* (interpretations), or *deferred* (rests on a citation) |
| Coverage | The check for numbers, comparison words, and named tests in the audited text that no claim covers |
| Handoff | A file to give an assistant: a step's instructions, then the material for one task |
| Review log | Every reviewer action, with its reason; the report shows the record with the log applied |
| Override | A reviewer's status for a finding, with a reason; shown beside the computed status, and stale if the finding changes |
