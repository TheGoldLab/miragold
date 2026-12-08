# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""What the audit found, written for tools that read MIRA claim graphs (decision 0018).

MIRA (https://www.mira.science) is a draft standard for writing down the
argument a paper makes, as a graph of nodes. It has no node that says
whether a result was checked. :func:`write` exports one **Verification
record** per checked claim to :data:`EXPORT`, in JSON-LD: the claim's
quote, its findings with the evidence each cites, who drafted them, and
any reviewer's confirmation, override, or response. When the audit has a claim graph
(:mod:`miragold.graph`), each claim also names the graph's nodes it is
linked to, and how. It writes the content of the reviewed record in other
terms and adds nothing to it.

Which vocabulary term (MIRA's, PROV's, or miragold's own) each key stands
for is kept in one table, :data:`TERMS`, which is the export's JSON-LD
context. miragold writes no MIRA nodes: a node's label depends on its role
in the argument, which only a graph's author decides.

Outside the audit, a claim is named ``urn:miragold:<audit>:<claim>``,
from the short name in the manifest (``audit: id:``), for example
``urn:miragold:tone-learning-2026:R1.2.a``; a finding is named the same
way from its ID. Files are named by their path in ``materials/``; the
paper is also named by its DOI link, when the manifest gives its DOI
(``audit: doi:``).
"""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path, PurePosixPath
from typing import Any

from miragold import crosscheck, graph, review, settings, status
from miragold.report import RANK
from miragold.schema import (
    RECORD,
    AuditRecord,
    Claim,
    CodeAnchor,
    CrossFinding,
    DataAnchor,
    Drafter,
    DrafterKind,
    Finding,
    ManuscriptAnchor,
    Observation,
    OutputAnchor,
    Trace,
)

EXPORT = PurePosixPath("report/verification.jsonld")
"""Where :func:`write` puts the Verification records."""
TERMS = files(__package__) / "mira_terms.jsonld"
"""The table of terms: the JSON-LD context of every export."""


def terms() -> dict[str, Any]:
    """The table of terms, as the JSON-LD context it is."""
    return json.loads(TERMS.read_text(encoding="utf-8"))["@context"]


def claim_urn(audit_id: str, item_id: str) -> str:
    """A claim's or finding's name outside its audit (decision 0018, rule 3)."""
    return f"urn:miragold:{audit_id}:{item_id}"


def _agent(d: Drafter) -> dict[str, Any]:
    kind = "Person" if d.kind is DrafterKind.PERSON else "SoftwareAgent"
    out: dict[str, Any] = {"@type": kind, "name": d.name}
    if d.model_id:
        out["modelId"] = d.model_id
    if d.stage:
        out["stage"] = d.stage
    return out | {"date": d.date.isoformat()}


def _evidence(o: Observation) -> dict[str, Any]:
    a = o.anchor
    out: dict[str, Any] = {
        "source": str(o.source),
        "obtained": str(o.obtained),
        "statement": o.statement,
        "quote": a.quote,
        "file": a.file,
    }
    if isinstance(a, ManuscriptAnchor):
        out |= {"section": a.section, "paragraph": a.paragraph}
        if a.page is not None:
            out["page"] = a.page
    elif isinstance(a, CodeAnchor):
        out["lines"] = f"{a.line_start}-{a.line_end}"
        if a.commit:
            out["commit"] = a.commit
    elif isinstance(a, OutputAnchor):
        out["cell"] = a.cell
        if a.commit:
            out["commit"] = a.commit
    elif isinstance(a, DataAnchor):
        out |= {k: v for k, v in (("field", a.field), ("selection", a.selection)) if v}
    if o.values:
        out["values"] = [v.model_dump(mode="json", exclude_none=True) for v in o.values]
    return out


def _review(r: review.Review | None) -> dict[str, Any] | None:
    """The review in force on an item: what was done, by whom, when, and why."""
    if r is None:
        return None
    e = r.entry
    out: dict[str, Any] = {
        "action": str(e.operation),
        "reviewer": {"@type": "Person", "name": e.reviewer},
        "date": e.date.isoformat(),
    }
    if e.reason is not None:
        out["reason"] = e.reason
    if e.status is not None:
        out["status"] = str(e.status)
    if e.unverifiable is not None:
        out["unverifiable"] = str(e.unverifiable)
    if r.stale:
        out["stale"] = True
    return out


def _finding(
    f: Finding, record: AuditRecord, audit_id: str, r: review.Review | None
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "@id": claim_urn(audit_id, f.id),
        "status": str(f.status),
        "summary": f.summary,
    }
    for key, value in (
        ("facet", f.facet),
        ("scope", f.scope),
        ("basis", f.basis),
        ("reason", f.reason),
        ("unverifiable", f.unverifiable),
    ):
        if value is not None:
            out[key] = str(value)
    out["effect"] = str(f.effect)
    if f.not_described_in:
        out["notDescribedIn"] = [str(s) for s in f.not_described_in]
    out["evidence"] = [_evidence(o) for o in f.observations]
    out["draftedBy"] = _agent(record.drafter_of(f))
    if (o := _review(r)) is not None:
        out["review"] = o
    return out


def _cross(x: CrossFinding, audit_id: str, r: review.Review | None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "@id": claim_urn(audit_id, x.id),
        "status": str(x.status),
        "summary": x.summary,
        "reason": x.reason,
        "claims": [claim_urn(audit_id, c) for c in x.claim_ids],
    }
    if (o := _review(r)) is not None:
        out["review"] = o
    return out


def _verification(
    c: Claim,
    record: AuditRecord,
    audit_id: str,
    findings: list[Finding],
    reviews: dict[str, review.Review],
    response: review.Review | None,
    cross: list[dict[str, Any]],
    nodes: list[tuple[graph.Graph, graph.Node, graph.Kind]],
) -> dict[str, Any]:
    urn = claim_urn(audit_id, c.id)
    a = c.anchor
    claim: dict[str, Any] = {
        "@id": urn,
        "claimType": str(c.type),
        "quote": a.quote,
        "section": a.section,
        "paragraph": a.paragraph,
    }
    if a.page is not None:
        claim["page"] = a.page
    for key, ids in (("dependsOn", c.depends_on), ("restates", c.restates)):
        if ids:
            claim[key] = [claim_urn(audit_id, i) for i in ids]
    if c.citations:
        claim["citations"] = list(c.citations)
    if nodes:
        claim["nodes"] = [
            {"graph": g.file, "node": n.id, "nodeType": n.type, "link": str(k)}
            for g, n, k in nodes
        ]
    out: dict[str, Any] = {
        "@id": f"{urn}#verification",
        "@type": "Verification",
        "audit": f"urn:miragold:{audit_id}",
        "claim": claim,
        "status": str(min((f.status for f in findings), key=RANK.__getitem__)),
        "findings": [
            _finding(f, record, audit_id, reviews.get(f.id)) for f in findings
        ],
    }
    if (o := _review(response)) is not None:
        out["response"] = o
    if cross:
        out["crossChecks"] = cross
    return out


def export(workspace: Path) -> dict[str, Any]:
    """The workspace's Verification records, as a JSON-LD document.

    One record for each claim with findings, from the reviewed record (the
    draft with the review log applied). A reviewer's confirmation or
    override is given beside the computed status, as the report gives it,
    and a claim's latest response beside the claim.
    """
    manifest = settings.load(workspace)
    if manifest.audit_id is None:
        raise ValueError(
            f"Give the audit a short name first: in {settings.MANIFEST}, under "
            "audit:, add a line such as id: tone-learning-2026 (lowercase letters "
            "and digits joined by hyphens). It names the audit's claims outside "
            "it. Then run miragold export again."
        )
    audit_id = manifest.audit_id
    path = workspace / RECORD
    if not path.is_file():
        raise FileNotFoundError(f"no record in {workspace}: {RECORD} is missing")
    draft = AuditRecord.model_validate_json(path.read_text(encoding="utf-8"))
    entries = review.load(workspace / review.LOG)
    record = review.apply(draft, entries).record
    reviews, _ = review.current(record, entries)
    responses, _ = review.responses(record, entries)
    found = crosscheck.current(workspace, record) or ()
    linked = graph.by_claim(graph.links(workspace, record))
    cross_reviews, _ = review.current_cross(found, entries)

    by_claim: dict[str, list[Finding]] = {}
    for f in record.findings:
        by_claim.setdefault(f.claim_id, []).append(f)
    cross: dict[str, list[dict[str, Any]]] = {}
    for x in found:
        entry = _cross(x, audit_id, cross_reviews.get(x.id))
        for cid in x.claim_ids:
            cross.setdefault(cid, []).append(entry)

    manuscript: dict[str, Any] = {
        # the paper's DOI link, so a graph of the same paper names it alike
        **({"@id": f"https://doi.org/{manifest.doi}"} if manifest.doi else {}),
        "@type": "Entity",
        "file": manifest.manuscript,
    }
    if sha := manifest.checksums.get(manifest.manuscript):
        manuscript["sha256"] = sha
    audit: dict[str, Any] = {
        "@id": f"urn:miragold:{audit_id}",
        "@type": "Audit",
        "used": [manuscript],
        "draftedBy": _agent(record.drafted_by),
        "standing": status.paragraph(
            draft, entries, checks=status.load_checks(workspace)
        ),
    }
    if title := manifest.audit_title:
        audit = {"@id": audit["@id"], "@type": "Audit", "title": title} | audit
    return {
        "@context": terms(),
        "@graph": [audit]
        + [
            _verification(
                c,
                record,
                audit_id,
                by_claim[c.id],
                reviews,
                responses.get(c.id),
                cross.get(c.id, []),
                linked.get(c.id, []),
            )
            for c in record.claims
            if c.trace is Trace.TRACED and by_claim.get(c.id)
        ],
    }


def write(workspace: Path) -> tuple[Path, int]:
    """Write :func:`export` to :data:`EXPORT`; return its path and how many
    Verification records it holds."""
    doc = export(workspace)
    out = workspace / EXPORT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return out, len(doc["@graph"]) - 1
