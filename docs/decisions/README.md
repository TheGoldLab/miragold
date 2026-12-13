# Decision records

Each file records one design decision: the problem, what was decided, and
why. They follow the convention of *architecture decision records*: numbered
in the order made, never renumbered, and not rewritten once accepted. A
later decision that changes an earlier one says so and links to it. Short
dated notes record how an accepted decision has played out.

[design.md](../design.md) describes the design as it stands; these records
explain how it got there.

*Changed by* names the later records that change a decision, and
*notes* means its own dated notes do. Read those before relying on a
record's text.

A record is for a choice between real alternatives that someone would
otherwise reopen. Small changes to how a page looks, or to wording,
go in [design.md](../design.md) and the commit message, not in a new
record.

| # | Decision | Changed by |
|---|---|---|
| [0001](0001-workspaces.md) | The tool and each audit's workspace are separate; materials are kept as received | notes |
| [0002](0002-claims.md) | What a claim is; claim types and facets | [0017](0017-procedures-traced-whole.md), notes |
| [0003](0003-readable-output.md) | The report is human-readable and anchored to the manuscript | [0019](0019-report-layout.md) |
| [0004](0004-neutral-language.md) | Report language is thorough, professional, and neutral | |
| [0005](0005-scope-and-deferrals.md) | Initial scope: citation tracing deferred; schema, gold set, then pipeline | notes |
| [0006](0006-comparison-rules.md) | When sources differ: comparison bases and tolerances | notes |
| [0007](0007-structured-values.md) | Values and comparisons are data; statuses are computed; reviewers override | [0010](0010-provenance-and-review.md), notes |
| [0008](0008-wording-thresholds.md) | How wording with a threshold, or with none, is read | |
| [0009](0009-language-models.md) | Which stages may use a language model; its output passes the same checks as hand-built records | notes |
| [0010](0010-provenance-and-review.md) | Who drafted each item, verification levels, and how reviewers confirm or correct a record's structure | [0016](0016-cross-claim-checks.md), [0022](0022-card-rows-and-responses.md), notes |
| [0011](0011-guided-audit.md) | One guided command runs the audit; steps that need judgment work with any assistant | [0020](0020-ai-use-kept-small.md), notes |
| [0012](0012-feedback-reports.md) | Every run writes a feedback report; only the user decides whether to send it | notes |
| [0013](0013-authors-documentation.md) | Read the authors' documentation, and write down what it says, before running their code | notes |
| [0014](0014-list-the-materials.md) | List every file in the materials, with what each data file holds, and what the code reads | [0021](0021-pickles-approved-once.md), notes |
| [0015](0015-statistical-tests.md) | Statistical tests: each reported number is checked against the others, the Methods, and the code | |
| [0016](0016-cross-claim-checks.md) | Values that disagree between claims are found by grouping, in a stage after compare | notes |
| [0017](0017-procedures-traced-whole.md) | Procedure claims are traced and compared whole, not split into facets | notes |
| [0018](0018-mira-claim-graphs.md) | MIRA claim graphs: linked to claims by quotes; audits exported as Verification records | |
| [0019](0019-report-layout.md) | Report layout: the paper beside one pane of tabs | [0022](0022-card-rows-and-responses.md), notes |
| [0020](0020-ai-use-kept-small.md) | AI use kept small: instructions sent once, read only what is needed | |
| [0021](0021-pickles-approved-once.md) | Pickles: each file approved once, and what it holds listed | |
| [0022](0022-card-rows-and-responses.md) | Claim cards: a row per facet, review marks, and responses | [0023](0023-two-buttons-per-claim.md) |
| [0023](0023-two-buttons-per-claim.md) | Two review buttons per claim: Review claim and Edit claim | [0024](0024-review-section-and-whole-paper.md), notes |
| [0024](0024-review-section-and-whole-paper.md) | A Review section on each card, notes edited in place, and the Whole paper tab | [0030](0030-whole-paper-into-claims.md), notes |
| [0025](0025-extraction-routes.md) | Paragraphs from the XML, the Word file, or the PDF; quotes checked against the PDF | [0034](0034-paragraphs-looked-over.md), notes |
| [0026](0026-display-equations.md) | Display equations: a mark in the text, a picture as printed | |
| [0027](0027-report-header-step.md) | The report's header is drafted by an assistant and written by the tool | |
| [0028](0028-code-from-osf.md) | Code shared on OSF, pinned by a list of checksums | |
| [0029](0029-cited-legends-are-text.md) | The legend of a figure a claim cites is part of its text | |
| [0030](0030-whole-paper-into-claims.md) | Passages not counted and values across claims as cards; no Whole paper tab | |
| [0031](0031-silence-rests-on-a-search.md) | Saying a source is silent rests on a search the tool repeats | notes |
| [0032](0032-kinds-of-not-verifiable.md) | Each *Not verifiable* finding names one of four kinds of reason | |
| [0033](0033-printed-notebook-output.md) | A value the authors' notebook printed can be quoted from its saved output | notes |
| [0034](0034-paragraphs-looked-over.md) | Paragraphs read from a PDF are looked over by an assistant, which names fixes the tool makes | notes |
| [0035](0035-tables-from-excel-files.md) | Tables kept as Excel files are read by extract, as typed-in text | |

2026-11-04: The tool was renamed from rigoraudit to miragold. The name
was replaced in the records above, and nothing else in them was changed.
