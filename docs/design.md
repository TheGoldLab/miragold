# miragold — design

How the tool works as it stands, including work in progress. The reasons
for settled choices are in [`decisions/`](decisions/).

## Purpose

Audit a scientific manuscript together with its code and data, to maximize:

1. **Transparency** — make explicit exactly what was done for every analysis,
   model, and reported result.
2. **Consistency** — check that what Methods describes, what Results reports,
   what the code does, and what the data contain all agree.

Readers may be the authors (before submission), lab members, colleagues,
reviewers, or editors. The output is thorough, professional, and neutral:
it says what each source states and where they differ, and leaves judgment
to the reader.

## Core concepts

### Claim

A claim is the smallest statement in the manuscript that could be true or
false on its own and that has a single source of evidence. One sentence
often holds several claims ([0002](decisions/0002-claims.md)).

| Type | Traced to |
|---|---|
| New result | Methods → code → data → generated output |
| Referenced result | Citation → cited work *(deferred, see [0005](decisions/0005-scope-and-deferrals.md))* |
| Comparison | Both of the above, plus whether the stated agreement holds |
| Interpretation | The claims it depends on |
| Procedure | Checked whole against the Methods and the code, not split into facets ([0017](decisions/0017-procedures-traced-whole.md)) |
| No stated support | Nothing — recorded as such |

New-result claims are split into **facets**: quantity, population,
analysis, condition, and display (figure or table). Each facet is traced
and compared separately. The legend of a figure a claim cites counts as
the paper's text about that claim: trace and derive may quote it, and the
record counts it as Results
([0029](decisions/0029-cited-legends-are-text.md)).

### Evidence graph

The record is one graph, defined in
[`src/miragold/schema.py`](../src/miragold/schema.py). The transparency
ledger and the consistency report are two views of it.

- **Anchors**: precise locations, each with a verbatim quote. A manuscript
  anchor gives the section, paragraph, character span, and page and line
  number if present; a code anchor, the file, line range, and commit; a
  data or output anchor, the file, field, selection, and how the audit
  derived the value.
- **Claims**: ID, type, manuscript anchor, relations, and trace state.
  Relations are to citations or to other claims: *depends on*, and
  *restates* (the claims a sentence repeats, as when a figure legend or the
  Abstract sums up Results claims). The trace state is *pending*, *traced*
  (has findings), *via dependencies* (interpretations), or *deferred*
  (rests on a citation).
- **Observations**: what one source (Methods, Results, code, output, data)
  states or does, as a neutral paraphrase with an anchor. Decompose
  produces a claim's Results observations; trace produces the rest.
- **Findings**: the comparison for one facet of one claim, or for a named
  part of it when a source covers only part. Each has a status, a
  one-sentence neutral summary, the observations compared, the potential
  effect on the reported result (including *none observed*), and, where
  needed, the silent sources or why it could not be verified.
- **Cross-claim findings**: one thing the manuscript prints in two or more
  claims. Each holds the values as printed with their anchors, the rules
  that proposed the group, the assistant's reason for joining them, and
  whether they agree (*consistent* or *differs*, no other status). The tool
  works them out from the record and the crosscheck answer, and keeps them
  apart from findings, which belong to one claim
  ([0016](decisions/0016-cross-claim-checks.md)).

### Status vocabulary

| Status | Meaning |
|---|---|
| Consistent | All available sources agree |
| Differs | Two or more sources state different things |
| Not described | The code/data do something the manuscript does not state (or vice versa) |
| Not verifiable | Could not be checked. The reason is always given, with its kind: *wording* (no threshold; the reader judges), *not recomputed* (the audit could have, but did not), *not in the materials* (data or code not shared), or *outside the materials* (no data could show it) ([0032](decisions/0032-kinds-of-not-verifiable.md)) |

*Consistent* and *Differs* always state how the sources were compared
(exact, reported precision, design vs realization, or direction) and the
tolerance applied. Design statements are checked per subject
([0006](decisions/0006-comparison-rules.md)).

Statuses of numeric comparisons are computed, never set by hand
([0007](decisions/0007-structured-values.md)). The values and tolerance
are stored as data, and the status follows from them. A comparison may
reverse the observed sign where the sources use opposite sign conventions.
A reviewer who disagrees with a computed status records an override from
the report. The override is kept in `review/`, shown beside the computed
status, and marked stale if the values change.

Each observation states how it was obtained:

- *quoted* from the paper;
- *read* from the code;
- *executed*: the authors' code was run;
- *printed* in a notebook's saved output, and not run
  ([0033](decisions/0033-printed-notebook-output.md));
- *recomputed* by the audit;
- *computed* by the tool from printed values, such as p from a printed t.
  A computed value is compared with the text it was worked out from.

Observed values are exact, except a bound a notebook printed (`p < 0.001`).
Such a bound agrees with a stated inequality when it is at least as strict,
and is compared with nothing else.

## Verification

`miragold.verify` checks a record against the materials, independently of
how the record was built:

- manuscript quotes against the PDF text layer and their stated page;
- code quotes against git at the anchor's commit;
- printed-output quotes against the notebook cell's saved output at that
  commit;
- data anchors against the manifest's checksums;
- derived values, read back by key from their derivation's output
  (`miragold.values`). An output whose script or inputs have changed since
  it was written is reported as stale.

Every value must appear in the quote the reader sees. The one exception is
a test setting stated in fixed words, which is a reading of the code
(`paired` for a paired t-test call; `miragold.stats.READINGS`). A
statement about data may cite only numbers its quote shows, unless it is a
derived value's statement, which says how the value was computed. The
schema itself checks each status against its rule (0007).

`miragold.coverage` looks for what the record leaves out. Every number,
comparison word, and named statistical test in the audited text must lie
inside a claim, inside a manuscript quote used as evidence, or inside an
exclusion that gives its reason (often that the text restates claims it
names). The segment step's left-out items are exclusions, and an audit can
add its own in `record/coverage_exclusions.json`. Uncovered items are
reported by sentence.

Some text is not an item: references to figures, tables, and other parts
of the paper; citations; labels ("cohort 3"); and list markers ("1)").
Numbered times ("session 10") are items, since the data can show them.
The check cannot see claims stated without such words, such as an
interpretation in plain prose, or paragraphs that were never extracted.

## Review

### The review page

`miragold review` serves the report on this computer (`miragold.server`)
and adds review actions. Each claim card has two buttons
([0023](decisions/0023-two-buttons-per-claim.md)): *Edit claim*, beside
*Show in text*, and *Review claim*, at the head of the card's Review
section ([0024](decisions/0024-review-section-and-whole-paper.md)).

- **Review claim** acts on the findings selected: Confirm, Override,
  Remove, or (one finding) Edit trace, with one optional reason. It can
  also add a finding. An optional Respond is saved with it, but only if
  changed: the box holds the response in force.
- **Edit claim** acts on the claim: Confirm, Edit, Split, Merge, or Remove.
- **Cross-claim findings** have Confirm and Override.
- **Add claim** works from text selected in a manuscript paragraph.

Each note in a card's Review section has an Edit button that opens Review
claim filled in with it. A reviewer's note on a cross-claim finding has
one too.

Each form is built when its button is first clicked, and checks its own
fields. A form's entries are sent together. The server checks each against
the reviewed record with the earlier ones applied, and saves them only if
each one passes.

Quotes for Edit, Split, and Add come from a selection. The server takes the
quote from the extracted paragraph, and refuses a selection that does not
match it. New evidence for a finding is a selected manuscript passage or
lines of code, read from the local copy at the record's commit. Evidence
from data or outputs, and numeric comparisons, name a derivation, so they
are added in the record, not on the page.

### The review log

Every review action is an entry in one log, `review/log.json`
(`miragold.review`). An entry holds the operation, its target, the
reviewer, the date, an optional reason, and a fingerprint of the target as
the reviewer saw it:

- for a claim: its type, quote, and what it cites or rests on;
- for a finding: its status, comparisons, and evidence;
- for a cross-claim finding: its status and values.

The operations are those of
[0010](decisions/0010-provenance-and-review.md): Confirm, Edit, Remove,
Split, Merge, Add, and Respond on claims; Confirm, Edit trace, Add, Remove,
and Override on findings. Each entry is checked for the payload its
operation takes: a Split's parts get IDs that start with the original's,
and an Add carries the new item. A Respond's reason is its note, so it is
required.

### The reviewed record

`review.apply` gives the reviewed record: the draft with the log's entries
applied in order, each checked against its target as it stands after the
earlier ones.

- An entry whose target has changed is stale and not applied, unless a
  later Confirm, Override, or Respond on the same target replaced it.
- An entry whose target is no longer in the record is counted apart, not
  dropped.
- An entry that would leave the record invalid, or reuse a retired ID, is
  refused with the reason.
- Edit, Split, and Merge reset the claims they touch to pending and drop
  their findings. Claims that depended on a split or merged claim are
  pointed at what replaced it.

Confirms and overrides of findings are read through `review.current`. The
latest for each finding is in force unless its fingerprint no longer
matches; the finding is then shown as needing re-review. An Override to the
status the finding now has anyway is moot, and stays in force.

Responses are read through `review.responses`, the latest for each claim.
A Respond is a note on a claim: it changes nothing in the record and does
not count as reviewing it ([0022](decisions/0022-card-rows-and-responses.md)).

Cross-claim findings are worked out from the reviewed record, not stored
in it, so `review.apply` leaves their entries out. `review.current_cross`
gives the latest Confirm or Override of each, stale in the same way.

Planned (0010): claims reviewed before tracing (a pipeline stage order, not
yet enforced).

### Who drafted what, and where the audit stands

Every record names who drafted it (`AuditRecord.drafted_by`): a person, or
a model with its ID and stage, and the date. A claim, observation, finding,
or derivation names its own drafter only when it differs (schema version
5, [0010](decisions/0010-provenance-and-review.md)). Schema version 6 adds
the kind of reason to each *not verifiable* finding
([0032](decisions/0032-kinds-of-not-verifiable.md)).

Each audit carries a generated paragraph on where it stands
(`miragold.status`). It gives:

- who drafted the claims and the findings, each drafter by name, with how
  many;
- the mechanical results;
- how many claims and findings review has covered (an item counts once it
  has a review action whose fingerprint still matches);
- the independent annotation and the authors' response, if any;
- the next step.

`miragold check` checks the reviewed record (0010 rule 6) and saves its
results to `work/checks.json`, with the digest of the record it checked.
If the record has changed since, the paragraph says the checks were not
run on this version. The report puts the paragraph in its About tab and
between markers in the workspace README.

## Report organization

The report (`miragold report`, `miragold.report`) shows the reviewed record
(`review.apply`) in three columns
([0019](decisions/0019-report-layout.md)):

1. **Sections**: the paper's major sections, named and ordered as in the
   PDF outline (`miragold.sections`).
2. **Text**: the whole paper as one text, with subsections as headings and
   paragraphs outside the audited sections greyed. The front matter (title,
   authors) comes first. Figure legends and panel text go with the
   subsection that cites the figure most often, and figure supplements
   follow their main figure.
3. **Tabs**:
   - *About*: header, counts, outcomes by section, status, coverage, gaps,
     and footer.
   - *Claims*: the cards in reading order, under their section's name:
     claims, passages not counted as claims, and groups of values across
     claims, each after its first claim
     ([0030](decisions/0030-whole-paper-into-claims.md)).
   - *Claim graph*: a tree drawn from the graph's own edges, under a key to
     its node letters. It opens two levels deep, and each branch folds.

Python writes all the content. The page's script only arranges and filters
it, using a small JSON block (each claim's quote, type, and outcome; each
node's text, paragraphs, and claims), so the page shows everything without
the script. For the script, the report marks claims (`data-claim-id`),
findings (`data-finding-id`), and paragraph text (`data-section`,
`data-paragraph`, with claim labels inside marked `data-not-text`).

A PDF without an outline falls back to standard headings, found as lines of
their own in the text: Abstract, Introduction, Results, Discussion,
Methods, Appendices, and Other for back matter, each with its common
variants ("Materials and Methods", "Experimental Procedures", "STAR
Methods", ...). Its subsections are the ones the extracted paragraphs are
anchored in, in reading order.

## Audit workspaces

The tool (this repository) and the audits are separate. Each audit lives in
a workspace at a location the user chooses
([0001](decisions/0001-workspaces.md)).

```
<workspace>/
  audit.yaml      # manifest: roles → paths, versions, hashes, gaps, settings
  materials/      # as received, never modified
  work/           # the tool's step outputs and check results (machine-facing)
  derivations/    # the audit's own computations and their outputs (0007)
  record/         # record.py builds record.json; coverage_exclusions.json
  review/         # the review log (log.json)
  report/         # audit.html, and the audit's own header.html and footer.html
  notes/          # the auditor's notes: open questions, decisions
```

Every path is fixed, so commands need no options to find their inputs.

The manifest holds the audit's settings. Its scope (`settings: scope`,
patterns matched at the start of a paragraph's section) says which sections
are audited; segment, the report, and the coverage check all use it. Its
gaps (what could not be run or checked from the materials, and the claims
each affects) head the report. The check makes sure each claim a gap names
is in the record, and points out names a gap gives that are in the
materials after all ([guide](guide.md#1-collect-materials)).

Materials are never reorganized. The manifest maps whatever structure they
arrive in onto roles (manuscript, supplement, code, data, figures) and
records what is absent. For now the manifest is written by hand. Planned:
an inventory stage drafts it, including a proposed script → figure/table
map, and a person confirms it.

`derivations/` holds the audit's own work: scripts that run the authors'
code or recompute values independently, the values they write (read back
by `miragold.values`), and any stand-ins for toolbox functions the audit's
computer lacks, each named in the manifest's gaps.

Equations typed in for a derivation are kept, in LaTeX, in
`derivations/equations.yaml`, so `miragold equations` can show each beside
its picture as printed. They are keyed by the printed number, never
renumbered. The auditor's corrections to numbers the tool misread are in
`derivations/equation_numbers.yaml` (`miragold.numbering`).

## Pipeline

| Stage | Guide | Does | How | Modules |
|---|---|---|---|---|
| materials | 1 | materials → every file, what each data file holds, and what the code reads | listed at every guided run, in `work/materials/files.md` ([0014](decisions/0014-list-the-materials.md)); a pickle is opened, in a separate process, only once the user agrees ([0021](decisions/0021-pickles-approved-once.md)) | `materials` |
| extract | 2 | manuscript → paragraphs with anchors, the PDF's text layer, display equations, an index of the code | paragraphs from the publisher's XML, the authors' Word file, or, as a last resort, the PDF's printed lines; tables kept as Excel files ([0035](decisions/0035-tables-from-excel-files.md)); equations ([0026](decisions/0026-display-equations.md)). Each build of the record finds every quote again, so extracting again after later steps is safe | `extract`, `jats`, `docx`, `tables`, `locate`, `pdflines`, `pdfparagraphs`, `grobid`, `pdftext`, `equations`, `codeindex` |
| layout | 2 | paragraphs read from the PDF → doubtful breaks decided, fixes named from a fixed list | optional, before segment has an answer; the answer names paragraphs and sentences, never text; the tool makes the fixes ([0034](decisions/0034-paragraphs-looked-over.md)) | `layout` |
| docs | 3 | the authors' documentation → what each file says about running the code | done before segment; its notes go to the assistant writing derive's scripts | `docs` |
| segment | 3 | text → claims, each with its type | the type is given in the same pass (no separate classify stage) | `segment` |
| decompose | 3 | new-result claim → facets | values read as printed; each reported test copied part by part, and its p, N, and effect size worked out by the tool ([0015](decisions/0015-statistical-tests.md)) | `decompose`, `stats` |
| trace | 3 | facets, and procedures whole → Methods statements → code → data/outputs | the assistant reads the local copy, browses the public repository at the manifest's commit, or reads an index of the code; claims batched by figure or table; every citation checked against the local copy; a citation or test setting that rests on silence is searched for again ([0031](decisions/0031-silence-rests-on-a-search.md)); tests' settings and assumption checks compared ([0015](decisions/0015-statistical-tests.md)) | `trace`, `codeindex`, `stats` |
| derive | 4 | facets → recomputed values | one script for up to ten claims; the tool checks it, runs it (once the user agrees, if the checks flag it; [0021](decisions/0021-pickles-approved-once.md)), and builds observations from what it saved; for each test, N, unit, and p compared with the text ([0015](decisions/0015-statistical-tests.md)) | `derive`, `values`, `matlab`, `stats` |
| compare | 5 | sources → status per link | the assistant names the observations and comparisons for each facet, or for a procedure as a whole ([0017](decisions/0017-procedures-traced-whole.md)); statuses are computed from them; `miragold record` builds the record | `compare`, `schema` |
| crosscheck | 6 | record → values printed in more than one claim, compared with each other | rules R1–R3 propose groups; the assistant confirms, splits, or adds them (R4); the tool compares within each group in `miragold check` ([0016](decisions/0016-cross-claim-checks.md)) | `crosscheck` |
| header | 7 | manifest and first page → the report's header | plain-text answer, checked; skipped once `report/header.html` exists ([0027](decisions/0027-report-header-step.md)) | `header` |
| verify | 6 | record → checks of every quote, value, and status against the materials | `miragold check` | `check`, `verify`, `values`, `coverage` |
| report | 7 | evidence graph → human-readable report | `miragold report`, the review page (`miragold review`), one claim or the list of claims as text (`miragold show`) | `report`, `server`, `review`, `show` |

*Guide* is the section of the [user guide](guide.md) that describes the
stage. The guided command runs the stages in the table's order, so verify
(guide section 6) runs after header, just before the report.

The stages an assistant does, from layout to header, share one interface
(`steps.STEPS`; see [The code](development.md#the-code)). These stages use
a language model: layout, docs, segment, decompose, trace, derive (writing
the scripts), compare, crosscheck, and header. The others never do. A
model's output passes the same checks as a hand-built record before it is
accepted ([0009](decisions/0009-language-models.md)).

### Handing tasks to an assistant

The instructions for each step that needs judgment are part of the package
(`miragold/instructions/`), versioned, and given to whichever assistant
does the step. One guided command takes the user through every step
([0011](decisions/0011-guided-audit.md)). A task reaches the assistant in
one of three ways (`guide`, `clipboard`, `api`):

- for a chat, on the clipboard (or as files);
- for a coding assistant, as files, with an inbox it writes its replies to;
- only if the user confirms the cost, through the API.

### Keeping AI use small

An assistant's cost is mostly what it reads, so each kind gets only what
it needs ([0020](decisions/0020-ai-use-kept-small.md)). An instructions
file can mark a part as for a pasted task only, or for a coding assistant
only (`instructions.load`).

- **A pasted task** carries its step's instructions, then any material
  every task of the step shares (trace's Methods), then the task itself
  (`handoffs.render`). In API mode the shared opening is sent as the system
  prompt and cached, and so is the conversation, so later tasks and
  corrections read them from the cache (`api.Conversation`).
- **A coding assistant** (`handoffs.reads_files`, the guide's `files`
  mode) gets each step's instructions once, in
  `work/<step>/instructions.md`, and each task file names that file
  (`handoffs.write_handoffs`). Trace also writes the Methods, the map of
  the code, and the notebooks' code cells once, and its instructions say to
  read only the parts each claim needs.

Within one task, nothing is shown twice. In derive and compare, code
lines, saved output, or (in derive) Methods sentences cited for several
claims or facets are shown the first time only; later citations point back
to it (`handoffs.Shown`). In compare, an item that bears on several facets
or claims keeps one label (`compare.claim_tasks`), and manuscript places
are given as paragraph labels, listed once at the top.

### From answers to the record

Each stage writes its accepted answers to `work/<stage>/`, so stages can be
run, evaluated, and replaced independently. `miragold record`
(`compare.write_record`) builds the record from those answers. An audit can
instead build it with its own script, `record/record.py`, either from the
same answers (`segment.record_claims`, `decompose.results_observations`,
`trace.trace_observations`, `derive.derived_observations`) or by hand.

The example audit's record is built by its own script. The stages are
developed and tested against real audits kept outside the repository,
built both ways.

## Output

Human readability is a hard requirement
([0003](decisions/0003-readable-output.md),
[0004](decisions/0004-neutral-language.md)).

- The manuscript itself is the backbone: every claim is marked in place
  with a stable ID, and selecting it opens its claim card.
- Every claim gets a card, not only those with differences; the complete
  ledger is the transparency output.
- Claim cards use a fixed template
  ([0022](decisions/0022-card-rows-and-responses.md)):
  - the quoted claim and its type;
  - the tests it reports, when there are several, numbered as its findings
    name them;
  - a facet × source table (Methods / Results / Code / Data), with a review
    mark on each row and each row opening to its findings, each with quoted
    evidence and its location;
  - a Review section with the response and the reviews, in the order made
    ([0024](decisions/0024-review-section-and-whole-paper.md)).
- The report is layered: summary → claim cards → raw evidence. Consistent
  claims are shown but collapsed.
- No finding exists without a manuscript anchor and quoted evidence from
  each source involved.

## MIRA claim graphs

miragold reads MIRA claim graphs and writes what it finds for tools that
read them ([0018](decisions/0018-mira-claim-graphs.md)). The two stay
separate: a graph maps the argument, and a record checks the text.

**Export.** `miragold.mira` writes the reviewed record as Verification
records in JSON-LD, one for each claim with findings. The terms come from
one table, `mira_terms.jsonld`, which is the export's JSON-LD context.
Claims are named `urn:miragold:<audit>:<claim>` from the manifest's
`audit: id:`, and the paper by its DOI link from `audit: doi:`.

**Links.** `miragold.graph` links a claim graph kept in `materials/mira/`
to the claims. It finds each node's quotes in the paragraphs, and links a
node and a claim where their quotes share at least 10 characters of a
paragraph, compared after folding case, spacing, quote marks, and dashes.
The links go to `work/mira/links.json`, the report's Claim graph tab, and
the export.

**Edges.** The graph's edges are read too (a list under `edges`, or MIRA's
relations given on the nodes) and draw the tab's tree. They are kept apart
from `depends_on`: they record the graph maker's reading of the argument,
not what a claim rests on.

## Known limits

Found in the example audits while refining the segmentation rules (0002):

- *Notation.* Symbols such as subscripted signal names and Greek statistics
  differ between the XML and the PDF text layer, so quotes are often
  trimmed to their non-math span. Either quotes may leave out a claim's
  symbolic subject, or quote matching needs a mode for math.
- *Support outside the paper.* A claim can rest only on material in the
  published peer-review record (a "Reviewer Figure"). The schema has no
  source for it.
- *Wrong cross-references.* A sentence can cite the wrong table or figure
  for values that are correct where they are printed. A finding needs two
  sources, and this has only the manuscript, so for now it is stated in the
  summary of the finding that checks the values. It may later become a
  cross-claim check (0016).

## Future work

- Exports alongside the HTML report (CSV, Markdown).
- How reviewer decisions in `review/` carry across manuscript revisions.
