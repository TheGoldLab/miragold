# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause

import datetime
import json
import shutil
from pathlib import Path

import pytest

from miragold import mira, review
from miragold.graph import Kind
from miragold.schema import (
    RECORD,
    AuditRecord,
    Basis,
    ClaimType,
    Effect,
    Facet,
    Obtained,
    Source,
    Status,
    Unverifiable,
)

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "example-audit"
URN = "urn:miragold:tone-learning-example"


@pytest.fixture
def ws(tmp_path):
    """A copy of the example audit, with no review log."""
    ws = tmp_path / "example-audit"
    shutil.copytree(EXAMPLE, ws, ignore=shutil.ignore_patterns("review", "__pycache__"))
    return ws


def keys(node):
    """Every key used anywhere in ``node``, other than JSON-LD's own."""
    if isinstance(node, dict):
        return {k for k in node if not k.startswith("@")} | {
            k for v in node.values() for k in keys(v)
        }
    if isinstance(node, list):
        return {k for v in node for k in keys(v)}
    return set()


def test_the_table_has_a_term_for_every_key_and_every_value():
    terms = mira.terms()
    for kind in (Status, ClaimType, Facet, Basis, Effect, Source, Obtained, Kind):
        assert {str(v) for v in kind} <= set(terms), kind.__name__
    shown = {
        review.Operation.CONFIRM,
        review.Operation.OVERRIDE,
        review.Operation.RESPOND,
    }
    assert {str(op) for op in shown} <= set(terms)


def test_one_verification_record_for_each_checked_claim(ws):
    doc = mira.export(ws)
    assert keys(doc["@graph"]) <= set(mira.terms())
    audit, *records = doc["@graph"]
    assert audit["@id"] == URN
    assert audit["used"][0]["file"] == "manuscript.txt"
    assert audit["used"][0]["@id"] == "https://doi.org/10.5555/tone-learning-example"
    rec = AuditRecord.model_validate_json((ws / RECORD).read_text(encoding="utf-8"))
    assert [r["claim"]["@id"] for r in records] == [
        f"{URN}:{c.id}" for c in rec.claims if rec.findings_for(c.id)
    ]
    first = records[0]
    statuses = [f["status"] for f in first["findings"]]
    assert first["status"] == ("differs" if "differs" in statuses else statuses[0])
    assert first["claim"]["quote"] == rec.claims[0].anchor.quote


def test_a_review_is_given_beside_the_computed_status(ws):
    rec = AuditRecord.model_validate_json((ws / RECORD).read_text(encoding="utf-8"))
    finding = rec.findings[0]
    review.add(ws / review.LOG, review.Entry(
        operation=review.Operation.OVERRIDE, target_kind=review.Target.FINDING,
        target=finding.id, status=Status.NOT_VERIFIABLE, reason="A made-up reason.",
        unverifiable=Unverifiable.NOT_IN_MATERIALS,
        reviewer="A. Reviewer", date=datetime.date(2026, 12, 1),
        fingerprint=review.fingerprint(finding),
    ))  # fmt: skip
    records = mira.export(ws)["@graph"][1:]
    [f] = [
        f for r in records for f in r["findings"] if f["@id"] == f"{URN}:{finding.id}"
    ]
    assert f["status"] == str(finding.status)
    assert f["review"] == {
        "action": "override",
        "reviewer": {"@type": "Person", "name": "A. Reviewer"},
        "date": "2026-12-01",
        "reason": "A made-up reason.",
        "status": "not_verifiable",
        "unverifiable": "not_in_materials",
    }
    claim = next(c for c in rec.claims if c.id == finding.claim_id)
    review.add(ws / review.LOG, review.Entry(
        operation=review.Operation.RESPOND, target_kind=review.Target.CLAIM,
        target=claim.id, reason="A made-up response.", reviewer="A. Author",
        date=datetime.date(2026, 12, 2), fingerprint=review.fingerprint(claim),
    ))  # fmt: skip
    [r] = [r for r in mira.export(ws)["@graph"][1:]
           if r["claim"]["@id"] == f"{URN}:{claim.id}"]  # fmt: skip
    assert r["response"]["action"] == "respond"
    assert r["response"]["reason"] == "A made-up response."


def test_the_export_needs_the_audits_short_name(ws):
    manifest = ws / "audit.yaml"
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text(
        text.replace("  id: tone-learning-example\n", ""), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="under audit:, add a line such as id:"):
        mira.export(ws)


def test_the_export_is_written_to_the_report_folder(ws):
    path, n = mira.write(ws)
    assert path == ws / mira.EXPORT
    assert len(json.loads(path.read_text(encoding="utf-8"))["@graph"]) == n + 1
