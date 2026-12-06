# 0018 — Working with MIRA claim graphs

**Status:** accepted (2026-12-06)

## Problem

MIRA ([mira.science](https://www.mira.science),
[schema](https://github.com/mira-science/schema)) is a draft standard
(v0.1) for writing down the argument a paper makes. It is a format, not a
program: people, or AI tools that a scientist checks, read a paper and
write its argument as a **graph**. Each item of the argument is a
**node**, and each node has a **label** saying what the item does in the
argument:

- *Question*: what the paper sets out to ask;
- *Claim*: a finding or conclusion the authors draw (MIRA's word is
  narrower than miragold's "claim");
- *Evidence*: one specific observation, usually with numbers;
- *Study*, *Protocol*: the experiment or analysis and the method it
  follows;
- *Request*: work the paper says is still to be done.

Lines between nodes, called **edges**, say how the items relate: an
Evidence node *supports* a Claim, a Claim *addresses* a Question.

The claim-graphs project builds such graphs for published papers, in a
JSON format of its own that follows MIRA. It adds what the standard
lacks: each node quotes the text of the paper it comes from (its
**anchor**; a node stated in several places has several). The project
also names a kind of node MIRA does not have: one that says whether a
result was checked, and how. That is what miragold produces.

The aim is for miragold to read MIRA graphs and to write what it finds in
a form MIRA tools can use. The aim is not to make miragold a MIRA tool:
a graph maps the argument, and a miragold record checks the text against
the code and data.

A blind comparison on one paper set miragold's claims beside graphs other
people had made of it. It showed:

- **The quotes agree.** Every node of the carefully built graphs quotes
  text that miragold's paragraphs hold word for word. Where a node states
  statistics, the miragold claim with those statistics overlaps the
  node's quote.
- **The labels cannot be read off the text.** One sentence was often
  quoted by two nodes at once: a Claim node (the finding, "mice learned
  what the tone meant") and an Evidence node (the observation that
  supports it, "mice licked more after the reward tone"). The label
  depends on the sentence's role in the argument, which the person making
  the graph decides. So a MIRA label cannot be worked out from a miragold
  claim type, or the other way round.
- **The pieces are about the same size, but not always.** An Evidence
  node usually quotes about one miragold `new_result` claim. Where one
  sentence reports several studies, miragold keeps it as one claim (one
  statement with several values) and the graph gives each study its own
  node, quoting part of the claim. A finding the paper states twice, in
  the Abstract and the Results, is one node with two quotes, and two
  miragold claims joined by `restates`.
- **Each covers text the other leaves out.** Graphs have nodes for
  questions, hypotheses, and requests for future work, in which miragold
  finds nothing to check. miragold has claims for procedures, figure
  legends, and the Discussion, which most graphs do not map.

## Decision

1. **Two layers.** A MIRA graph maps the argument; a miragold record
   checks the text. Each keeps its own format. miragold does not give its
   claims MIRA labels, and does not change a graph it reads.

2. **Nodes and claims are linked where their quotes overlap.** A node
   and a claim are linked when the node's quote and the claim's quote
   share at least 10 characters of the same paragraph, in the same
   version of the paper. Quotes are compared after ignoring differences
   in case, spacing, and the style of quote marks, dashes, and minus
   signs. Each link says which kind it is:
   - *claim inside node*: the node's quote holds the whole claim;
   - *node inside claim*: the claim holds the whole node, as when a graph
     gives each study its own node;
   - *partial*: each holds only part of the other.

   A node with several quotes is linked through each. A node whose quote
   is not found in the paper is listed as *not found*, with its quote; it
   is not matched by guesswork.

3. **Each claim has a name that works outside its audit.** Claim IDs
   such as `R1.2.a` repeat in every audit. The manifest (`audit.yaml`,
   the file at the top of each audit's folder that lists the materials,
   title, and scope) gains a short name for the audit, such as
   `id: tone-learning-2026`. Outside the audit, a claim is named
   `urn:miragold:tone-learning-2026:R1.2.a`. The paper's DOI is not used:
   a paper may have none, or be audited twice.

4. **Export first: Verification records.** What miragold has checked
   already lives in the audit's files: the claims and their findings
   (each finding's status and the evidence it cites) in
   `record/record.json`, the reviewers' changes in `review/log.json`, and
   the cross-claim findings in `work/crosscheck/findings.json`. The
   report shows these to people. The export writes the same content in
   MIRA's terms, so MIRA tools can read it; it adds nothing new. For each
   checked claim it writes one **Verification record**, in JSON-LD (the
   file form MIRA uses), holding:
   - the claim's name (rule 3) and its quote;
   - its status and findings, with the evidence each cites: Methods
     passages, code lines at a commit, data files and fields;
   - who drafted it and who reviewed it
     ([0010](0010-provenance-and-review.md)), in the PROV vocabulary,
     which MIRA also uses;
   - when the audit has a graph, the nodes the claim is linked to, and
     how (rule 2).

   MIRA terms are used where MIRA has them, and miragold's own, marked as
   miragold's, where it does not.

   miragold writes no nodes of its own: no Questions, Claims, or
   Evidence. To write a node it would have to choose its label, and the
   comparison showed the label depends on the argument, not the
   sentence. The cost: for a paper no one has made a graph of, the export
   is a list of checked quotes, not a map. A MIRA tool can show the
   checks, but cannot place them in the argument until someone makes a
   graph.

5. **One table of terms.** Which MIRA or PROV term stands for each
   miragold term (a status, a source of evidence, a drafter) is kept in
   one data file, read by the export and, later, the import. When the
   draft standard changes, the table changes, not the code.

6. **Import later: a graph added to an audit.** A graph, in MIRA's own
   format or the claim-graphs format, is copied into the audit's
   materials (`materials/mira/`) and kept as received
   ([0001](0001-workspaces.md)). miragold finds each node's quotes in the
   paper and links the node to claims (rule 2). The links appear in
   three places:
   - a file in `work/mira/` listing each node, the claims it is linked
     to and how, and the nodes not found;
   - a section of the report showing each node of the argument with the
     status of the claims under it;
   - the Verification records (rule 4).

7. **Proposing the missing pieces to MIRA.** MIRA has no node for "this
   was checked" and no field for a node's quote. Its maintainers take
   proposals as issues: public posts on the schema's GitHub page. One
   issue will describe what a Verification record holds and ask for a
   quote field on nodes, with made-up examples only, never content from
   a real audit. Claude drafts it; the user decides whether and when to
   post it. The details are then worked out with the claim-graphs
   project, once there is a working export to show them.

## Consequences

- miragold's claim types stay as they are ([0002](0002-claims.md)).
- Claims that no node quotes (procedures, legend results, the
  Discussion) still get Verification records, so a graph's users can see
  checks on text the graph does not map.
- Linking depends on the graph's quotes. Quotes taken from another
  version of the paper, or pieced together with "…", are listed as not
  found.
- Questions, hypotheses, and requests get no Verification: there is
  nothing in them to check against code or data.
- The manifest gains the audit's short name (rule 3).
- Not yet compared: whether MIRA's *supports* edges match miragold's
  `depends_on`. The paper compared had too few interpretations to tell.

## Notes

- 2026-12-06: Edges compared with `depends_on`, on the graphs of the
  paper used for the blind comparison. They do not match: few *supports*
  edges joined claims that `depends_on` relates; most joined two nodes
  quoting the same claim (a Claim node and its Evidence, from one
  sentence) or claims miragold does not relate, and most `depends_on`
  pairs involve text no node quotes. Edges are therefore read and shown
  in the report beside the links, as the graph's own reading of the
  argument, and not converted into or checked against `depends_on`. The
  rule for finding a quote stays strict (rule 2): a looser match finds
  more quotes taken from another version of the paper, at the risk of
  wrong links. Instead, the check says why a quote is not found and what
  to do, and the report marks each such node and each edge that reaches
  it.
