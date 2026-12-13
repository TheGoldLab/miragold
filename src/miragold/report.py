# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""The report page: the manuscript beside a card for each claim.

:func:`write` renders the reviewed record (the draft with the review log
applied, decision 0010) into one HTML page, ``miragold report``, in
three columns (decision 0019): the manuscript's major sections, named and
ordered as in the PDF's outline (:mod:`miragold.sections`); the whole
paper, every claim marked and the text outside the audited sections
greyed; and a pane of tabs. Its Claims tab holds a card for each claim:
a table with a row per facet (decision 0022) setting what Results,
Methods, the code, and the data say side by side, with a mark for how far
review has covered it. Each row opens to its findings, with the exact text,
line, or value behind each statement. Under the table, the card's Review
section holds the claim's response and each reviewer's confirmation or
override, in the order made, a reason given to several findings at once
shown once (decision 0024). Each passage not counted as a claim is a card
too, marked in the text in grey, and so is each group of values printed
in more than one claim, after the card of its first claim (decision
0030). Buttons pick findings by outcome (Not a claim among them) and a
menu picks cards by type. About and Claim graph hold the rest.

It reads, from the workspace:

- ``record/record.json`` and ``review/log.json``;
- ``work/extract/paragraphs.json``, ``outline.json``, and
  ``published.txt``, from the extract step, and ``equations.json`` with
  the pictures in ``equations/``: each equation's mark (``"[Equation 3]"``)
  in a paragraph or quote is followed by its picture as printed, small,
  shown full size when clicked;
- ``audit.yaml``, for the audited sections and the gaps in the materials,
  listed in About and noted on each claim they affect;
- the cross-claim findings, worked out from the reviewed record and the
  crosscheck step's answer (:func:`miragold.crosscheck.current`): a card
  for each, and a line on the card of each claim they involve;
- the claim graphs in ``materials/mira/``, linked to the claims
  (:func:`miragold.graph.links`): each drawn in the Claim graph tab as a
  tree from its own edges, with the claims under each node in their status
  colour, and its quotes not found marked;
- ``work/checks.json``, for the status paragraph and the coverage line;
- the coverage exclusions (:func:`miragold.check.read_exclusions`), if
  any: the passages not counted as claims;
- ``report/header.html``, the audit's own header: the paper, what the
  audit covers, and where each material came from (a heading and a list;
  see :data:`HEADER`). Without it, a plain header is made.
  ``report/footer.html``, if there is one, is added to the footer.

It writes ``report/audit.html``. Every paragraph is shown; those outside
the audited sections, with no claim, are greyed. Each paragraph's text is
marked up for the review page (:mod:`miragold.server`): claims carry
``data-claim-id``, findings ``data-finding-id``, and each paragraph's text
``data-section`` and ``data-paragraph``, with the claim labels inside it
marked ``data-not-text``.
"""

from __future__ import annotations

import base64
import json
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path, PurePosixPath

from miragold import check, crosscheck, graph, materials, review, settings, status
from miragold.coverage import Exclusion
from miragold.equations import EQUATIONS_FILE
from miragold.paragraphs import (
    EQUATION_MARK,
    FOLDER,
    PARAGRAPHS,
    Paragraph,
    equation_mark,
    in_scope,
    read_paragraphs,
)
from miragold.pdftext import OUTLINE, TEXT, read_pages, read_text
from miragold.schema import (
    RECORD,
    UNVERIFIABLE_LABELS,
    AuditRecord,
    Claim,
    ClaimType,
    CrossFinding,
    Finding,
    Observation,
    Rule,
    Source,
    Status,
    Trace,
    Unverifiable,
)
from miragold.sections import Place, Sections, figure_number, load_outline
from miragold.verify import ManuscriptText
from miragold.words import plural

TEMPLATE = Path(__file__).parent / "templates" / "report.html"
PAGE = PurePosixPath("report") / "audit.html"
"""The report page, in the workspace."""
HEADER = PurePosixPath("report") / "header.html"
"""The audit's own header, e.g.::

    <header class="top">
      <div class="eyebrow">Audit · first tracing pass · 1 January 2026</div>
      <h1>Author et al. (2026)</h1>
      <p class="paper-title">The paper's title. Journal 1:23.</p>
      <p class="scope">This audit covers the Results ...</p>
    </header>
    <dl class="meta">
      <div><dt>Manuscript</dt><dd>Version of Record PDF ...</dd></div>
      <div><dt>Code</dt><dd>Repository ... at commit ...</dd></div>
    </dl>

The text of its first ``<h1>`` is the page's title."""
FOOTER = PurePosixPath("report") / "footer.html"

RANK = {
    Status.DIFFERS: 0,
    Status.NOT_DESCRIBED: 1,
    Status.NOT_VERIFIABLE: 2,
    Status.CONSISTENT: 3,
}
EFFECT_RANK = {
    "direct": 0,
    "indirect": 1,
    "presentation": 2,
    "unknown": 3,
    "none_observed": 4,
}
SUPPLEMENT = re.compile(
    r"^Figure\s+\d+\s*[–—-]\s*figure\s+supplement\s+(\d+)", re.IGNORECASE
)
"""A figure supplement's section ("Figure 3—figure supplement 2 legend"), for
its number."""

STATUS_LABEL = {  # in the order outcomes are always listed
    Status.CONSISTENT: "Consistent",
    Status.DIFFERS: "Differs",
    Status.NOT_DESCRIBED: "Not described",
    Status.NOT_VERIFIABLE: "Not verifiable",
}
STATUS_MEANING = {
    Status.CONSISTENT: "The sources agree, within the tolerance the card gives",
    Status.DIFFERS: "The sources disagree by more than the tolerance allows",
    Status.NOT_DESCRIBED: "One source states or does this; another that should say so does not",
    Status.NOT_VERIFIABLE: "The sources could not be compared; the card says why",
}
"""What each status means, shown when the pointer rests on it."""
STATUS_CLASS = {
    Status.CONSISTENT: "ok",
    Status.DIFFERS: "dif",
    Status.NOT_DESCRIBED: "nd",
    Status.NOT_VERIFIABLE: "nv",
}
TYPE_LABEL = {
    ClaimType.NEW_RESULT: "New result",
    ClaimType.REFERENCED_RESULT: "Referenced result",
    ClaimType.COMPARISON: "Comparison",
    ClaimType.INTERPRETATION: "Interpretation",
    ClaimType.PROCEDURE: "Procedure",
    ClaimType.NO_STATED_SUPPORT: "No stated support",
}
TYPE_ORDER = [
    ClaimType.NEW_RESULT,
    ClaimType.PROCEDURE,
    ClaimType.COMPARISON,
    ClaimType.INTERPRETATION,
    ClaimType.REFERENCED_RESULT,
    ClaimType.NO_STATED_SUPPORT,
]
SOURCE_LABEL = {
    Source.METHODS: "Methods",
    Source.RESULTS: "Results / legend",
    Source.CODE: "Code",
    Source.OUTPUT: "Output",
    Source.DATA: "Data",
}
RULE_LABEL = {
    Rule.RESTATES: "one claim restates the other",
    Rule.SAME_PLACE: "their findings cite the same code, data, or Methods",
    Rule.SAME_LABEL: "the values have the same name, subject, and unit",
    Rule.SAME_MEANING: "an assistant found them to be the same quantity",
}
TABLE_SOURCES = [Source.METHODS, Source.RESULTS, Source.CODE, Source.DATA]
EFFECT_LABEL = {
    "direct": "bears on the reported value",
    "indirect": "bears on the sample or analysis",
    "presentation": "wording or labeling",
    "none_observed": "no effect on reported values",
    "unknown": "",
}
OBTAINED_LABEL = {
    "quoted": "quoted",
    "read": "code read, not run",
    "executed": "authors' code run by the audit",
    "printed": "printed by the authors' notebook, not run by the audit",
    "recomputed": "recomputed by the audit",
    "computed": "worked out from the printed values",
}
BASIS_LABEL = {
    "exact": "exact match",
    "reported_precision": "reported precision",
    "design_vs_realization": "stated design vs recorded trials",
    "direction": "direction",
}
REVIEW_MARK = {
    "none": ("○", "not reviewed"),
    "part": ("◐", "partly reviewed"),
    "ok": ("✓", "confirmed by a reviewer"),
    "over": ("✎", "status changed by a reviewer"),
    "stale": ("!", "needs re-review: changed since it was reviewed"),
}
"""The mark on each row of a card's findings, and what it means."""
REVIEW_KEY = (
    '<p class="rv-key">Review: '
    + " · ".join(
        f'<span class="rvm rv-{k}" aria-hidden="true">{sym}</span> {label.split(":")[0]}'
        for k, (sym, label) in REVIEW_MARK.items()
    )
    + "</p>"
)
NOT_TRACED_MEANING = (
    "Not traced to evidence: not yet done, resting on a cited paper, "
    "or an interpretation of other claims"
)
KEY = (
    '<div class="key">'
    + "".join(
        f'<span title="{STATUS_MEANING[st]}"><span class="sw" '
        f'style="border-color:var(--{STATUS_CLASS[st]})"></span>'
        f"{STATUS_LABEL[st].lower()}</span>"
        for st in (Status.CONSISTENT, Status.DIFFERS, Status.NOT_DESCRIBED)
    )
    + f'<span title="{NOT_TRACED_MEANING}"><span class="sw" '
    'style="border-color:var(--ref);border-bottom-style:dashed">'
    "</span>not traced / cited / interpretation</span></div>"
)


@dataclass(frozen=True)
class _Passage:
    """A passage not counted as a claim, as the report shows it."""

    id: str
    """N1, N2, ..., in reading order."""
    exclusion: Exclusion
    start: int
    """Where its quote is in its paragraph."""
    end: int
    order: int


class _Page:
    """Everything one rendering needs, read once."""

    def __init__(
        self,
        draft: AuditRecord,
        entries: tuple[review.Entry, ...],
        paragraphs: list[Paragraph],
        sections: Sections,
        scope: Sequence[str],
        text: ManuscriptText,
        gaps: Sequence[settings.Gap] = (),
    ) -> None:
        self.rec = review.apply(draft, entries).record
        self.gaps = gaps
        self.text = text
        self.reviews, self.orphans = review.current(self.rec, entries)
        self.responses, self.response_orphans = review.responses(self.rec, entries)
        self.made = {id(e): i for i, e in enumerate(entries)}
        """Each entry's place in the log, to list notes in the order made."""
        self.cross_reviews: dict[str, review.Review] = {}
        self.sections = sections
        self.claims = {c.id: c for c in self.rec.claims}
        self.findings: dict[str, list[Finding]] = {}
        for f in self.rec.findings:
            self.findings.setdefault(f.claim_id, []).append(f)
        self.cross: tuple[CrossFinding, ...] | None = ()
        """Set by :meth:`add_cross`."""
        self.xid: dict[str, str] = {}
        """Each cross-claim finding's card number (X1, X2, ...), by its ID."""
        self.passages: list[_Passage] = []
        """The passages not counted as claims, numbered; set by
        :meth:`add_passages`."""
        self.pictures: list[str] = []
        """Each equation's picture as printed, as a data URI; set by
        :meth:`add_equations`."""
        self.equation_at: dict[tuple[str, int, int], int] = {}
        self.equation_named: dict[tuple[str, int, str], list[int]] = {}
        label = {(p.section, p.number): p for p in paragraphs}
        missing = sorted(
            c.id
            for c in self.rec.claims
            if (c.anchor.section, c.anchor.paragraph) not in label
        )
        if missing:
            raise ValueError(
                f"{plural(len(missing), 'claim')} quote paragraphs not in "
                f"{PARAGRAPHS}: {', '.join(missing[:5])}"
            )
        self.claim_para = {
            c.id: label[(c.anchor.section, c.anchor.paragraph)].label
            for c in self.rec.claims
        }
        with_claims = set(self.claim_para.values())
        self.paras = {p.label: p for p in paragraphs}
        self.audited = {
            p.label
            for p in paragraphs
            if p.label in with_claims or in_scope(p.section, scope)
        }
        """The paragraphs in the audited sections, and any other with a claim;
        the rest are shown greyed."""
        self.at_place = {p.place: p.label for p in paragraphs}
        self.keys = sorted(self.paras, key=self.para_order)
        self.position = {k: i for i, k in enumerate(self.keys)}
        self.by_major: dict[int, list[str]] = {}
        for k in self.keys:
            self.by_major.setdefault(self.para_order(k)[0].major, []).append(k)

    def add_cross(self, cross: tuple[CrossFinding, ...] | None) -> None:
        """Keep the cross-claim findings, numbered X1, X2, ... in the order
        of the first claim each involves (decision 0030)."""
        self.cross = cross
        first = {x.id: min(map(self.reading_order, x.claim_ids)) for x in cross or ()}
        self.xid = {
            xid: f"X{i}" for i, xid in enumerate(sorted(first, key=first.get), start=1)
        }

    def add_passages(self, exclusions: Sequence[Exclusion]) -> None:
        """Keep the passages not counted as claims, numbered N1, N2, ... in
        reading order, each with where its quote is in its paragraph."""
        found = []
        for e in exclusions:
            p = self.paras.get(e.paragraph)
            if p is None:
                continue
            start = max(p.text.find(e.quote), 0)
            end = start + len(e.quote) if e.quote in p.text else start
            found.append((self.position[e.paragraph] * 100000 + start, e, start, end))
        self.passages = [
            _Passage(f"N{i}", e, start, end, order)
            for i, (order, e, start, end) in enumerate(
                sorted(found, key=lambda t: t[0]), 1
            )
        ]

    def add_equations(self, records: Sequence[dict], folder: Path) -> None:
        """Note each equation's picture (``equations.json``'s records, the
        pictures in ``folder``) and where its mark is."""
        for r in records:
            if not r.get("picture") or r.get("paragraph") is None:
                continue
            i = len(self.pictures)
            data = base64.b64encode((folder / r["picture"]).read_bytes()).decode()
            self.pictures.append(f"data:image/png;base64,{data}")
            if r.get("at") is not None:
                self.equation_at[(r["section"], r["paragraph"], r["at"])] = i
            mark = equation_mark(r["number"])
            self.equation_named.setdefault(
                (r["section"], r["paragraph"], mark), []
            ).append(i)

    def with_equations(
        self, text: str, section: str, paragraph: int, start: int
    ) -> str:
        """``text``, which starts at ``start`` in its paragraph, escaped, with
        each equation mark followed by the equation's picture. A mark is
        matched by its place in the paragraph, or else by its number if one
        equation in the paragraph has it."""
        out, pos = [], 0
        for m in EQUATION_MARK.finditer(text):
            i = self.equation_at.get((section, paragraph, start + m.start()))
            if i is None:
                named = self.equation_named.get((section, paragraph, m[0]), [])
                i = named[0] if len(named) == 1 else None
            if i is None:
                continue
            out.append(escape(text[pos : m.end()]))
            out.append(
                f'<img class="eqpic" data-eq="{i}" alt="{escape(m[0][1:-1])} as '
                'printed" title="Click to enlarge" data-not-text>'
            )
            pos = m.end()
        out.append(escape(text[pos:]))
        return "".join(out)

    def quoted(self, anchor) -> str:
        """A manuscript quote, escaped, with its equations' pictures."""
        return self.with_equations(
            anchor.quote, anchor.section, anchor.paragraph, anchor.char_start
        )

    # --- Where things are ---------------------------------------------------

    def para_order(self, key: str) -> tuple[Place, tuple[int, ...]]:
        """A paragraph's section, then: text before figures, a figure before
        its supplements, a figure's legend before its panel text, and a
        heading before its text."""
        p = self.paras[key]
        place = self.sections.place(p.section, p.page)
        fig = figure_number(p.section)
        if fig is None:
            return place, (0, 0, 0, 0 if self.is_heading(key) else 1, p.number)
        supplement = int(m[1]) if (m := SUPPLEMENT.match(p.section)) else 0
        kind = 0 if p.section.endswith(" title") else 1 if "legend" in p.section else 2
        return place, (1, fig, supplement, kind, p.number)

    def is_heading(self, key: str) -> bool:
        return self.paras[key].section.endswith(" › Heading")

    def para_heading(self, key: str) -> str:
        """The subheading shown above a paragraph in the manuscript column."""
        section = self.paras[key].section
        if figure_number(section) is not None:  # a figure's title sits under its legend
            return re.sub(r" title$", " legend", section)
        place, _ = self.para_order(key)
        return (
            self.sections.subsections[place.major][place.sub - 1] if place.sub else ""
        )

    def section_of(self, cid: str) -> int:
        return self.para_order(self.claim_para[cid])[0].major

    def reading_order(self, cid: str) -> int:
        key = self.claim_para[cid]
        return self.position[key] * 100000 + self.claims[cid].anchor.char_start

    def claim_state(self, cid: str) -> str:
        c = self.claims[cid]
        if c.trace is Trace.TRACED and self.findings.get(cid):
            return STATUS_CLASS[
                min((f.status for f in self.findings[cid]), key=RANK.get)
            ]
        if unsupported(c):
            return "ref"
        return {
            Trace.DEFERRED: "ref",
            Trace.VIA_DEPENDENCIES: "int",
            Trace.PENDING: "nt",
            Trace.TRACED: "nt",
        }[c.trace]

    # --- Cards --------------------------------------------------------------

    def reviewer_line(self, x: CrossFinding) -> str:
        """The reviewer's confirmation or override of a cross-claim finding,
        beside (never instead of) the computed status. Like a note in a
        claim's Review section, it carries what the review form needs to
        edit it: ``data-decision`` and its reason in ``.rv-text``."""
        r = self.cross_reviews.get(x.id)
        if r is None:
            return ""
        o = r.entry
        confirm = o.operation is review.Operation.CONFIRM
        data = f'data-decision="{"confirm" if confirm else f"status:{o.status.value}"}"'
        who = f'<span class="who">({escape(o.reviewer)}, {o.date.isoformat()})</span>'
        text = f'<span class="rv-text">{escape(o.reason or "")}</span>'
        earlier = "Earlier reason: " if o.reason else ""
        if confirm:
            if r.stale:
                return (
                    f'<p class="rv stale" {data}>Confirmation needs re-review: the '
                    f"values have changed since {escape(o.reviewer)} confirmed them "
                    f"on {o.date.isoformat()}. {earlier}{text}</p>"
                )
            return f'<p class="rv" {data}>Reviewer confirmed. {text} {who}</p>'
        if r.stale:
            return (
                f'<p class="rv stale" {data}>Reviewer override needs re-review: the '
                f"finding has changed since {escape(o.reviewer)} gave it "
                f"{STATUS_LABEL[o.status]} on {o.date.isoformat()}. {earlier}{text}</p>"
            )
        return f'<p class="rv" {data}>Reviewer: {chip(o.status)}. {text} {who}</p>'

    def review_state(self, f: Finding) -> str:
        """A finding's key in :data:`REVIEW_MARK`."""
        r = self.reviews.get(f.id)
        if r is None:
            return "none"
        if r.stale:
            return "stale"
        return "ok" if r.entry.operation is review.Operation.CONFIRM else "over"

    def review_notes(self, cid: str, fs: list[Finding]) -> str:
        """The claim's response and its reviewers' notes, in the order made
        (decision 0024). A reason given to several findings at once is one
        note naming their rows. Each note carries what the review form
        needs to edit it: ``data-findings`` and ``data-decision`` on a
        review, ``data-response`` on the response, and its text in
        ``.rv-text``."""
        label = row_labels(fs) if fs else {}
        groups: dict[tuple, list[Finding]] = {}
        for f in fs:
            if r := self.reviews.get(f.id):
                e = r.entry
                key = (e.operation, e.status, e.reason, e.reviewer, e.date, r.stale)
                groups.setdefault(key, []).append(f)
        notes: list[tuple[int, str]] = []
        for (op, st, reason, reviewer, date, stale), g in groups.items():
            names = escape(", ".join(dict.fromkeys(label[row_key(f)][0] for f in g)))
            confirm = op is review.Operation.CONFIRM
            data = (
                f'data-findings="{escape(" ".join(f.id for f in g))}" '
                f'data-decision="{"confirm" if confirm else f"status:{st.value}"}"'
            )
            text = f'<span class="rv-text">{escape(reason or "")}</span>'
            who = f'<span class="who">({escape(reviewer)}, {date.isoformat()})</span>'
            if stale:
                did = "confirmed it" if confirm else f"gave it {STATUS_LABEL[st]}"
                html = (
                    f'<p class="rv stale" {data}>Needs re-review: {names} changed '
                    f"since {escape(reviewer)} {did} on {date.isoformat()}. "
                    f"{'Earlier reason: ' if reason else ''}{text}</p>"
                )
            else:
                done = "confirmed" if confirm else chip(st)
                html = f'<p class="rv" {data}>Reviewer on {names}: {done}. {text} {who}</p>'
            made = max(self.made.get(id(self.reviews[f.id].entry), 0) for f in g)
            notes.append((made, html))
        if r := self.responses.get(cid):
            e = r.entry
            text = f'<span class="rv-text">{escape(e.reason)}</span>'
            who = (
                f'<span class="who">({escape(e.reviewer)}, {e.date.isoformat()})</span>'
            )
            html = (
                '<p class="rv resp stale" data-response>Response written before the '
                f"claim last changed; it needs re-review: {text} {who}</p>"
                if r.stale
                else f'<p class="rv resp" data-response><b>Response:</b> {text} {who}</p>'
            )
            notes.append((self.made.get(id(e), 0), html))
        return "".join(h for _, h in sorted(notes, key=lambda n: n[0]))

    def finding_rows(self, fs: list[Finding]) -> str:
        """The claim's findings as one table, a row per facet.

        Each row gives what each source says, at a glance, with a mark for
        how far review has covered it, and opens to its findings and their
        evidence. Reviewers' notes are in the card's Review section
        (:meth:`review_notes`).
        """
        if not fs:
            return ""
        keys = list(dict.fromkeys(row_key(f) for f in fs))
        label = row_labels(fs)
        head = "".join(
            f"<span>{SOURCE_LABEL[s].split(' /')[0]}</span>" for s in TABLE_SOURCES
        )
        rows = []
        for key in keys:
            mine = [f for f in fs if row_key(f) == key]
            name, scope = label[key]
            mark = row_review([self.review_state(f) for f in mine])
            sym, what = REVIEW_MARK[mark]
            tip = f' title="{escape(scope)}"' if scope else ""
            state = STATUS_CLASS[min((f.status for f in mine), key=RANK.get)]
            items = "".join(self.finding_item(f) for f in mine)
            scope_line = (
                f'<p class="scope-line">{escape(name)}: {escape(scope)}</p>'
                if scope
                else ""
            )
            rows.append(
                f'<details class="frow st-{state}"><summary>'
                f'<span class="rvm rv-{mark}" title="{what.capitalize()}" role="img" '
                f'aria-label="{what.capitalize()}">{sym}</span>'
                f'<span class="fname"{tip}>{escape(name)}</span>{cells(mine)}</summary>'
                f'<div class="frow-body">{scope_line}<ol class="findings">{items}</ol>'
                "</div></details>"
            )
        return (
            f'<div class="frows"><div class="frows-h"><span></span><span>Facet</span>'
            f"{head}</div>{''.join(rows)}</div>"
        )

    def finding_item(self, f: Finding) -> str:
        """One finding: its status and possible effect, summary, the values
        that disagree, how it was compared, and its evidence."""
        effect = (
            EFFECT_LABEL[f.effect.value] if f.status is not Status.CONSISTENT else ""
        )
        silent = why_unverifiable(f)
        if f.not_described_in:
            silent = (
                '<p class="silent">Silent: '
                + ", ".join(SOURCE_LABEL[s] for s in f.not_described_in)
                + "</p>"
            )
        return (
            f'<li class="finding {STATUS_CLASS[f.status]}" data-finding-id="{escape(f.id)}" '
            f'data-status="{f.status.value}" data-key="{effect_key(f)}" '
            f'data-review="{self.review_state(f)}">'
            f'<div class="f-head">{chip(f.status)}'
            f"{f'<span class=effect>{effect}</span>' if effect else ''}</div>"
            f'<p class="f-sum">{escape(f.summary)}</p>{off_line(f)}{basis_line(f)}{silent}'
            f'<details class="ev-box"><summary>Evidence ({len(f.observations)})</summary>'
            f'<ul class="evs">{"".join(evidence(o, self) for o in f.observations)}</ul>'
            "</details></li>"
        )

    def card(self, cid: str) -> str:
        c = self.claims[cid]
        fs = sorted(
            self.findings.get(cid, []),
            key=lambda f: (RANK[f.status], EFFECT_RANK[f.effect.value]),
        )
        state = self.claim_state(cid)
        counts = Counter(f.status for f in fs)
        chips = " ".join(
            chip(s, f"{n} {STATUS_LABEL[s].lower()}")
            for s, n in ((s, counts[s]) for s in STATUS_LABEL if counts[s])
        )
        if c.trace is Trace.DEFERRED:
            chips = '<span class="chip ref">Citation tracing deferred</span>'
        elif c.trace is Trace.VIA_DEPENDENCIES:
            chips = '<span class="chip int">Rests on other claims</span>'
        elif unsupported(c):
            chips = '<span class="chip ref">No stated support</span>'
        elif not fs:
            chips = '<span class="chip nt">Not traced yet</span>'

        extra = ""
        if c.depends_on:
            links = ", ".join(
                f'<a href="#card-{d}" class="idlink st-{self.claim_state(d)}">{d}</a>'
                for d in c.depends_on
                if d in self.claims
            )
            extra += (
                f'<p class="note">Rests on {links}. Interpretations are not traced to '
                "code or data themselves; their support is the claims they rest on.</p>"
            )
        if c.citations:
            extra += (
                f'<p class="note">Cites {escape("; ".join(c.citations))}. Checking '
                "claims against cited work is deferred (decision 0005); the claim is "
                "counted, not traced.</p>"
            )
        if unsupported(c):
            extra += (
                '<p class="note">The paper gives no data, analysis, or citation '
                "for this claim, so there is nothing to trace it to.</p>"
            )
        elif c.trace is Trace.PENDING:
            extra += '<p class="note">Not traced to Methods, code, or data yet.</p>'
        tests = ""
        for x in self.rec.context:
            if x.claim_id != cid:
                continue
            lines = " ".join(t for t in (x.assumes, x.data) if t)
            if x.scope:
                tests += (
                    f'<li><span class="tnum">{escape(x.scope.capitalize())}</span> '
                    f"“{escape(x.test)}”"
                    f"{f' <span class=why>{escape(lines)}</span>' if lines else ''}</li>"
                )
            else:
                extra += f'<p class="note">{escape("The test: " + lines)}</p>'
        if tests:
            tests = (
                '<div class="tests"><p class="note">The tests this claim reports, '
                f'as the findings number them:</p><ul class="tests">{tests}</ul></div>'
            )
        for i, g in enumerate(self.gaps, start=1):
            if cid in g.claims:
                extra += (
                    f'<p class="note">Affected by <a href="#gap-{i}">gap {i}</a> in '
                    f"the materials: {escape(g.missing)}</p>"
                )

        cross = [x for x in self.cross or () if cid in x.claim_ids]
        if cross:
            extra += (
                '<p class="note">Values printed here and in other claims:</p>'
                '<ul class="cross">'
                + "".join(self.cross_item(x, cid) for x in cross)
                + "</ul>"
            )

        is_open = " open" if state in ("dif", "nd") else ""
        untraced = ' data-untraced=""' if not fs else ""
        a = c.anchor
        return f"""
<details class="card st-{state}" id="card-{cid}"{is_open} data-type="{c.type.value}"
  data-section="{self.section_of(cid)}" data-order="{self.reading_order(cid)}"{untraced}
  data-claim-id="{escape(cid)}" data-claim-type="{c.type.value}">
  <summary>
    <span class="cid">{cid}</span>
    <span class="ctype">{TYPE_LABEL[c.type]}</span>
    <span class="chips">{chips}</span>
    <span class="cquote">{self.quoted(a)}</span>
  </summary>
  <div class="card-body">
    <p class="where-line"><button type="button" class="to-text" data-cid="{cid}">Show in text</button></p>
    {tests}
    {self.finding_rows(fs)}
    {extra}
    <div class="reviews">{self.review_notes(cid, fs)}</div>
  </div>
</details>"""

    def cross_item(self, x: CrossFinding, here: str | None = None) -> str:
        """A cross-claim finding: its status, summary, the rules that joined
        the values, and each value's place, linked to the other claims. On a
        claim's card (``here``), it links to the group's card; on the group's
        own card, it is the finding the outcome buttons filter."""
        rules = ", ".join(RULE_LABEL[r] for r in x.rules)
        places = "; ".join(
            (
                cid
                if cid == here
                else f'<a href="#card-{cid}" class="idlink '
                f'st-{self.claim_state(cid)}">{cid}</a>'
            )
            + f": “{escape(a.quote)}” ({escape(loc(a, self.text))})"
            for cid, a in crosscheck.quotes(x)
        )
        if here is not None:
            return (
                f'<li class="{STATUS_CLASS[x.status]}"><a class="idlink" '
                f'href="#card-{self.xid[x.id]}">{self.xid[x.id]}</a> {chip(x.status)} '
                f"{escape(x.summary)}</li>"
            )
        return (
            f'<li class="finding {STATUS_CLASS[x.status]}" data-cross-id="{escape(x.id)}" '
            f'data-status="{x.status.value}" data-key="{RANK[x.status]}">'
            f"<p>{places}</p>"
            f'<p class="why">Joined because {rules}; confirmed: {escape(x.reason)}</p>'
            f"{self.reviewer_line(x)}</li>"
        )

    def passage_card(self, n: _Passage) -> str:
        """A passage not counted as a claim: where it is, why it was set
        aside, and the claims it repeats (decision 0030)."""
        e = n.exclusion
        repeats = ", ".join(
            f'<a class="idlink st-{self.claim_state(r)}" href="#card-{r}">{r}</a>'
            for r in e.restates
            if r in self.claims
        )
        repeats = f'<p class="note">Repeats {repeats}.</p>' if repeats else ""
        p = self.paras[e.paragraph]
        quote = self.with_equations(e.quote, p.section, p.number, n.start)
        return f"""
<details class="card st-nc" id="card-{n.id}" data-type="notclaim" data-notclaim=""
  data-section="{self.para_order(e.paragraph)[0].major}" data-order="{n.order}">
  <summary>
    <span class="cid">{n.id}</span>
    <span class="ctype">Passage</span>
    <span class="chips"><span class="chip nc">Not a claim</span></span>
    <span class="cquote">{quote}</span>
  </summary>
  <div class="card-body">
    <p class="where-line"><button type="button" class="to-text" data-cid="{n.id}">Show in text</button></p>
    <p class="note">Not counted as a claim: {escape(e.reason)}. Check that it
      should not be one.</p>
    {repeats}
  </div>
</details>"""

    def cross_card(self, x: CrossFinding) -> str:
        """Values printed for one thing in several claims, compared
        (decision 0030); placed after the first claim it involves."""
        first = min(x.claim_ids, key=self.reading_order)
        return f"""
<details class="card xcard st-{STATUS_CLASS[x.status]}" id="card-{self.xid[x.id]}"
  {" open" if x.status is Status.DIFFERS else ""} data-type="across"
  data-section="{self.section_of(first)}" data-order="{self.reading_order(first)}.5">
  <summary>
    <span class="cid">{self.xid[x.id]}</span>
    <span class="ctype">Across claims</span>
    <span class="chips">{chip(x.status)}</span>
    <span class="cquote">{escape(x.summary)}</span>
  </summary>
  <div class="card-body">
    <ul class="cross">{self.cross_item(x)}</ul>
  </div>
</details>"""

    # --- Manuscript column ----------------------------------------------------

    def marked(self, key: str) -> str:
        """The paragraph's text, exactly as extracted, with each claim marked.

        The claim labels added inside it are marked ``data-not-text`` so the
        review page counts characters in the extracted text alone.
        """
        p = self.paras[key]
        spans = sorted(
            [
                (a.char_start, a.char_end, cid, self.claim_state(cid))
                for cid, k in self.claim_para.items()
                if k == key and (a := self.claims[cid].anchor)
            ]
            + [
                (n.start, n.end, n.id, "nc")
                for n in self.passages
                if n.exclusion.paragraph == key
            ]
        )
        out, pos = [], 0
        for s, e, cid, state in spans:
            # overlapping claims: the later one is marked from where the other ends
            s = max(s, pos)
            if s >= e:
                continue
            out.append(self.with_equations(p.text[pos:s], p.section, p.number, pos))
            out.append(
                f'<a class="mark st-{state}" href="#card-{cid}" '
                f'data-cid="{cid}">{self.with_equations(p.text[s:e], p.section, p.number, s)}'
                f"<sup data-not-text>{cid}</sup></a>"
            )
            pos = e
        out.append(self.with_equations(p.text[pos:], p.section, p.number, pos))
        return (
            f'<span class="ms-text" data-section="{escape(p.section)}" '
            f'data-paragraph="{p.number}">{"".join(out)}</span>'
        )

    def manuscript(self) -> tuple[str, str]:
        """The list of sections and the whole paper as one text.

        Each major section is a heading (``id="sec-N"``); its subheadings
        and paragraphs follow. Paragraphs outside the audit are greyed, and a
        heading with nothing audited under it says so.
        """
        rail, text = [], []
        na = ' <span class="na">not audited</span>'
        n_claims = Counter(self.section_of(cid) for cid in self.claim_para)
        for m, keys in sorted(self.by_major.items()):
            title = self.sections.title(Place(m, 0))
            audited = any(k in self.audited for k in keys)
            rail.append(
                f'<li><a href="#sec-{m}" data-sec="{m}"'
                f"{'' if audited else ' class=unaudited'}>{escape(title)}"
                f'<span class="rn">{n_claims[m] or ""}</span></a></li>'
            )
            text.append(
                f'<h2 class="ms-major" id="sec-{m}" data-sec="{m}">{escape(title)}'
                f"{'' if audited else na}</h2>"
            )
            under: dict[str, bool] = {}  # is anything under each subheading audited
            for k in keys:
                h = self.para_heading(k)
                under[h] = under.get(h, False) or k in self.audited
            heading = None
            for k in keys:
                h = self.para_heading(k)
                grey = "" if k in self.audited else " unaudited"
                if self.is_heading(
                    k
                ):  # a heading that holds a claim is shown as the heading
                    text.append(
                        f'<h3 class="ms-h ms-claim{grey}">{self.marked(k)}</h3>'
                    )
                    heading = h
                    continue
                if h and h != heading:
                    text.append(
                        f'<h3 class="ms-h">{escape(h)}'
                        f"{na if audited and not under[h] else ''}</h3>"
                    )
                heading = h
                text.append(
                    f'<p class="ms-p{grey}" id="p-{escape(k)}"><span class="pnum" '
                    f"data-not-text>{escape(k)}</span>{self.marked(k)}</p>"
                )
        return "".join(rail), "".join(text)

    def claims_pane(self) -> str:
        """Every card in reading order, under its section's name, after the
        key to the review marks: each claim's, each passage not counted as a
        claim, and each group of values across claims, after its first claim
        (decision 0030)."""
        cards = [
            ((self.reading_order(cid), 0), self.section_of(cid), self.card(cid))
            for cid in self.claims
        ]
        cards += [
            (
                (n.order, 0),
                self.para_order(n.exclusion.paragraph)[0].major,
                self.passage_card(n),
            )
            for n in self.passages
        ]
        for x in self.cross or ():
            first = min(x.claim_ids, key=self.reading_order)
            order = (self.reading_order(first), int(self.xid[x.id][1:]))
            cards.append((order, self.section_of(first), self.cross_card(x)))
        out, last = [REVIEW_KEY], None
        for _, m, card in sorted(cards, key=lambda t: t[0]):
            if m != last:
                out.append(
                    f'<h3 class="sec-h" data-sec="{m}">'
                    f"{escape(self.sections.title(Place(m, 0)))}</h3>"
                )
                last = m
            out.append(card)
        return "".join(out)

    # --- Summary and filters ------------------------------------------------

    def review_line(self) -> str:
        """Reviews and responses, counted apart: the filters use the computed
        statuses."""
        rs = self.reviews.values()
        if not (
            self.reviews or self.orphans or self.responses or self.response_orphans
        ):
            return ""
        confirmed = sum(
            r.applies and r.entry.operation is review.Operation.CONFIRM for r in rs
        )
        changed = sum(
            r.applies and r.entry.operation is review.Operation.OVERRIDE for r in rs
        )
        stale = sum(r.stale for r in rs) + sum(r.stale for r in self.responses.values())
        parts = []
        if confirmed:
            parts.append(f"{plural(confirmed, 'finding')} confirmed")
        if changed:
            parts.append(f"{plural(changed, 'finding')} given another status")
        if self.responses:
            parts.append(f"{plural(len(self.responses), 'claim')} with a response")
        if stale:
            parts.append(f"{plural(stale, 'review')} needing re-review")
        if gone := len(self.orphans) + len(self.response_orphans):
            parts.append(f"{plural(gone, 'review')} of items no longer in the record")
        return (
            f'<p class="uncovered">Review: {"; ".join(parts)}. Filters use the '
            "computed outcome.</p>"
        )

    def filters(self) -> str:
        """A button per outcome, with how many findings have it (claims not
        traced and passages not counted as claims, as two more outcomes); a
        menu of claim types, with groups of values across claims as one."""
        by_status = Counter(f.status for f in self.rec.findings)
        by_status.update(x.status for x in self.cross or ())
        untraced = [c for c in self.rec.claims if not self.findings.get(c.id)]
        kinds = sorted(
            {
                {
                    Trace.VIA_DEPENDENCIES: "interpretation",
                    Trace.DEFERRED: "citation",
                }.get(c.trace, "pending")
                for c in untraced
            }
        )
        buttons = [
            (
                st.value,
                STATUS_CLASS[st],
                STATUS_LABEL[st],
                by_status[st],
                f' title="{STATUS_MEANING[st]}"',
            )
            for st in STATUS_LABEL  # in a fixed order, not by count or severity
            if by_status.get(st)
        ]
        if untraced:
            buttons.append(
                (
                    "untraced",
                    "nt",
                    "Not traced",
                    len(untraced),
                    f' title="{escape(", ".join(kinds))}"',
                )
            )
        if self.passages:
            buttons.append(("notclaim", "nc", "Not a claim", len(self.passages), ""))
        pills = "".join(
            f'<button type="button" class="pill {cls}" data-out="{value}" '
            f'aria-pressed="true"{title}>{label} <b>{n}</b></button>'
            for value, cls, label, n, title in buttons
        )
        by_type = Counter(c.type for c in self.rec.claims)
        types = "".join(
            f'<label><input type="checkbox" name="type" value="{t.value}" checked> '
            f'{TYPE_LABEL[t]} <span class="fn">{by_type[t]}</span></label>'
            for t in TYPE_ORDER
            if by_type.get(t)
        )
        if self.cross:
            types += (
                '<label><input type="checkbox" name="type" value="across" checked> '
                f'Across claims <span class="fn">{len(self.cross)}</span></label>'
            )
        return (
            f'<span class="pills" title="Findings with each outcome; click to '
            f'show or hide">{pills}</span><span class="dd" id="typedd"><button '
            f'type="button" aria-haspopup="true">Claim types ▾</button><span '
            f'class="menu">{types}</span></span>'
        )

    def data(self) -> dict[str, dict[str, str]]:
        """What the page's script needs about each card: its quote, type,
        and outcome, shown when an ID is pointed at."""
        return (
            {
                cid: {
                    "quote": c.anchor.quote,
                    "type": TYPE_LABEL[c.type],
                    "state": self.claim_state(cid),
                }
                for cid, c in self.claims.items()
            }
            | {
                n.id: {"quote": n.exclusion.quote, "type": "Not a claim", "state": "nc"}
                for n in self.passages
            }
            | {
                self.xid[x.id]: {
                    "quote": x.summary,
                    "type": "Across claims",
                    "state": STATUS_CLASS[x.status],
                }
                for x in self.cross or ()
            }
        )

    def by_section(self) -> str:
        """A table of outcomes by section, counted as the buttons count them
        (decision 0030)."""
        rows: dict[int, Counter] = {}
        for f in self.rec.findings:
            rows.setdefault(self.section_of(f.claim_id), Counter())[f.status] += 1
        for x in self.cross or ():
            first = min(x.claim_ids, key=self.reading_order)
            rows.setdefault(self.section_of(first), Counter())[x.status] += 1
        for cid in self.claims:
            row = rows.setdefault(self.section_of(cid), Counter())
            row["claims"] += 1
            if not self.findings.get(cid):
                row["untraced"] += 1
        for n in self.passages:
            m = self.para_order(n.exclusion.paragraph)[0].major
            rows.setdefault(m, Counter())["notclaim"] += 1
        cols = [("claims", "Claims"), *((st, STATUS_LABEL[st]) for st in STATUS_LABEL)]
        cols += [("untraced", "Not traced"), ("notclaim", "Not a claim")]
        total = sum(rows.values(), Counter())
        cols = [(k, name) for k, name in cols if total[k]]

        def line(name: str, row: Counter, tag: str = "td") -> str:
            return (
                f"<tr><th scope=row>{escape(name)}</th>"
                + "".join(f"<{tag}>{row[k] or ''}</{tag}>" for k, _ in cols)
                + "</tr>"
            )

        body = "".join(
            line(self.sections.title(Place(m, 0)), rows[m]) for m in sorted(rows)
        )
        head = "".join(f"<th scope=col>{escape(name)}</th>" for _, name in cols)
        return (
            '<table class="by-section"><caption>Outcomes by section: claims, '
            "findings, and passages, counted as the buttons in Claims count "
            f"them</caption><thead><tr><th></th>{head}</tr></thead><tbody>{body}"
            f"</tbody><tfoot>{line('All', total)}</tfoot></table>"
            + self.unverifiable_kinds()
        )

    def unverifiable_kinds(self) -> str:
        """The findings not verifiable, counted by kind of reason (decision
        0032): which ones a reader judges, which the audit could still do,
        which need more materials, and which no materials could show."""
        kinds = Counter(f.unverifiable for f in self.rec.findings if f.unverifiable)
        if not kinds:
            return ""
        parts = [
            f"{kinds[k]} {UNVERIFIABLE_LABELS[k].lower()}"
            for k in Unverifiable
            if kinds[k]
        ]
        return (
            f'<p class="note">Of the {sum(kinds.values())} not verifiable: '
            f"{'; '.join(parts)}.</p>"
        )


def unsupported(c: Claim) -> bool:
    """Whether a claim states no support at all, and so has nothing to trace."""
    return c.type is ClaimType.NO_STATED_SUPPORT and c.trace is Trace.PENDING


def chip(status: Status, text: str | None = None) -> str:
    return (
        f'<span class="chip {STATUS_CLASS[status]}" title="{STATUS_MEANING[status]}">'
        f"{escape(text or STATUS_LABEL[status])}</span>"
    )


def loc(anchor, text: ManuscriptText) -> str:
    """Where an anchor points, in a few words; ``text`` names the pages."""
    if anchor.kind == "manuscript":
        page = text.name(anchor.page).replace("page", "p.", 1) if anchor.page else ""
        page = f" · {page}" if page else ""
        return f"{anchor.section} ¶{anchor.paragraph}{page}"
    if anchor.kind == "code":
        lines = (
            f"{anchor.line_start}"
            if anchor.line_start == anchor.line_end
            else f"{anchor.line_start}–{anchor.line_end}"
        )
        at = f" @ {anchor.commit}" if anchor.commit else ""
        return f"{anchor.file.removeprefix('code/')}:{lines}{at}"
    if anchor.kind == "output":
        at = f" @ {anchor.commit}" if anchor.commit else ""
        return f"{anchor.file.removeprefix('code/')}, output of code cell {anchor.cell}{at}"
    parts = [anchor.file.removeprefix("data/")]
    if anchor.field:
        parts.append(anchor.field)
    return " · ".join(parts)


def evidence(o: Observation, page: _Page) -> str:
    a = o.anchor
    text = page.text
    if a.kind in ("code", "output"):
        body = f'<pre class="code"><code>{escape(a.quote)}</code></pre>'
    elif a.kind == "manuscript":
        body = f'<blockquote class="msq">{page.quoted(a)}</blockquote>'
    else:
        rows = [
            ("Value", a.quote),
            ("Selection", a.selection),
            ("How obtained", a.derivation),
            ("Derivation", a.produced_by.script if a.produced_by else None),
        ]
        body = (
            '<dl class="dq">'
            + "".join(f"<dt>{k}</dt><dd>{escape(v)}</dd>" for k, v in rows if v)
            + "</dl>"
        )
    return (
        f'<li class="ev"><div class="ev-head"><span class="src src-{o.source.value}">'
        f"{SOURCE_LABEL[o.source]}</span>"
        f'<span class="where">{escape(loc(a, text))} · {OBTAINED_LABEL[o.obtained.value]}</span>'
        f'</div><p class="stmt">{escape(o.statement)}</p>{body}</li>'
    )


def row_key(f: Finding) -> str:
    name = f.facet.value if f.facet else "whole claim"
    return f"{name} · {f.scope}" if f.scope else name


def row_labels(fs: list[Finding]) -> dict[str, tuple[str, str]]:
    """Each row's short name and its scope: the facet's name, numbered when
    the facet has several scopes (quantity 1, quantity 2)."""
    keys = list(dict.fromkeys(row_key(f) for f in fs))
    scope = {row_key(f): f.scope or "" for f in fs}
    facet = {row_key(f): f.facet.value if f.facet else "whole claim" for f in fs}
    n = Counter(facet.values())
    seen: Counter[str] = Counter()
    out = {}
    for k in keys:
        seen[facet[k]] += 1
        name = f"{facet[k]} {seen[facet[k]]}" if n[facet[k]] > 1 else facet[k]
        out[k] = (name, scope[k])
    return out


def row_review(states: list[str]) -> str:
    """A row's review mark from its findings' (:data:`REVIEW_MARK` keys)."""
    if "stale" in states:
        return "stale"
    if all(s == "none" for s in states):
        return "none"
    if "none" in states:
        return "part"
    return "over" if "over" in states else "ok"


def cells(fs: list[Finding]) -> str:
    """What each source says across a row's findings: the least consistent
    status among those that cite it, or silent, or nothing."""
    out = []
    for s in TABLE_SOURCES:
        states = []
        for f in fs:
            if s in {o.source for o in f.observations}:
                states.append(f.status)
            elif s in f.not_described_in:
                states.append("silent")
        if "silent" in states:
            out.append('<span class="cell nd-silent">silent</span>')
        elif states:
            st = min(states, key=RANK.get)
            out.append(
                f'<span class="cell {STATUS_CLASS[st]}" title="{STATUS_MEANING[st]}">'
                f"{STATUS_LABEL[st].lower()}</span>"
            )
        else:
            out.append('<span class="cell none">·</span>')
    return "".join(out)


def why_unverifiable(f: Finding) -> str:
    """For a finding not verifiable, the kind of reason (decision 0032), and
    the reason itself when the summary does not already say it."""
    if f.unverifiable is None:
        return ""
    reason = (f.reason or "").strip()
    more = f": {escape(reason)}" if reason and reason not in f.summary else ""
    return f'<p class="why-nv">{UNVERIFIABLE_LABELS[f.unverifiable]}{more}</p>'


def off_line(f: Finding) -> str:
    """The stated values that do not agree with what was found, in bold."""
    off = [c for c in f.comparisons if not c.agrees()]
    if not off:
        return ""
    items = "; ".join(f"<b>{escape(c.values_text())}</b>" for c in off)
    return f'<p class="off">Do not agree: {items}</p>'


def basis_line(f: Finding) -> str:
    if f.basis is None:
        return ""
    tol = f" · tolerance: {escape(f.tolerance_text)}" if f.tolerance_text else ""
    return f'<p class="basis">Compared by {BASIS_LABEL[f.basis.value]}{tol}</p>'


def effect_key(f: Finding) -> int:
    """For "order by potential effect": issues first, by effect then status."""
    return (
        (f.status is Status.CONSISTENT) * 100
        + EFFECT_RANK[f.effect.value] * 10
        + RANK[f.status]
    )


def _coverage(
    page: _Page, checks: status.Checks | None, exclusions: Sequence[Exclusion] | None
) -> str:
    if checks is None or checks.record_digest != status.digest(page.rec):
        return ""
    if checks.uncovered is None or checks.items is None:
        return ""
    where = "a claim or a quoted piece of evidence"
    if exclusions is not None:
        where = (
            "a claim, a quoted piece of evidence, or one of the "
            f"{plural(len(exclusions), 'passage')} marked <em>Not a claim</em>, "
            "each with its reason"
        )
    if checks.uncovered == 0:
        text = (
            f"Coverage: all {checks.items} numbers, comparison words, and test names "
            f"in the audited text are inside {where}."
        )
    else:
        text = (
            f"Coverage: {checks.uncovered} of {checks.items} numbers, comparison "
            f"words, and test names in the audited text are not inside {where}."
        )
    return f'<p class="uncovered">{text}</p>'


def _absent(absent: Sequence[str]) -> str:
    """The files the code reads that are neither shared nor made by it."""
    if not absent:
        return ""
    names = ", ".join(escape(n) for n in absent[:10])
    more = f", and {len(absent) - 10} more" if len(absent) > 10 else ""
    return (
        f'<p class="note">The code reads {plural(len(absent), "file")} that '
        f"are not in the materials and that it does not make itself: {names}"
        f"{more} (listed in {materials.LIST.as_posix()}, with where each is "
        "read).</p>"
    )


def _gaps(page: _Page, absent: Sequence[str] = ()) -> str:
    """What the audit could not run or check from the materials given, and
    the files the code reads that are not there."""
    if not page.gaps:
        return (
            '<p class="uncovered">What could not be checked: no gaps in the materials listed in the '
            f"manifest ({settings.MANIFEST}).</p>" + _absent(absent)
        )
    rows = []
    for i, g in enumerate(page.gaps, start=1):
        links = " ".join(
            f'<a class="idlink st-{page.claim_state(c)}" href="#card-{c}">{c}</a>'
            for c in g.claims
            if c in page.claims
        )
        rows.append(
            f'<li id="gap-{i}"><span class="pnum">{i}</span>{escape(g.missing)}'
            + (
                f' <span class="why">Instead: {escape(g.instead)}</span>'
                if g.instead
                else ""
            )
            + (f" {links}" if links else "")
            + "</li>"
        )
    return f"""<section id="gaps"><h3>What could not be checked</h3>
    <p class="note">{plural(len(page.gaps), "gap")} in the materials: what the audit could not run or check from what the authors shared.</p>
    <ol class="excl">{"".join(rows)}</ol>{_absent(absent)}
  </section>"""


def _cross_line(page: _Page) -> str:
    """A line saying how many groups of values across claims were compared
    and how many differ, or that they are not compared yet."""
    if page.cross is None:
        text = (
            "not compared yet; the crosscheck step waits for an answer for this record"
        )
    elif not page.cross:
        text = "no groups of values to compare"
    else:
        n, dif = len(page.cross), sum(x.status is Status.DIFFERS for x in page.cross)
        cards = "card X1" if n == 1 else f"cards X1–X{n}"
        text = (
            f"{plural(n, 'group')} compared ({cards} in Claims); "
            f"{dif or 'none'} {'differs' if dif == 1 else 'differ'}"
        )
    return f'<p class="uncovered">Values across claims: {text}.</p>'


LINK_LABEL = {
    graph.Kind.CLAIM_INSIDE_NODE: "inside the node's quote",
    graph.Kind.NODE_INSIDE_CLAIM: "holds the node's quote",
    graph.Kind.PARTIAL: "overlaps it in part",
}


TREE = ("addresses", "supports", "opposes", "grounds", "follows")
"""Relations drawn as nesting in a claim graph: the node they start from
sits under the node they point to (Evidence under the Claim it supports)."""
LETTER = {"Question": "Q", "Claim": "C", "Evidence": "E", "Study": "S",
          "Protocol": "P", "Request": "R", "SourceDocument": "D"}  # fmt: skip
MEANING = {
    "Question": "what the paper asks",
    "Claim": "a statement the paper puts forward, such as a conclusion drawn from results",
    "Hypothesis": "an answer the paper proposes and tests",
    "Alternative": "a rival account the paper weighs",
    "Evidence": "one observation, from a figure panel or an analysis, that bears on a claim",
    "Check": "a control or check",
    "Cited": "a result from another paper",
    "Study": "an experiment, or a group of participants",
    "Protocol": "a method",
    "Request": "a call for further work",
    "SourceDocument": "a paper: this one, or one it cites",
}  # fmt: skip
"""What each MIRA type, and each subtype the claim-graphs format uses, is,
for the key above a graph's tree."""


def _label(n: graph.Node) -> str:
    """A node's kind as the tree names it: its subtype, if it has one."""
    if n.subtype:
        return (
            f'<span class="nty" title="MIRA type: {escape(n.type)}">'
            f"{escape(n.subtype)}</span>"
        )
    return f'<span class="nty">{escape(n.type)}</span>'


def _key(g: graph.Graph) -> str:
    """What the letters of a graph's node IDs stand for, as the graph uses
    them, with how many nodes of each kind it has."""
    order = {t: k for k, t in enumerate(graph.NODE_TYPES)}
    kinds: dict[tuple[str, str, str], int] = {}
    for n in g.nodes:
        m = re.match(r"[A-Za-z]+", n.id)
        k = (m.group() if m else "", n.type, n.subtype)
        kinds[k] = kinds.get(k, 0) + 1
    items = []
    for (letter, kind, sub), count in sorted(
        kinds.items(), key=lambda x: (order.get(x[0][1], len(order)), x[0])
    ):
        name = f"{sub} ({kind})" if sub else kind
        meaning = MEANING.get(sub or kind, "")
        items.append(
            f'<li><span class="nid t{LETTER.get(kind, "D")}">{escape(letter)}</span> '
            f"<b>{escape(name)}</b>{': ' + meaning if meaning else ''} "
            f'<span class="why">({count})</span></li>'
        )
    return f'<ul class="nkey">{"".join(items)}</ul>'


def _slug(node_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "-", node_id)


def _node_ref(i: int, n: graph.Node | None, node_id: str) -> str:
    """A link to another node of graph ``i``, marked when its quote was not
    found, since the claims under it are then unknown."""
    if n is None:
        return f'{escape(node_id)} <span class="why">(not in the graph)</span>'
    ref = (
        f'<a class="idlink" href="#graph-{i}-{escape(_slug(n.id))}">'
        f"{escape(n.subtype or n.type)} {escape(n.id)}</a>"
    )
    if n.not_found and not n.links:
        ref += ' <span class="why">(its quote was not found)</span>'
    return ref


def _node_links(page: _Page, n: graph.Node) -> str:
    """The claims a node's quotes are linked to, each in its status colour,
    or why none is; and any quote not found."""
    parts = []
    for cid, kind in dict.fromkeys((k.claim, k.kind) for k in n.links):
        if cid in page.claims:
            parts.append(
                f'<a class="idlink st-{page.claim_state(cid)}" href="#card-{cid}">'
                f'{cid}</a> <span class="why">{LINK_LABEL[kind]}</span>'
            )
    if n.paper:
        parts.append('<span class="why">the paper itself</span>')
    elif not n.quotes:
        parts.append('<span class="why">the node quotes no text of the paper</span>')
    elif not n.links and n.places:
        parts.append('<span class="why">no claim in the text it quotes</span>')
    parts += [
        f'<span class="flag">quote not found in the paper:</span> <q>{escape(q)}</q>'
        for q in n.not_found
    ]
    return " · ".join(parts)


def _tree(page: _Page, i: int, g: graph.Graph) -> str:
    """Graph ``i``'s nodes as a tree built from its own edges (:data:`TREE`).

    A node under several others is drawn in full the first time and named,
    with a link back, after that; nodes in a loop with no top are drawn
    after the rest. Other edges, and those naming a node the graph does not
    have, are listed on the nodes at both ends. Each row carries its depth,
    and a node drawn in full with nodes under it, a button that folds its
    branch (the page's script folds the tree to two levels and opens the
    branches a link points into).
    """
    by_id = {n.id: n for n in g.nodes}
    kids: dict[str, list[tuple[str, str]]] = {}
    has_parent: set[str] = set()
    other: dict[str, list[str]] = {}
    for e in g.edges:
        if e.relation in TREE and e.subject in by_id and e.object in by_id:
            kids.setdefault(e.object, []).append((e.relation, e.subject))
            has_parent.add(e.subject)
            continue
        if e.subject in by_id:
            other.setdefault(e.subject, []).append(
                f'<span class="why">{escape(e.relation)}:</span> '
                + _node_ref(i, by_id.get(e.object), e.object)
            )
        if e.object in by_id:
            back = graph.RELATIONS.get(e.relation, f"{e.relation} (from)")
            other.setdefault(e.object, []).append(
                f'<span class="why">{escape(back)}:</span> '
                + _node_ref(i, by_id.get(e.subject), e.subject)
            )
    drawn: set[str] = set()
    rows: list[str] = []

    def draw(nid: str, rel: str | None, depth: int) -> None:
        n = by_id[nid]
        first = nid not in drawn
        drawn.add(nid)
        key = f"{i}:{n.id}"
        rel_text = (
            f'<span class="nrel" title="this node {escape(rel)} the one it is under">'
            f"{escape(rel)} \u2191</span> "
            if rel
            else ""
        )
        where = (
            f'<span class="nwhere" title="{escape("; ".join(n.places))}">'
            f"{escape('; '.join(n.places))}</span>"
            if first and n.places
            else ""
        )
        if first:
            body = (
                f"{_label(n)} {escape(n.text)}{where}"
                f'<span class="nlinks">{_node_links(page, n)}</span>'
                + "".join(f'<span class="nedge">{x}</span>' for x in other.get(nid, ()))
            )
            ident = f' id="graph-{i}-{escape(_slug(n.id))}"'
        else:
            body = (
                f'{_label(n)} <a class="idlink" '
                f'href="#graph-{i}-{escape(_slug(n.id))}">shown above</a>'
            )
            ident = ""
        fold = (
            '<button type="button" class="ntog" aria-expanded="true" '
            'title="Hide or show the nodes under this one">\u25be</button>'
            if first and kids.get(nid)
            else '<span class="ntog"></span>'
        )
        rows.append(
            f'<div class="nrow" style="--d:{depth}" data-d="{depth}"{ident} '
            f'data-node="{escape(key)}">{fold}'
            f'<span class="nid t{LETTER.get(n.type, "D")}">{escape(n.id)}</span>'
            f'<span class="nbody">{rel_text}{body}</span></div>'
        )
        if first:
            for r, child in kids.get(nid, ()):
                draw(child, r, depth + 1)

    order = {t: k for k, t in enumerate(graph.NODE_TYPES)}
    tops = sorted(
        (n for n in g.nodes if n.id not in has_parent),
        key=lambda n: order.get(n.type, len(order)),
    )
    for n in tops:
        draw(n.id, None, 0)
    for n in g.nodes:
        if n.id not in drawn:
            draw(n.id, None, 0)
    return "".join(rows)


def _graphs(page: _Page, found: graph.Links | None) -> tuple[str, dict]:
    """The Claim graph tab: each graph as a tree, with the claims under each
    node (decision 0019); and, for the page's script, each node's text, the
    paragraphs its quotes are in, and its claims."""
    if found is None or not found.graphs:
        return "", {}
    out, data = [], {}
    for i, g in enumerate(found.graphs, start=1):
        tree = _tree(page, i, g)
        deepest = max((int(d) for d in re.findall(r'data-d="(\d+)"', tree)), default=0)
        levels = (
            " ".join(
                f'<button type="button" data-lv="{lv}">{lv}</button>'
                for lv in range(1, deepest + 1)
            )
            + f' <button type="button" data-lv="{deepest + 1}">all</button>'
        )
        linked = sum(1 for n in g.nodes if n.links)
        missing = sum(1 for n in g.nodes if n.not_found)
        unknown = g.unknown_ends()
        counts = [
            f"{plural(len(g.nodes), 'node')} of the paper's argument",
            f"{linked} linked to claims",
            plural(len(g.edges), "edge"),
        ]
        if missing:
            counts.append(f"{missing} with a quote not found")
        if unknown:
            counts.append(f"{plural(len(unknown), 'edge')} to a node not in the graph")
        out.append(
            f"""<section class="gsec" id="graph-{i}">
    <h3 class="sec-h">{escape(g.file)}</h3>
    <p class="sec-n">{"; ".join(counts)}</p>
    <details class="nabout"><summary>About this graph, and what the node letters stand for</summary>
    <p class="note">A map of the paper's argument made apart from this audit (MIRA, mira.science), kept in materials/{escape(g.file)}. A node sits under the node it supports, opposes, addresses, grounds, or follows, as the graph's own edges say; the edges are the graph maker's reading of the argument, not checked by this audit. Each node is linked to the claims whose quotes share text with its own. A quote is found only where the paper has the same words, ignoring case, spacing, and the style of quote marks and dashes. A quote from another version of the paper, or shortened with "…", is marked not found: its node is linked to no claim, and what rests on it is unknown here.</p>
    <p class="note">The node IDs are the graph's own and are not printed in the paper. The graph's maker gives each kind of node a letter and numbers them in the order it made them, which need not be the order of the text. Under each node is where in the paper it quotes; clicking the node marks that passage. The letters in this graph:</p>
    {_key(g)}
    </details>
    <p class="nlevels" hidden>Show levels: {levels}</p>
    <div class="tree">{tree}</div>
  </section>"""
        )
        for n in g.nodes:
            data[f"{i}:{n.id}"] = {
                "type": n.subtype or n.type,
                "text": n.text,
                "paragraphs": [
                    page.at_place[p] for p in n.places if p in page.at_place
                ],
                "claims": [c for c in dict.fromkeys(k.claim for k in n.links)],
            }
    return "\n".join(out), data


def _header(workspace: Path) -> tuple[str, str]:
    """The audit's header, and the page title taken from its first heading."""
    path = workspace / HEADER
    if path.is_file():
        header = path.read_text(encoding="utf-8")
        m = re.search(r"<h1[^>]*>(.*?)</h1>", header, re.DOTALL)
        title = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else workspace.name
        return header, f"{title} · Audit"
    name = escape(workspace.resolve().name)
    header = (
        f'<header class="top"><div class="eyebrow">Audit</div><h1>{name}</h1>'
        f'<p class="scope">Write this audit\'s own header in {HEADER}: the paper, '
        "what the audit covers, and where each material came from.</p></header>"
    )
    return header, f"{name} · Audit"


def render(workspace: Path) -> tuple[str, str]:
    """The report page for the workspace's reviewed record, as HTML, and the
    status paragraph in it."""
    path = workspace / RECORD
    if not path.is_file():
        raise FileNotFoundError(f"no record in {workspace}: {RECORD} is missing")
    draft = AuditRecord.model_validate_json(path.read_text(encoding="utf-8"))
    entries = review.load(workspace / review.LOG)
    paragraphs = read_paragraphs(workspace / PARAGRAPHS)
    sections = Sections(
        load_outline(workspace / OUTLINE),
        read_pages(workspace / TEXT),
        [(p.section, p.page) for p in paragraphs],
    )
    manifest = settings.load(workspace)
    page = _Page(
        draft,
        entries,
        paragraphs,
        sections,
        manifest.scope,
        read_text(workspace / TEXT),
        manifest.gaps,
    )
    page.add_cross(crosscheck.current(workspace, page.rec))
    page.cross_reviews, _ = review.current_cross(page.cross or (), entries)
    if (workspace / EQUATIONS_FILE).is_file():
        page.add_equations(
            json.loads((workspace / EQUATIONS_FILE).read_text(encoding="utf-8")),
            workspace / FOLDER,
        )

    absent = sorted(
        {
            r.name
            for r in materials.code_reads(workspace, manifest)
            if r.name and not r.found and not r.made
        }
    )
    checks = status.load_checks(workspace)
    standing = status.paragraph(draft, entries, checks=checks)
    exclusions = check.read_exclusions(workspace)
    page.add_passages(exclusions or ())
    coverage = _coverage(page, checks, exclusions)
    pending = sum(
        1 for c in page.rec.claims if c.trace is Trace.PENDING and not unsupported(c)
    )
    if coverage and pending:
        coverage = coverage.replace(
            "</p>", f" {plural(pending, 'claim')} not traced yet.</p>"
        )
    claimed = {page.section_of(cid) for cid in page.claims}
    uncovered = [t for i, t in enumerate(sections.majors) if i not in claimed]
    header, title = _header(workspace)
    footer = workspace / FOOTER
    traced = sum(1 for c in page.rec.claims if page.findings.get(c.id))
    rail, text = page.manuscript()
    tree, nodes = _graphs(page, graph.links(workspace, page.rec))

    html = TEMPLATE.read_text(encoding="utf-8")
    for k, v in {
        "{{TITLE}}": escape(title),
        "{{NAME}}": escape(title.removesuffix(" · Audit")),
        "{{COUNTS}}": f"{plural(len(page.rec.claims), 'claim')} · {traced} traced · "
        f"{plural(len(page.rec.findings), 'finding')}",
        "{{HEADER}}": header,
        "{{FOOTER}}": footer.read_text(encoding="utf-8") if footer.is_file() else "",
        "{{RAIL}}": rail,
        "{{TEXT}}": text,
        "{{KEY}}": KEY,
        "{{CARDS}}": page.claims_pane(),
        "{{FILTERS}}": page.filters(),
        "{{REVIEW_LINE}}": f'<p class="uncovered">{escape(standing)}</p>'
        + page.review_line(),
        "{{UNCOVERED}}": escape(", ".join(uncovered)) or "none",
        "{{COVERAGE}}": coverage,
        "{{GAPS}}": _gaps(page, absent),
        "{{CROSS}}": _cross_line(page),
        "{{BY_SECTION}}": page.by_section(),
        "{{GRAPH_TAB}}": (
            '<button role="tab" type="button" data-tab="graph" aria-selected="false">'
            "Claim graph</button>"
            if tree
            else ""
        ),
        "{{GRAPH}}": (
            f'<main class="view" id="graph"><h2 class="view-h">Claim graph</h2>{tree}</main>'
            if tree
            else ""
        ),
        "{{EQUATIONS}}": _json(page.pictures),
        "{{CLAIMS}}": _json(page.data()),
        "{{NODES}}": _json(nodes),
        "{{N_CLAIMS}}": str(len(page.rec.claims)),
        "{{N_TRACED}}": str(traced),
        "{{N_FINDINGS}}": str(len(page.rec.findings)),
    }.items():
        html = html.replace(k, v)
    return html, standing


def _json(value: object) -> str:
    """``value`` as JSON to put in a ``<script>`` element: ``</`` in text
    from the paper must not end the element."""
    return json.dumps(value).replace("</", "<\\/")


def write(workspace: Path) -> Path:
    """Render the report and write it to :data:`PAGE`; return its path. The
    status paragraph also goes in the workspace README."""
    out = workspace / PAGE
    html, standing = render(workspace)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    readme = workspace / "README.md"
    if readme.is_file():
        readme.write_text(
            status.update_block(readme.read_text(encoding="utf-8"), standing),
            encoding="utf-8",
        )
    return out
