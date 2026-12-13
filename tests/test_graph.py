# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause

import json
import shutil
from pathlib import Path

import pytest

from miragold import graph, mira, report
from miragold.graph import Kind
from miragold.schema import RECORD, AuditRecord

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "example-audit"
GRAPH = "tone-learning-example.graph.json"


@pytest.fixture
def ws(tmp_path):
    """A copy of the example audit, with its made-up claim graph."""
    ws = tmp_path / "example-audit"
    shutil.copytree(EXAMPLE, ws, ignore=shutil.ignore_patterns("review", "__pycache__"))
    return ws


def record(ws: Path) -> AuditRecord:
    return AuditRecord.model_validate_json((ws / RECORD).read_text(encoding="utf-8"))


def nodes(ws: Path) -> dict[str, graph.Node]:
    found = graph.links(ws, record(ws))
    assert found is not None
    [g] = found.graphs
    return {n.id: n for n in g.nodes}


def put(ws: Path, data: object, name: str = GRAPH) -> None:
    (ws / graph.GRAPHS / name).write_text(json.dumps(data), encoding="utf-8")


def test_quotes_compare_without_case_spacing_or_dash_style():
    assert graph.fold("Rose  from 4–8 kHz")[0] == graph.fold("rose from 4-8 khz")[0]
    assert graph.fold("“A”")[0] == graph.fold('"a"')[0]


def test_each_kind_of_link_and_each_node_left_unlinked(ws):
    n = nodes(ws)
    assert [(k.claim, k.kind) for k in n["C1"].links] == [
        ("R1.2.b", Kind.CLAIM_INSIDE_NODE)
    ]
    assert [(k.claim, k.kind) for k in n["E1"].links] == [
        ("R1.2.a", Kind.NODE_INSIDE_CLAIM)
    ]
    assert [(k.claim, k.kind) for k in n["E2"].links] == [("R1.2.b", Kind.PARTIAL)]
    # found, in a paragraph with no claim
    assert not n["P1"].links and n["P1"].places == ("Methods › Subjects and task ¶2",)
    # copied from another version of the paper: listed, not guessed at
    assert not n["E3"].links and n["E3"].not_found == n["E3"].quotes


def test_the_paper_itself_is_not_a_quote_to_find(ws):
    n = nodes(ws)["S1"]
    assert n.paper and not n.not_found and not n.links
    found = graph.links(ws, record(ws))
    assert "no quote" not in graph.describe(found)
    # a cited paper (another DOI) is a node like any other
    put(ws, {"paper": {"doi": "10.5555/tone-learning-example"}, "nodes": [
        {"id": "S", "type": "SourceDocument", "doi": "10.5555/other", "anchor": "A cited title"},
    ]})  # fmt: skip
    n = nodes(ws)["S"]
    assert not n.paper and n.not_found == ("A cited title",)


def test_dois_compare_written_as_links_or_not():
    assert graph.same_doi("https://doi.org/10.5555/X", "10.5555/x")
    assert not graph.same_doi("10.5555/x", None)


def test_a_quote_differing_only_in_case_and_spacing_is_found(ws):
    put(ws, {"nodes": [
        {"id": "E", "type": "Evidence", "anchor": "TWELVE mice   completed 3,600 trials"},
    ]})  # fmt: skip
    [link] = nodes(ws)["E"].links
    assert (link.claim, link.kind) == ("R1.2.a", Kind.NODE_INSIDE_CLAIM)


def test_too_little_shared_text_is_no_link(ws):
    # "sessions. Accuracy" shares only "sessions." with R1.2.a and
    # "Accuracy" with R1.2.b, each under ten characters
    put(
        ws, {"nodes": [{"id": "E", "type": "Evidence", "anchor": "sessions. Accuracy"}]}
    )
    n = nodes(ws)["E"]
    assert n.places and not n.links


def test_a_node_stated_twice_is_linked_through_each_quote(ws):
    put(ws, {"nodes": [{
        "id": "E", "type": "Evidence",
        "anchor": "completed 3,600 trials", "anchors": ["rose from 60% in session 1"],
    }]})  # fmt: skip
    assert [k.claim for k in nodes(ws)["E"].links] == ["R1.2.a", "R1.2.b"]


def test_miras_own_json_ld_is_read_and_its_other_items_skipped(ws):
    put(ws, {"@graph": [
        {"@id": "ex:account", "@type": "UserAccount"},
        {"@id": "ex:1", "@type": ["ex:schema", "mira:Evidence"], "title": "Trials",
         "anchor": "completed 3,600 trials"},
        {"@id": "ex:2", "@type": "Claim", "title": "Mice learned"},
    ]})  # fmt: skip
    n = nodes(ws)
    assert set(n) == {"ex:1", "ex:2"}
    assert n["ex:1"].type == "Evidence" and n["ex:1"].links
    assert n["ex:2"].quotes == () and not n["ex:2"].links


def test_a_file_that_is_not_a_graph_says_what_to_do(ws):
    put(ws, {"title": "notes"}, "notes.json")
    with pytest.raises(ValueError, match="Move other files out of materials/mira"):
        graph.links(ws, record(ws))


def test_without_a_graph_there_are_no_links(ws):
    shutil.rmtree(ws / graph.GRAPHS)
    assert graph.write(ws, record(ws)) is None
    assert not (ws / graph.LINKS).exists()
    assert graph.describe(None) is None


def test_a_graph_of_another_paper_is_pointed_out(ws):
    found = graph.write(ws, record(ws))
    assert (ws / graph.LINKS).is_file()
    assert "check that it is a graph of this paper" not in graph.describe(
        found, "10.5555/tone-learning-example"
    )
    assert "check that it is a graph of this paper" in graph.describe(
        found, "10.5555/another-paper"
    )


def graph_tab(html: str) -> str:
    at = html.index('<main class="view" id="graph">')
    return html[at : html.index("</main>", at)]


def row(tab: str, node: str) -> str:
    """The first row drawn for ``node`` in the graph tab."""
    at = tab.index(f'data-node="1:{node}"')
    return tab[tab.rindex("<div", 0, at) : tab.index("</div>", at)]


def test_the_report_lists_each_node_with_the_claims_under_it(ws):
    tab = graph_tab(report.render(ws)[0])
    assert 'href="#card-R1.2.a">R1.2.a</a> <span class="why">holds the node' in row(
        tab, "E1"
    )
    assert "quote not found in the paper" in row(tab, "E3")
    assert "the paper itself" in row(tab, "S1")


def test_the_graph_is_a_tree_built_from_its_own_edges(ws):
    tab = graph_tab(report.render(ws)[0])
    depth = {n: row(tab, n).split("--d:")[1][0] for n in ("Q1", "C1", "E2", "P1")}
    assert depth == {"Q1": "0", "C1": "1", "E2": "2", "P1": "3"}
    assert ">supports \u2191</span>" in row(tab, "E1")
    assert tab.index('data-node="1:Q1"') < tab.index('data-node="1:C1"')
    # a node with nodes under it can be folded; the levels go to the deepest
    assert 'class="ntog" aria-expanded="true"' in row(tab, "C1")
    assert 'button class="ntog"' not in row(tab, "E1")
    assert '<button type="button" data-lv="4">all</button>' in tab


def test_the_key_says_what_each_letter_stands_for_and_where_nodes_quote(ws):
    put(ws, {"nodes": [
        {"id": "H1", "type": "Claim", "subtype": "Hypothesis", "text": "Mice learn."},
        {"id": "F1", "type": "Claim", "text": "Accuracy rose.",
         "anchor": "completed 3,600 trials"},
        {"id": "E1", "type": "Evidence", "text": "A.", "anchor": "completed 3,600 trials"},
        {"id": "E2", "type": "Evidence", "subtype": "Cited", "text": "B."},
    ], "edges": [{"subject": "E1", "relation": "supports", "object": "H1"}]})  # fmt: skip
    assert nodes(ws)["H1"].subtype == "Hypothesis"
    tab = graph_tab(report.render(ws)[0])
    key = tab[tab.index('<ul class="nkey">') : tab.index("</ul>")]
    # the notes and the key are folded away until asked for
    about = tab[tab.index('<details class="nabout">') : tab.index("</details>")]
    assert '<ul class="nkey">' in about and '<details class="nabout" open' not in tab
    assert "<b>Hypothesis (Claim)</b>: an answer the paper proposes" in key
    assert "<b>Claim</b>" in key and "<b>Cited (Evidence)</b>" in key
    assert key.count(">E</span>") == 2  # one letter, two kinds
    assert '<span class="nty" title="MIRA type: Claim">Hypothesis</span>' in row(
        tab, "H1"
    )
    assert '<span class="nwhere"' in row(tab, "E1")
    assert "nwhere" not in row(tab, "E2")


def test_a_node_under_two_others_is_drawn_once_and_other_edges_are_listed(ws):
    put(ws, {"nodes": [
        {"id": "C1", "type": "Claim", "text": "One."},
        {"id": "C2", "type": "Claim", "text": "Two."},
        {"id": "E1", "type": "Evidence", "text": "Both."},
        {"id": "R1", "type": "Request", "text": "More."},
    ], "edges": [
        {"subject": "E1", "relation": "supports", "object": "C1"},
        {"subject": "E1", "relation": "supports", "object": "C2"},
        {"subject": "R1", "relation": "request_for", "object": "C2"},
        {"subject": "R1", "relation": "follows", "object": "X9"},
    ]})  # fmt: skip
    tab = graph_tab(report.render(ws)[0])
    assert tab.count('id="graph-1-E1"') == 1
    assert 'href="#graph-1-E1">shown above</a>' in tab
    assert 'request_for:</span> <a class="idlink" href="#graph-1-C2">' in row(tab, "R1")
    assert 'asked for by:</span> <a class="idlink" href="#graph-1-R1">' in row(
        tab, "C2"
    )
    assert 'X9 <span class="why">(not in the graph)' in row(tab, "R1")


def test_the_export_names_the_nodes_each_claim_is_linked_to(ws):
    records = mira.export(ws)["@graph"][1:]
    by_claim = {
        r["claim"]["@id"].rsplit(":", 1)[1]: r["claim"].get("nodes") for r in records
    }
    assert by_claim["R1.2.a"] == [
        {"graph": f"mira/{GRAPH}", "node": "E1", "nodeType": "Evidence",
         "link": "node_inside_claim"},
    ]  # fmt: skip
    assert {n["node"] for n in by_claim["R1.2.b"]} == {"C1", "E2"}


def test_edges_are_read_as_the_graph_gives_them(ws):
    found = graph.links(ws, record(ws))
    [g] = found.graphs
    assert graph.Edge(subject="E3", relation="supports", object="C1") in g.edges
    assert len(g.edges) == 5 and not g.unknown_ends()


def test_miras_json_ld_gives_edges_on_the_nodes_either_way(ws):
    put(ws, {"@graph": [
        {"@id": "ex:e", "@type": "Evidence", "mira:supports": {"@id": "ex:c"}},
        {"@id": "ex:c", "@type": "Claim", "addresses": ["ex:q"]},
        {"@id": "ex:q", "@type": "Question", "addressedBy": "ex:c"},
        {"@id": "ex:s", "@type": "Study", "follows": "ex:missing"},
    ]})  # fmt: skip
    [g] = graph.links(ws, record(ws)).graphs
    assert {(e.subject, e.relation, e.object) for e in g.edges} == {
        ("ex:e", "supports", "ex:c"),
        ("ex:c", "addresses", "ex:q"),  # given from both ends, kept once
        ("ex:s", "follows", "ex:missing"),
    }
    assert [e.object for e in g.unknown_ends()] == ["ex:missing"]
    assert "names a node the graph does not have: ex:s follows ex:missing" in (
        graph.describe(graph.links(ws, record(ws)))
    )


def test_a_quote_not_found_is_explained_with_what_to_do(ws):
    text = graph.describe(graph.links(ws, record(ws)))
    assert "1 with a quote not found in the paper" in text
    assert "quoting this version of the paper" in text


def test_the_text_for_a_graph_maker_is_the_extracted_paragraphs(tmp_path):
    entries = [
        {"section": "Front matter", "paragraph": 1, "text": "Tone learning"},
        {"section": "Results › Speed", "paragraph": 1, "text": "Mice were fast. "},
        {"section": "Results › Speed", "paragraph": 2, "text": "Rats were slow."},
        {"section": "Methods", "paragraph": 1, "text": "Mice pressed a lever."},
    ]
    path = tmp_path / "work" / "extract" / "paragraphs.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(entries), encoding="utf-8")
    written = graph.write_text(tmp_path)
    assert written == tmp_path / graph.TEXT
    assert written.read_text(encoding="utf-8") == (
        "Tone learning\n\nResults › Speed\n\nMice were fast.\n\nRats were slow."
        "\n\nMethods\n\nMice pressed a lever.\n"
    )
