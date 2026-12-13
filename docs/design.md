# miragold — design

This file describes the current overall design, including work in progress. Settled choices and their reasons are recorded in [`decisions/`](decisions/).

## Purpose

Audit a scientific manuscript together with its code and data, to maximize:

1. **Transparency** — make explicit exactly what was done for every analysis,
   model, and reported result.
2. **Consistency** — check that what Methods describes, what Results reports,
   what the code does, and what the data contain all agree.

Readers may be authors (pre-submission), lab members, colleagues, or reviewers/editors. The output is written to be thorough, professional, and neutral. It describes what each source says and where they differ, and leaves judgment to the reader.

## Core concepts

### Claim

The smallest statement in the manuscript that could be true or false on its
own and that has a single evidentiary source. One sentence often contains
several claims. See [0002](decisions/0002-claims.md).

Claim types:

| Type | Traced to |
|---|---|
| New result | Methods → code → data → generated output |
| Referenced result | Citation → cited work *(deferred, see [0005](decisions/0005-scope-and-deferrals.md))* |
| Comparison | Both of the above, plus whether the stated agreement holds |
| Interpretation | The claims it depends on |
| Procedure | Checked whole against the Methods and the code, not split into facets ([0017](decisions/0017-procedures-traced-whole.md)) |
| No stated support | Nothing — recorded as such |

New-result claims are decomposed from the start into **facets**: quantity,
population, analysis, condition, and display (figure/table). Each facet is
traced and compared separately. The legend of a figure a claim cites is
part of the paper's text about that claim: trace and derive may quote it,
and the record counts it as Results
([0029](decisions/0029-cited-legends-are-text.md)).

### Evidence graph

Defined in [`src/miragold/schema.py`](../src/miragold/schema.py).

- **Anchors** — precise locations, each carrying a verbatim quote: manuscript
  (section, paragraph, character span, page and line number if present), code
  (file, line range, commit), data or generated output (file, field,
  selection, and how the audit derived the value).
- **Claims** — ID, type, manuscript anchor, relations to other claims
  (*depends on*; *restates*, the claims a sentence repeats, such as the
  Results claims a figure legend or the Abstract sums up) or to
  citations, and an explicit trace state:
  *pending*, *traced* (has findings), *via dependencies* (interpretations),
  or *deferred* (citation-based).
- **Observations** — what one source (Methods, Results, code, output, data)
  states or does, as a neutral paraphrase plus an anchor. Decomposing a claim
  into facets produces its Results observations; tracing produces the rest.
- **Findings** — for one facet of one claim (or a named part of it, when a
  source covers only part): a status, a one-sentence neutral summary, the
  observations compared, the potential effect on the reported result
  (including *none observed*), and (where needed) the silent sources or the
  reason it could not be verified.
- **Cross-claim findings** — for one thing the manuscript prints in two or
  more claims: the values as printed, each with its anchor, the rules that
  proposed them, the assistant's reason for joining them, and whether they
  agree (consistent or differs only). Kept apart from findings, which
  belong to one claim, and worked out by the tool from the record and the
  cross-check answer ([0016](decisions/0016-cross-claim-checks.md)).

The transparency ledger and the consistency report are two views of this one
graph.

### Status vocabulary

| Status | Meaning |
|---|---|
| Consistent | All available sources agree |
| Differs | Two or more sources state different things |
| Not described | The code/data do something the manuscript does not state (or vice versa) |
| Not verifiable | Could not be checked; the reason is always given, with its kind: *wording* (no threshold; the reader judges), *not recomputed* (the audit could have, but did not), *not in the materials* (data or code not shared), or *outside the materials* (no data could show it) ([0032](decisions/0032-kinds-of-not-verifiable.md)) |

*Consistent* and *Differs* always state how the sources were compared (exact,
reported precision, design vs realization, or direction) and the tolerance
applied. Design statements are checked per subject. See
[0006](decisions/0006-comparison-rules.md).

For numeric comparisons the values and tolerance are stored as data, and the
status is computed from them, never set by hand; a comparison may reverse
the observed sign where the sources use opposite sign conventions. Each observation states how
it was obtained (*quoted*, *read*, *executed*, *printed* in a notebook's
saved output and not run ([0033](decisions/0033-printed-notebook-output.md)),
*recomputed*, or *computed* from printed values, such as p from a printed t;
a computed value is compared with the text it was worked out from). Observed
values are exact, except a bound a notebook printed (`p < 0.001`): it agrees
with a stated inequality when it is at least as strict, and is compared
with nothing else. Reviewers who
disagree with a computed status record an override from the report. The
override is kept in `review/`, shown beside the computed status, and marked
stale if the values change. See [0007](decisions/0007-structured-values.md).

## Verification

`miragold.verify` checks a record against the materials independently of
how the record was built. Manuscript quotes are checked against the PDF text
layer and their stated page, code quotes against git at the anchor's commit,
printed-output quotes against the notebook cell's saved output at that commit,
and data anchors against the manifest's checksums. Values the audit derived
are read back by key from their derivation's output (`miragold.values`).
An output whose script or inputs have changed since it was written is
reported as stale. Every value must appear in the quote the reader sees,
except a test setting stated in fixed words, which is a reading of the code
(`paired` for a paired t-test call; `miragold.stats.READINGS`), and a statement about data may cite only numbers its quote shows (a
derived value's statement, which says how it was computed, is exempt).
Statuses are checked against their rule by the schema itself (0007).

`miragold.coverage` looks for what the record leaves out. Every number,
comparison word, and named statistical test in the audited text must lie
inside a claim, inside a manuscript quote used as evidence, or inside an
exclusion that gives its reason (often that the text restates other
claims, which it names). The segment step's left-out items are exclusions,
and an audit can add its own in `record/coverage_exclusions.json`.
References to figures, tables, and other parts of the paper, citations,
labels ("cohort 3"), and list markers ("1)") are not items; numbered
times ("session 10") are, since the data can show them. Uncovered items are reported by sentence. The check
cannot see claims stated without such words, such as an interpretation in
plain prose, or paragraphs that were never extracted.

## Review

`miragold review` serves the report locally (`miragold.server`) with two
buttons per claim ([0023](decisions/0023-two-buttons-per-claim.md)), Edit
claim beside Show in text and Review claim heading the card's Review
section ([0024](decisions/0024-review-section-and-whole-paper.md)):
Review claim gives the findings selected one Confirm, Override, Remove, or
(one finding) Edit trace, with one optional reason and one entry each, or adds a
finding, and saves an optional Respond with it (only if changed: the box
holds the response in force); each note in the Review section has an Edit
button that opens Review claim filled in with it; Edit claim gives Confirm,
Edit, Split, Merge, or Remove on the claim. Cross-claim findings have
Confirm and Override, and the reviewer's note on one has an Edit button
that opens that form filled in with it. Add claim works from a text selection in a
manuscript paragraph. Each form is built when its button is first clicked,
and checks its own fields. A form's entries are sent together; the server
checks each against the reviewed record with the ones before it applied,
and saves them only if each one can be. Selections give the quotes for Edit, Split, and Add; the server
takes the quote from the extracted paragraph and refuses a selection that
does not match it. New evidence for a finding is a selected manuscript
passage or lines of code, read from the local copy at the record's commit;
evidence from data or outputs, and numeric comparisons, name a derivation,
so they are added in the record. Every review action is an entry in one
log, `review/log.json` (`miragold.review`): the operation, its target,
reviewer, date, an optional reason (a Respond's is its note, so it is
required), and a fingerprint of the target as the
reviewer saw it (for a claim: type, quote, and what it cites or rests on;
for a finding: status, comparisons, and evidence; for a cross-claim
finding: status and values). The operations are those
of [0010](decisions/0010-provenance-and-review.md): Confirm, Edit, Remove,
Split, Merge, Add, and Respond on claims; Confirm, Edit trace, Add,
Remove, Override on findings. Each entry is checked for the payload its operation takes (a
Split's parts get IDs that start with the original's, an Add carries the new
item). `review.apply` gives the reviewed record: the draft with the log's
entries applied in order, each checked against its target as it stands
after the ones before. An entry whose target has changed is stale and not
applied, unless a later Confirm, Override, or Respond on the same target
replaced it; an entry whose target is gone is counted apart. One that would leave the record invalid, or reuse a retired ID,
is refused with the reason. Edit, Split, and Merge reset the claims they
touch to pending and drop their findings; claims that depended on a split
or merged claim are pointed at what replaced it. Confirms and overrides
of findings are read through `review.current`: the latest per finding is
in force unless its fingerprint no longer matches, in which case it is
shown as needing re-review; an Override that gives the status the finding
now has anyway is moot and stays in force. A Respond is a note on a claim (its reason is
the note), read through `review.responses`, latest per claim; it changes
nothing in the record and does not count as reviewing it
([0022](decisions/0022-card-rows-and-responses.md)). Entries on items no
longer in the record are counted, not dropped. Cross-claim findings are worked out from the
reviewed record, not stored in it, so their entries are left out of
`review.apply`; `review.current_cross` gives the latest Confirm or
Override of each, stale in the same way.

Every record names who drafted it (`AuditRecord.drafted_by`: a person, or a
model with its ID and stage, and the date); a claim, observation, finding,
or derivation names its own drafter only when it differs (schema version 5,
[0010](decisions/0010-provenance-and-review.md)). Schema version 6 adds the
kind of reason to each *not verifiable* finding
([0032](decisions/0032-kinds-of-not-verifiable.md)).

Each audit carries a generated paragraph on where it stands
(`miragold.status`): who drafted the claims and the findings (each
drafter by name, with how many), the mechanical results, how many
claims and findings review has covered (an item counts once it has a
review action whose fingerprint still matches), the independent annotation
and authors' response if any, and the next step. `miragold check` saves
its results to `work/checks.json` with the digest of the record it
checked; if the record has changed since, the paragraph says the checks
were not run on this version. The checks are of the reviewed record (the
draft with the review log applied, 0010 rule 6). The report puts the
paragraph in its About tab and between markers in the workspace README.

The report (`miragold.report`) shows the reviewed record (`review.apply`), and marks claims
(`data-claim-id`), findings (`data-finding-id`), and paragraph text
(`data-section`, `data-paragraph`, with claim labels inside marked
`data-not-text`) for the page's script.

Planned (0010): claims reviewed before tracing (a pipeline stage order, not
yet enforced).

## Report organization

The report (`miragold report`, `miragold.report`) is three columns
([0019](decisions/0019-report-layout.md)): the paper's major sections,
named and ordered as in the PDF outline (`miragold.sections`); the whole
paper as one text, subsections as headings, with paragraphs outside the
audited sections greyed; and a pane of tabs: About (header, counts,
outcomes by section, status, coverage, gaps, footer), Claims (the cards,
in reading order under their section's name: claims, passages not counted
as claims, and groups of values across claims after their first claim,
[0030](decisions/0030-whole-paper-into-claims.md)), and Claim graph (a
tree from the graph's own edges, under a key to its node letters; it
opens two levels deep, and each branch folds). Figure legends and panel text
go with the subsection that cites the figure most often; the front matter
(title, authors) comes first, before every section. Python writes all
the content; the page's script only arranges and filters it, using a small
JSON block (each claim's quote, type, and outcome; each node's text,
paragraphs, and claims), so the page shows everything without it. A PDF without an outline falls
back to standard headings (Abstract, Introduction, Results, Discussion,
Methods, Appendices, and Other for back matter), each with its common
variants ("Materials and Methods", "Experimental Procedures", "STAR
Methods", ...), found as lines of their own in the text; its subsections
are the ones the extracted paragraphs are anchored in, in reading order.
Figure supplements follow their main figure.

## Audit workspaces

The tool (this repository) and the audits are separate. Each audit lives in a
workspace at a location the user chooses. See [0001](decisions/0001-workspaces.md).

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
The manifest says which sections are audited (`settings: scope`, patterns
matched at the start of a paragraph's section), and segment, the report,
and the coverage check all use it.
Its gaps (what could not be run or checked from the materials, and the
claims each affects) head the report; the check makes sure each claim
named is in the record, and points out names a gap gives that are in the
materials after all ([guide](guide.md#1-collect-materials)).

`derivations/` holds scripts that run the authors' code or recompute values
independently, the values they write (read back by `miragold.values`), and
any stand-ins for toolbox functions the audit environment lacks. Each
stand-in is named in the manifest's gaps. Equations typed in for a
derivation are kept, in LaTeX, in `derivations/equations.yaml`, so
`miragold equations` can show each beside its picture as printed. They
are keyed by the number printed, never renumbered; the auditor's
corrections to numbers the tool misread are in
`derivations/equation_numbers.yaml` (`miragold.numbering`).

Materials are never reorganized. The manifest maps whatever structure they
arrive in onto roles (manuscript, supplement, code, data, figures), and
records what is absent. Planned: an inventory stage drafts the manifest —
including a proposed script → figure/table map — and a human confirms it;
for now the manifest is written by hand.

## Pipeline

| Stage | Guide | Does | Built |
|---|---|---|---|
| materials | 1 | materials → every file, what each data file holds, and what the code reads | the list, `work/materials/files.md`, written at every guided run (`materials`, [0014](decisions/0014-list-the-materials.md)); a pickle is opened, in a separate process, only once the user agrees ([0021](decisions/0021-pickles-approved-once.md)) |
| extract | 2 | manuscript → structured text with anchors; code and data indexed | `miragold extract` (`extract`): paragraphs from the publisher's XML (`jats`) or the authors' Word file (`docx`), with tables kept as Excel files added as typed-in text (`tables`, [0035](decisions/0035-tables-from-excel-files.md)), each sentence found in the PDF for its page, with characters either leaves out put in from the PDF (`locate`); or a best guess from the PDF's printed lines (`pdflines`, `pdfparagraphs`), its spaces inside words and its hyphens at lines' ends decided from the paper's own words (`pdfparagraphs.Words`) (the tool's own, or GROBID's if a server is named); the text layer quotes are checked against (`pdftext`); display equations (`equations`, [0026](decisions/0026-display-equations.md)); code indexed for trace (`codeindex`). Each build of the record finds every quote again in the paragraphs as now extracted, so extracting again after later steps is safe (`Paragraph.locate`) |
| layout | 2 | paragraphs read from the PDF → doubtful breaks decided, and fixes named from a fixed list (split, join, legend, heading, not_heading, section, clutter, missing) | optional, offered only for paragraphs read from the PDF and before segment has an answer; the reference list is left out; the answer names paragraphs and sentences, never text; the tool checks and makes the fixes, removes clutter only where it is short and printed on other pages, and lists the rest for the user (`layout`, [0034](decisions/0034-paragraphs-looked-over.md)) |
| docs | 3 | the authors' documentation → what each file says about running the code | listing, handoff, and check (`docs`); the guided command does it before segment, and derive hands its notes to the assistant writing scripts |
| segment | 3 | text → claims, each with its type | instructions, files to paste into an assistant, the check and import of its reply, and record claims built from accepted replies (`segment`); the type is given in the same pass (there is no separate classify stage) |
| decompose | 3 | new-result claim → facets | instructions, the check and import of an assistant's reply, and the Results observations built from it (`decompose`); values are read from the text as printed. Each reported test is copied part by part, and the tool works out p, N, and the effect size from it and builds those findings itself, drafted by the tool (`stats`, [0015](decisions/0015-statistical-tests.md)) |
| trace | 3 | facets, and procedures whole → methods statements → code → data/outputs | Methods and code, with an assistant that reads the local copy's folder (a coding assistant: each notebook's code cells as a text file, and a map of the code, written once), browses the public repository at the manifest's commit, or, failing that, reads an index of the code and asks for lines (`trace`, `codeindex`); every citation is checked against the local copy, and where it cites nothing, or a test's setting or assumption is stated by only one source or by neither, the tool repeats its searches over the whole Methods and code ([0031](decisions/0031-silence-rests-on-a-search.md)). Claims are batched by the figure or table they are about, so one task reads that code once. For each copied test it also cites the test's settings and any check of its assumptions, and the tool compares them (`stats`, [0015](decisions/0015-statistical-tests.md)) |
| derive | 4 | facets → recomputed values | an assistant writes one script for up to ten claims; the tool checks it, runs it (once the user agrees, if the script checks flag it; starting MATLAB through `miragold.matlab` is not flagged if the manifest allows it, nor opening a pickle the user agreed to before the step, [0021](decisions/0021-pickles-approved-once.md)), and builds output and data observations from what it saved, and code observations from the lines that set a value (`derive`). For each test the script recomputes, it saves the N, what one value is, the values in each group, and, if it reruns the test, its p; the tool compares the N, the unit, and p with the text (p widened for resampling error) and describes the values, with no status (`stats`, [0015](decisions/0015-statistical-tests.md)) |
| compare | 5 | sources → status per link | an assistant names the observations and comparisons for each facet, or for a procedure as a whole ([0017](decisions/0017-procedures-traced-whole.md)); statuses are computed from them (`compare`, `schema`), and `miragold record` builds the record from the answers |
| crosscheck | 6 | record → values printed in more than one claim, compared with each other | rules R1–R3 (restates, same place, same label) propose groups; an assistant confirms, splits, or adds them (R4); the tool compares within each group, in `miragold check`, and writes `work/crosscheck/findings.json` (`crosscheck`, [0016](decisions/0016-cross-claim-checks.md)) |
| header | 7 | manifest and first page → the report's header | an assistant answers in plain text; the tool checks it and writes `report/header.html`, and the step is skipped once that file exists (`header`, [0027](decisions/0027-report-header-step.md)) |
| verify | 6 | record → checks of every quote, value, and status against the materials | `miragold check` (`verify`, `values`, `coverage`) |
| report | 7 | evidence graph → human-readable report | `miragold report`, and the review page (`miragold review`); one claim as text (`miragold show`) |

*Guide* is the section of the [user guide](guide.md) that describes the
stage. The guided command runs them in this order (so verify, whose
section is 6, runs after header, just before the report); the stages an
assistant does, from layout to header, are one table, `steps.STEPS`,
which gives each the same interface; the guided command and
`miragold handoff <step>` and `miragold import <step>` all use it. Layout, docs,
segment, decompose, trace, derive (writing the scripts), compare,
crosscheck, and header use a language model; the other stages never do.
A model's output passes the same checks as a hand-built record before it
is accepted. See [0009](decisions/0009-language-models.md).

The instructions for each step that needs judgment are written into the
package (`miragold/instructions/`), versioned, and given to whichever
assistant does the step; one guided command takes the user through every
step: tasks carried to and from a chat on the clipboard (or as files), an
inbox a coding assistant writes its replies to, or, only if the user
confirms the cost, a model asked through the API (`guide`, `clipboard`,
`api`; [0011](decisions/0011-guided-audit.md)).

An assistant's cost is mostly what it reads, so each kind is given only
what it needs ([0020](decisions/0020-ai-use-kept-small.md)). An
instructions file can mark a part as for a pasted task only, or for a
coding assistant only (`instructions.load`). A pasted task carries its
step's instructions, then any material every task of the step shares
(trace's Methods), then the task itself (`handoffs.render`). In API mode
that shared opening is sent as the system prompt and cached, and so is
the conversation, so later tasks and corrections read them from the
cache (`api.Conversation`). For a coding
assistant (`handoffs.reads_files`, the guide's `files` mode), the
instructions are written once to `work/<step>/instructions.md`, and each
task file names that file instead (`handoffs.write_handoffs`); trace also
writes the Methods, the map of the code, and the notebooks' code cells
once. The trace instructions tell a coding assistant to read only the
parts of those files each claim needs. Within one derive or compare task,
code lines, saved output, or (in derive) Methods sentences cited for
several claims or facets are shown the first time only; later citations
point back to it (`handoffs.Shown`).
In a compare task, an item that bears on several facets or claims keeps
one label (`compare.claim_tasks`), and manuscript places are given as
paragraph labels, listed once at the top.

Each stage writes its accepted answers to `work/<stage>/`, so stages can
be run, evaluated, and replaced independently. The record is assembled
from those answers by `miragold record` (`compare.write_record`), or by
a script in the workspace (`record/record.py`), from the same answers
(`segment.record_claims`, `decompose.results_observations`,
`trace.trace_observations`, `derive.derived_observations`) or by hand. The
example audit's record is built by its own script; the stages are developed
and tested against real audits kept outside the repository, built both
ways.

## Output

Human readability is a hard requirement. See [0003](decisions/0003-readable-output.md)
and [0004](decisions/0004-neutral-language.md).

- The manuscript itself is the backbone: every claim is marked in place with a
  stable ID; selecting it opens its claim card.
- Claim cards use a fixed template: the quoted claim, its type, the
  tests it reports when there are several (numbered, as its findings name
  them), a facet × source table (Methods / Results / Code / Data) with a
  review mark on each row, each row opening to its findings, each with
  quoted evidence and its location
  ([0022](decisions/0022-card-rows-and-responses.md)); and a Review
  section with the response and the reviews in the order made
  ([0024](decisions/0024-review-section-and-whole-paper.md)).
- Layered: summary → claim cards → raw evidence. Consistent claims are shown
  but collapsed.
- Every claim gets a card, not only those with differences; the complete
  ledger is the transparency output.
- No finding exists without a manuscript anchor and quoted evidence from each
  source involved.

For other tools, `miragold.mira` writes the reviewed record as
Verification records in JSON-LD, one per claim with findings, for tools
that read MIRA claim graphs. The terms come from one table,
`mira_terms.jsonld`, which is the export's JSON-LD context; claims are
named `urn:miragold:<audit>:<claim>` from the manifest's `audit: id:`,
and the paper by its DOI link from `audit: doi:`
([0018](decisions/0018-mira-claim-graphs.md)). A claim graph kept in
`materials/mira/` is linked to the claims by `miragold.graph`: each
node's quotes are found in the paragraphs, and a node and a claim are
linked where their quotes share at least 10 characters of a paragraph,
compared after folding case, spacing, quote marks, and dashes. The links
go to `work/mira/links.json`, the report's Claim graph tab, and the export.
The graph's edges are read too (a list under `edges`, or MIRA's relations
given on the nodes) and draw the tab's tree, but are kept
apart from `depends_on`: they record the graph maker's reading of the
argument, not what a claim rests on.

## Open questions

- Exports alongside the HTML report (CSV, Markdown).
- How reviewer decisions in `review/` carry across manuscript revisions.
- Claim segmentation rules, refined from the example audits (0002). They
  have raised:
  - *Notation.* Symbols such as subscripted signal names and Greek
    statistics render differently in the XML and the PDF text layer, so
    quotes are often trimmed to their non-math span. Either quotes may omit a
    claim's symbolic subject, or quote matching needs a mode for math.
  - *Support outside the paper.* A claim can rest only on material in the
    published peer-review record (a "Reviewer Figure"). The schema has no
    source for it.
  - *Wrong cross-references.* A sentence can cite the wrong table or
    figure for values that are correct where they are printed. A finding
    needs two sources, and this has only the manuscript, so for now it is
    stated in the summary of the finding that checks the values. It may
    later become a cross-claim check (0016).
- Quotes interrupted by a full-page figure. `verify` joins a quote across
  adjacent pages only, so a sentence continued after a figure page is not
  found.
