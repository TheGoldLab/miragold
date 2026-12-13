# 0019 — Report layout: the paper beside one pane of tabs

**Status:** accepted (2026-12-06)

## Problem

The report ([0003](0003-readable-output.md)) puts each major section of
the paper in a block of its own, with its text beside its claim cards.
Rows of checkboxes above the blocks pick which claims are shown. Reading
it has three problems:

- The paper is cut into blocks, so it cannot be read straight through,
  and there is no list of sections to jump between.
- The checkbox rows take a lot of room and are slow to use.
- A claim graph ([0018](0018-mira-claim-graphs.md)) is shown as one more
  section, a flat list of nodes. Its shape, which node supports which,
  cannot be seen.

Other viewers built for claim graphs show the whole paper as one column
with a list of sections beside it and a single pane for everything
else. That layout reads better and suits both an audit and a graph.

## Decision

**Three columns.**

- *Left:* the paper's sections, as named in its outline
  ([design](../design.md#report-organization)). The section being read is
  highlighted; clicking one goes to it.
- *Middle:* the whole paper as one continuous text, claims marked in
  place as now. Sections outside the audit's scope (the manifest's
  `settings: scope`) are shown too, in grey and marked "not audited", so
  that a graph node quoting them has text to point to.
- *Right:* one pane with four tabs:
  - **Claims:** the claim cards in reading order. Buttons with counts,
    one per outcome, replace the checkbox rows; claim type is a small
    menu. A "follow the text" switch scrolls the cards to the section
    being read.
  - **Issues:** gaps, values that disagree between claims, and
    exclusions: what heads the report now.
  - **Claim graph:** each graph as a tree built from its own edges (a
    node that supports, opposes, addresses, grounds, or follows another
    sits under it). Each node shows the claims it is linked to, in the
    colour of their outcome; clicking one opens its card. Shown only
    when the audit has a graph.
  - **About:** the audit's header and footer, its standing, the review
    line, and coverage.

**Moving between them.** Clicking a marked claim opens its card;
clicking a card's ID shows its place in the text. Pointing at any claim
or node ID shows its text.

**How it is built.** Python still writes all the content: cards, text,
issues, and the tree, as it does now, so tests cover it and each
wording lives in one place. A small script only arranges and filters
what is on the page, using a small block of data for what it needs
(each claim's outcome, type, and section; each node's links). With
scripts off, the page still shows everything, in one long column. The
review server's page ([0010](0010-provenance-and-review.md)) is the same
page and keeps its review actions.

The tree is built from the graph's own edges, not from miragold's
`depends_on`: on the paper compared for 0018 the two did not match.

## Why

Reading the paper straight through, with the checks beside it, is what
the report is for (0003); one continuous text and a section list serve
that better than separate blocks. One right-hand pane keeps the layout
the same whether a page holds an audit, a graph, or both, and leaves
room to show a graph without an audit later. Writing the content in
Python, rather than building the page in the browser from the data,
keeps it under the tests, keeps the review page working, and leaves a
page that is readable without scripts. It would be worth revisiting only
if the viewer had to open MIRA files without miragold.

The whole paper is shown, not only the audited sections, because graph
nodes and readers both refer to text outside the scope; greying it keeps
clear what was checked.

## Not decided here

- A view of a graph with no audit (text and graph tab only).
- Whether the claim cards' own layout changes.

## Notes

- 2026-12-08: The claim cards' layout is decided in
  [0022](0022-card-rows-and-responses.md): one table, a row per facet,
  each opening to its findings.
- 2026-12-13: Used on a real graph (131 nodes), the tree was hard to read
  at full depth, and the node IDs (the graph maker's letters, numbered in
  the order it made the nodes) were not explained. The Claim graph tab
  now has a key to the letters as the graph uses them, names a node by
  its subtype when it has one, shows where in the paper each node quotes,
  and folds: it opens two levels deep, each branch folds, and *Show
  levels* sets the depth.
