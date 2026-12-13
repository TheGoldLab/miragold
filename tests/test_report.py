# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause

import datetime
import json
import re
import shutil
from collections import Counter
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import pytest

from miragold import report, review
from miragold.schema import (
    RECORD,
    AuditRecord,
    Claim,
    ClaimType,
    Comparison,
    Context,
    CrossFinding,
    CrossValue,
    Kind,
    Rule,
    Status,
    Unverifiable,
    Value,
)

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "example-audit"


@pytest.fixture
def ws(tmp_path):
    """A copy of the example audit, with no review log."""
    ws = tmp_path / "example-audit"
    shutil.copytree(EXAMPLE, ws, ignore=shutil.ignore_patterns("review", "__pycache__"))
    return ws


def draft(ws):
    return AuditRecord.model_validate_json((ws / RECORD).read_text(encoding="utf-8"))


def test_each_claim_and_finding_is_marked_for_the_review_page(ws):
    html, _ = report.render(ws)
    rec = draft(ws)
    for c in rec.claims:
        assert f'data-claim-id="{c.id}"' in html
    for f in rec.findings:
        assert f'data-finding-id="{f.id}"' in html
    assert "{{" not in html
    assert "<title>Example audit: tone discrimination learning · Audit</title>" in html


def test_paragraph_text_less_the_labels_is_the_extracted_text(ws):
    from miragold.paragraphs import read_paragraphs

    html, _ = report.render(ws)
    paragraphs = {(p.section, p.number): p.text for p in
                  read_paragraphs(ws / "work/extract/paragraphs.json")}  # fmt: skip
    shown = re.findall(
        r'<span class="ms-text" data-section="([^"]*)" data-paragraph="(\d+)">(.*?)</span>\n?<',
        html,
    )
    assert shown
    for section, number, inner in shown:
        text = re.sub(r"<sup data-not-text>.*?</sup>", "", inner)
        text = unescape(re.sub(r"<[^>]+>", "", text))
        assert text == paragraphs[(unescape(section), int(number))]


def scope(ws, *patterns):
    """Set the audited sections in the workspace's manifest."""
    manifest = ws / "audit.yaml"
    listed = ", ".join(map(repr, patterns))
    manifest.write_text(
        re.sub(
            r"scope: \[.*?\]",
            f"scope: [{listed}]",
            manifest.read_text(encoding="utf-8"),
        ),
        encoding="utf-8",
    )


def test_the_whole_paper_is_shown_and_what_is_not_audited_is_greyed(ws):
    html, _ = report.render(ws)
    assert '<p class="ms-p" id="p-R1.1">' in html
    assert '<p class="ms-p unaudited" id="p-M1.1">' in html
    methods = html[html.index('id="sec-0"') :]
    assert methods.startswith('id="sec-0" data-sec="0">Methods <span class="na">')
    assert '<a href="#sec-0" data-sec="0" class=unaudited>Methods' in html
    scope(ws, "Results", "Methods")
    html, _ = report.render(ws)
    assert '<p class="ms-p" id="p-M1.1">' in html and "class=unaudited" not in html


def test_the_title_and_authors_come_before_the_first_section(ws):
    # the Word route puts them in "Front matter", on the first section's page
    path = ws / "work/extract/paragraphs.json"
    paragraphs = json.loads(path.read_text(encoding="utf-8"))
    front = [{"section": "Front matter", "paragraph": n, "page": 1, "text": text}
             for n, text in [(1, "Tone learning in mice"), (2, "A. Author, B. Author")]]  # fmt: skip
    path.write_text(json.dumps(front + paragraphs), encoding="utf-8")
    html, _ = report.render(ws)
    text = html[html.index('id="sec--1"') :]
    assert text.startswith('id="sec--1" data-sec="-1">Front matter')
    order = [text.index(f'id="p-{k}"') for k in ("F1.1", "F1.2", "M1.1")]
    assert order == sorted(order) and text.index('id="sec-0"') < order[2]


def test_the_page_shows_the_reviewed_record(ws):
    rec = draft(ws)
    gone = rec.claims[-1]
    review.add(ws / review.LOG, review.Entry(
        operation=review.Operation.REMOVE, target_kind=review.Target.CLAIM,
        target=gone.id, reason="Not a claim.", reviewer="A. Reviewer",
        date=datetime.date(2026, 1, 1), fingerprint=review.fingerprint(gone),
    ))  # fmt: skip
    html, standing = report.render(ws)
    assert f'data-claim-id="{gone.id}"' not in html
    assert "removed" in standing


def test_without_a_header_one_is_made_and_the_page_is_written(ws):
    (ws / report.HEADER).unlink()
    out = report.write(ws)
    assert out == ws / report.PAGE
    html = out.read_text(encoding="utf-8")
    assert "<h1>example-audit</h1>" in html and str(report.HEADER) in html
    assert report.status.BEGIN in (ws / "README.md").read_text(encoding="utf-8")


def test_a_claim_in_a_paragraph_not_extracted_is_an_error(ws):
    path = ws / "work/extract/paragraphs.json"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "Results › Learning", "Results › Training"
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="quote paragraphs not in"):
        report.render(ws)


def test_the_audited_sections_can_be_patterns(ws):
    scope(ws, r"Methods › Subj")
    html, _ = report.render(ws)
    assert '<p class="ms-p" id="p-M1.1">' in html
    scope(ws, r"Methods$")
    html, _ = report.render(ws)
    assert '<p class="ms-p unaudited" id="p-M1.1">' in html


def gaps(ws, text):
    """Set the gaps in the workspace's manifest."""
    manifest = ws / "audit.yaml"
    manifest.write_text(
        re.sub(
            r"gaps:.*?\n\n",
            f"gaps:\n{text}\n",
            manifest.read_text(encoding="utf-8"),
            flags=re.DOTALL,
        ),
        encoding="utf-8",
    )


def test_the_gaps_in_the_materials_are_in_about(ws):
    gaps(
        ws, "  - missing: No trial list.\n    instead: Rebuilt.\n    claims: [R1.2.b]\n"
    )
    html, _ = report.render(ws)
    about = html[html.index('<main class="view" id="about">') :]
    assert about.index('id="gaps"') < about.index("</main>")
    assert "What could not be checked" in about
    assert 'id="gap-1"' in html and "Instead: Rebuilt." in html
    assert 'href="#card-R1.2.b"' in html
    card = html[html.index('id="card-R1.2.b"') :]
    assert 'href="#gap-1">gap 1</a> in the materials: No trial list.' in card
    assert (
        "#gap-1"
        not in html[html.index('id="card-R1.2.a"') : html.index('id="card-R1.2.b"')]
    )
    gaps(ws, "  []\n")
    html, _ = report.render(ws)
    assert "no gaps in the materials listed" in html


def test_without_a_record_says_where_it_should_be(tmp_path):
    with pytest.raises(FileNotFoundError, match="record/record.json is missing"):
        report.render(tmp_path)


def test_a_value_printed_in_two_claims_is_listed_and_on_both_cards(ws, monkeypatch):
    a, b = draft(ws).claims[:2]
    values = tuple(
        CrossValue(claim_id=c.id, value=Value(name="trials", value=n), anchor=c.anchor)
        for c, n in ((a, 400), (b, 410))
    )
    x = CrossFinding(
        id=f"x/{a.id}/{b.id}/trials",
        claim_ids=(a.id, b.id),
        rules=(Rule.SAME_LABEL,),
        status=Status.DIFFERS,
        values=values,
        summary=f"{a.id} and {b.id} give trials as 400 and 410.",
        reason="Trials of all mice, over all sessions.",
    )
    monkeypatch.setattr(report.crosscheck, "current", lambda ws, rec: (x,))
    html, _ = report.render(ws)
    # a card of its own, right after its first claim's, filtered like a finding
    order = [html.index(f'id="card-{k}"') for k in (a.id, "X1", b.id)]
    assert order == sorted(order)
    card = html[order[1] : html.index("</details>", order[1])]
    assert "Across claims" in card and 'data-type="across"' in card
    assert 'class="finding dif"' in card and 'data-status="differs"' in card
    assert "confirmed: Trials of all mice, over all sessions." in card
    assert html.count(f'data-cross-id="{x.id}"') == 1
    # each claim's card names the group and links to it
    cards = re.findall(r'<details class="card st.*?</div>\n</details>', html, re.DOTALL)
    assert sum('href="#card-X1">X1</a>' in c for c in cards) == 2
    assert 'value="across" checked> Across claims' in html
    assert "Values across claims: 1 group compared (card X1 in Claims); " in html
    review.add(ws / review.LOG, review.Entry(
        operation=review.Operation.CONFIRM, target_kind=review.Target.CROSS,
        target=x.id, reason="The same trials.", reviewer="A. Reviewer",
        date=datetime.date(2026, 11, 1), fingerprint=review.fingerprint(x),
    ))  # fmt: skip
    html, _ = report.render(ws)
    assert (
        '<p class="rv" data-decision="confirm">Reviewer confirmed. '
        '<span class="rv-text">The same trials.</span>'
    ) in html  # the review page's Edit button reads these
    monkeypatch.setattr(report.crosscheck, "current", lambda ws, rec: None)
    html, _ = report.render(ws)
    assert "not compared yet; the crosscheck step waits for an answer" in html
    assert 'id="card-X1"' not in html


def test_a_passage_not_counted_as_a_claim_is_a_card_marked_in_the_text(ws):
    html, _ = report.render(ws)
    assert 'id="card-N1"' in html and 'data-notclaim=""' in html
    assert '<a class="mark st-nc" href="#card-N1" data-cid="N1">(4 and 8 kHz)' in html
    assert 'data-out="notclaim"' in html and ">Not a claim <b>1</b>" in html
    assert "Whole paper" not in html


def test_outcomes_are_counted_by_section_in_about(ws):
    html, _ = report.render(ws)
    about = html[html.index('<main class="view" id="about">') :]
    table = about[about.index('<table class="by-section">') : about.index("</table>")]
    assert (
        "<th scope=col>Not a claim</th>" in table and "<th scope=row>All</th>" in table
    )


def test_a_finding_not_verifiable_names_its_kind_and_about_counts_them():
    f = SimpleNamespace(
        unverifiable=Unverifiable.WORDING,
        reason="No threshold for 'comparable'.",
        summary="The Results state the groups are comparable.",
    )
    assert report.why_unverifiable(f) == (
        '<p class="why-nv">Wording to judge: No threshold for &#x27;comparable&#x27;.</p>'
    )
    said = SimpleNamespace(**{**vars(f), "summary": f"s. {f.reason}"})
    assert report.why_unverifiable(said) == '<p class="why-nv">Wording to judge</p>'
    kinds = [Unverifiable.WORDING, Unverifiable.WORDING, Unverifiable.NOT_RECOMPUTED]
    page = SimpleNamespace(
        rec=SimpleNamespace(findings=[SimpleNamespace(unverifiable=k) for k in kinds])
    )
    assert report._Page.unverifiable_kinds(page) == (
        '<p class="note">Of the 3 not verifiable: 2 wording to judge; '
        "1 not recomputed by the audit.</p>"
    )


def test_a_finding_that_differs_names_the_values_that_do_not_agree():
    def c(stated, found):
        return Comparison(
            kind=Kind.PRECISION,
            stated=(Value(name="SD", value=stated, decimals=2),),
            observed=(Value(name="SD", value=found),),
        )

    f = SimpleNamespace(comparisons=(c(0.11, 0.111), c(0.2, 0.236)))
    assert (
        report.off_line(f) == '<p class="off">Do not agree: <b>SD 0.20 vs 0.236</b></p>'
    )
    assert report.off_line(SimpleNamespace(comparisons=(c(0.11, 0.111),))) == ""


def test_an_equation_mark_is_followed_by_its_picture(ws):
    import json

    from miragold.equations import EQUATIONS_FILE
    from miragold.paragraphs import FOLDER

    path = ws / "work/extract/paragraphs.json"
    paragraphs = json.loads(path.read_text(encoding="utf-8"))
    claim = draft(ws).claims[0].anchor
    p = next(
        p
        for p in paragraphs
        if (p["section"], p["paragraph"]) == (claim.section, claim.paragraph)
    )
    at = len(p["text"]) + 1
    p["text"] += " [Equation 2]"
    path.write_text(json.dumps(paragraphs), encoding="utf-8")
    (ws / FOLDER / "equations").mkdir()
    (ws / FOLDER / "equations/001.png").write_bytes(b"made-up picture")
    record = {"number": "2", "section": p["section"], "paragraph": p["paragraph"]}
    (ws / EQUATIONS_FILE).write_text(
        json.dumps([{**record, "at": at, "picture": "equations/001.png"}]),
        encoding="utf-8",
    )
    html, _ = report.render(ws)
    assert '[Equation 2]<img class="eqpic" data-eq="0"' in html
    assert html.count("bWFkZS11cCBwaWN0dXJl") == 1  # stored once, as base64

    # a mark whose place is not known is matched by its number
    (ws / EQUATIONS_FILE).write_text(
        json.dumps([{**record, "at": None, "picture": "equations/001.png"}]),
        encoding="utf-8",
    )
    html, _ = report.render(ws)
    assert '[Equation 2]<img class="eqpic" data-eq="0"' in html


def test_a_claim_with_no_stated_support_is_not_waiting_to_be_traced(ws):
    rec = draft(ws)
    first = rec.claims[0]
    alone = Claim(id="Z1", type=ClaimType.NO_STATED_SUPPORT, anchor=first.anchor)
    rec = rec.model_copy(update={"claims": (*rec.claims, alone)})
    (ws / RECORD).write_text(rec.model_dump_json(indent=1), encoding="utf-8")
    html, _ = report.render(ws)
    card = re.search(
        r'<details class="card[^>]*data-claim-id="Z1".*?</div>\n</details>',
        html,
        re.DOTALL,
    )
    assert "No stated support</span>" in card[0]
    assert "Not traced yet" not in card[0]
    assert "not traced yet" not in html


def card_of(html: str, cid: str) -> str:
    [card] = re.findall(
        rf'<details class="card[^>]*data-claim-id="{re.escape(cid)}".*?</div>\n</details>',
        html, re.DOTALL,
    )  # fmt: skip
    return card


def test_each_facet_is_a_row_that_opens_to_its_findings(ws):
    rec = draft(ws)
    html, _ = report.render(ws)
    for c in rec.claims:
        fs = [f for f in rec.findings if f.claim_id == c.id]
        if not fs:
            continue
        rows = re.findall(r'<details class="frow.*?</ol></div></details>',
                          card_of(html, c.id), re.DOTALL)  # fmt: skip
        assert sum(r.count("data-finding-id=") for r in rows) == len(fs)
        assert len(rows) == len({report.row_key(f) for f in fs})
    assert 'aria-label="Not reviewed"' in html and "Review: " in html


def test_a_facet_with_several_scopes_is_numbered():
    f = next(f for f in draft(EXAMPLE).findings if f.facet)
    two = [f.model_copy(update={"scope": s}) for s in ("left tail", "right tail")]
    labels = report.row_labels(
        [*two, f.model_copy(update={"facet": None, "scope": None})]
    )
    assert list(labels.values()) == [
        (f"{f.facet} 1", "left tail"), (f"{f.facet} 2", "right tail"), ("whole claim", ""),
    ]  # fmt: skip


def test_a_reason_given_to_several_findings_is_shown_once(ws):
    rec = draft(ws)
    cid = next(c for c, n in Counter(f.claim_id for f in rec.findings).items() if n > 1)
    fs = [f for f in rec.findings if f.claim_id == cid]
    for f in fs:
        review.add(ws / review.LOG, review.Entry(
            operation=review.Operation.CONFIRM, target_kind=review.Target.FINDING,
            target=f.id, reason="Checked against the code.", reviewer="A. Reviewer",
            date=datetime.date(2026, 1, 1), fingerprint=review.fingerprint(f),
        ))  # fmt: skip
    claim = next(c for c in rec.claims if c.id == cid)
    review.add(ws / review.LOG, review.Entry(
        operation=review.Operation.RESPOND, target_kind=review.Target.CLAIM,
        target=cid, reason="Changed in the next version.", reviewer="A. Author",
        date=datetime.date(2026, 1, 2), fingerprint=review.fingerprint(claim),
    ))  # fmt: skip
    html, standing = report.render(ws)
    card = card_of(html, cid)
    assert card.count("Checked against the code.") == 1
    assert "Reviewer on " in card and "Reviewer confirmed" not in card
    assert 'aria-label="Confirmed by a reviewer"' in card
    reviews = card[card.index('<div class="reviews">') :]
    assert "Checked against the code." in reviews
    assert reviews.index("Checked against the code.") < reviews.index(
        "Changed in the next"
    )
    [ids] = re.findall(r'data-findings="([^"]*)" data-decision="confirm"', reviews)
    assert sorted(ids.split()) == sorted(f.id for f in fs)
    assert (
        '<b>Response:</b> <span class="rv-text">Changed in the next version.</span>'
        in reviews
    )
    assert f"{len(fs)} findings confirmed" in html and "1 claim with a response" in html
    assert "1 claim with a response" in standing


def test_a_claim_with_several_tests_lists_them_by_number(ws):
    rec = draft(ws)
    cid = rec.claims[0].id
    context = (
        Context(claim_id=cid, scope="test 1", test="t(11) = 2.10, p = 0.047"),
        Context(
            claim_id=cid, scope="test 2", test="t(11) = 3.20, p = 0.008",
            assumes="Assumes independent observations.",
        ),
    )  # fmt: skip
    (ws / RECORD).write_text(
        rec.model_copy(update={"context": context}).model_dump_json(indent=1),
        encoding="utf-8",
    )
    html, _ = report.render(ws)
    card = re.search(
        rf'<details class="card[^>]*data-claim-id="{cid}".*?</div>\n</details>',
        html,
        re.DOTALL,
    )[0]
    legend = card.index('<ul class="tests">')
    assert card.index("Show in text") < legend < card.index('<ol class="findings">')
    assert '<span class="tnum">Test 1</span> “t(11) = 2.10, p = 0.047”</li>' in card
    assert "p = 0.008” <span class=why>Assumes independent observations.</span>" in card


BY_SELECTOR = re.compile(
    r"""(querySelector(All)?|\$\$?)\(\s*[`'"]#[^`'"]*(\$\{|['"]\s*\+)"""
)
"""An element looked up by a CSS selector built from an ID."""


def test_the_script_finds_elements_by_id_only_with_getelementbyid():
    """Claim IDs hold dots (R1.2.b), which a CSS selector would read as
    classes: '#card-R1.2.b' finds nothing."""
    page = report.TEMPLATE.read_text(encoding="utf-8")
    script = page[page.rindex("<script>") :]
    assert not BY_SELECTOR.search(script)
    for bad in ("$(`#card-${id}`)", "document.querySelector('#card-' + id)"):
        assert BY_SELECTOR.search(bad)


def test_the_data_for_the_script_cannot_end_its_element(ws):
    path = ws / "work/extract/paragraphs.json"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "Twelve mice completed", "Twelve mice </script> completed"
        ),
        encoding="utf-8",
    )
    record = ws / RECORD
    record.write_text(
        record.read_text(encoding="utf-8").replace(
            "Twelve mice completed", "Twelve mice </script> completed"
        ),
        encoding="utf-8",
    )
    html, _ = report.render(ws)
    data = html[html.index('id="claims-data">') :]
    data = data[: data.index("</script>")]
    assert "Twelve mice <\\/script> completed" in data


def test_without_an_outline_paragraphs_keep_their_reading_order(ws):
    # Each subsection numbers its paragraphs from 1, and a figure's legend
    # and its supplement's legend have two paragraphs each
    (ws / "work/extract/outline.json").write_text('{"headings": []}', encoding="utf-8")
    path = ws / "work/extract/paragraphs.json"
    paragraphs = json.loads(path.read_text(encoding="utf-8"))
    more = [
        {"section": s, "paragraph": n, "page": 2, "text": f"Made-up text {i}."}
        for i, (s, n) in enumerate([
            ("Results › Memory", 1), ("Results › Memory", 2),
            ("Figure 1 legend", 1), ("Figure 1 legend", 2),
            ("Figure 1—figure supplement 1 legend", 1),
            ("Figure 1—figure supplement 1 legend", 2),
        ])
    ]  # fmt: skip
    path.write_text(json.dumps(paragraphs + more), encoding="utf-8")
    html, _ = report.render(ws)
    labels = re.findall(r'id="p-([^"]+)"', html)
    results = [x for x in labels if x[0] in "RF"]
    assert results == ["R1.1", "R1.2", "R2.1", "R2.2", "F1.1", "F1.2", "F2.1", "F2.2"]


def test_a_printed_output_names_its_cell_and_says_it_was_not_run():
    from miragold.schema import OutputAnchor

    a = OutputAnchor(file="code/fig.ipynb", cell=4, commit="abc1234", quote="n = 3")
    assert report.loc(a, None) == "fig.ipynb, output of code cell 4 @ abc1234"
    assert "not run by the audit" in report.OBTAINED_LABEL["printed"]
