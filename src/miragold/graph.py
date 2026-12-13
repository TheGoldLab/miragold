# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""A MIRA claim graph added to an audit, linked to its claims (decision 0018).

A claim graph maps the argument a paper makes as **nodes** (Question,
Claim, Evidence, ...), each labelled by its role in the argument. A graph
is added to an audit by copying it, as received, into :data:`GRAPHS`, in
either of two forms:

- the claim-graphs JSON format: a list of ``nodes``, each with an ``id``,
  a ``type``, its ``text``, and the paper's words it comes from in
  ``anchor`` (and ``anchors``, when it is stated in several places), and
  perhaps a ``subtype`` that narrows the type (a Claim that is a
  Hypothesis);
- MIRA's own JSON-LD: nodes in ``@graph``, each with an ``@id``, an
  ``@type``, and a ``title``. MIRA has no field for a node's quote, so
  such a node is linked only when it has ``anchor`` or ``anchors`` too.

A graph's **edges** say how its nodes relate (an Evidence node *supports*
a Claim, a Claim *addresses* a Question). The claim-graphs format lists
them under ``edges``; MIRA's JSON-LD gives them on the nodes, as
properties named by :data:`RELATIONS` (or their reverse,
:data:`REVERSE`). Both are read into :class:`Edge`, in MIRA's words. They
are shown beside the claims, never turned into miragold's ``depends_on``:
an edge records the graph maker's reading of the argument, ``depends_on``
which claims an interpretation rests on, and the two do not match.

:func:`links` finds each node's quotes in the paper's paragraphs and links
the node to every claim whose quote shares at least :data:`MIN_OVERLAP`
characters of the same paragraph with it, after ignoring differences in
case, spacing, and the style of quote marks, dashes, and minus signs. Each
link says which kind it is (:class:`Kind`). A quote not found in the paper
is listed as not found; it is not matched by guesswork. The node that
stands for the paper itself (a SourceDocument with the paper's DOI) quotes
no passage, so its quote is not looked for. :func:`write`
saves the links to :data:`LINKS`; the report and the export read them from
:func:`links`. The graph itself is not changed.
"""

from __future__ import annotations

import json
import re
from bisect import bisect_left
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

from miragold.paragraphs import PARAGRAPHS, Paragraph, read_paragraphs
from miragold.schema import AuditRecord, ClaimId, Frozen
from miragold.sections import FRONT
from miragold.words import plural

GRAPHS = PurePosixPath("materials/mira")
"""Where an audit keeps the claim graphs made of its paper, as received."""
LINKS = PurePosixPath("work/mira/links.json")
"""Where :func:`write` saves each graph's nodes and the claims they link to."""
TEXT = PurePosixPath("work/mira/text.txt")
"""The paper's text for making a claim graph from (:func:`write_text`)."""
MIN_OVERLAP = 10
"""Fewest characters (spaces not counted) a node's quote and a claim's
quote must share to be linked."""
NODE_TYPES = (
    "Question", "Claim", "Evidence", "Study", "Protocol", "Request", "SourceDocument",
)  # fmt: skip
"""MIRA's node labels, in the order the report lists them."""
RELATIONS = {
    "addresses": "addressed by",
    "supports": "supported by",
    "opposes": "opposed by",
    "grounds": "grounded in",
    "follows": "followed by",
    "request_for": "asked for by",
    "request_target": "questioned by",
    "describesActivity": "described by",
}
"""MIRA's relations, each with how it reads from the other end (a Claim
is *supported by* Evidence)."""
REVERSE = {
    "supportedBy": "supports",
    "opposedBy": "opposes",
    "addressedBy": "addresses",
    "is_grounded_in": "grounds",
}
"""MIRA's names for a relation seen from its object, and the relation."""

_FOLD = str.maketrans(
    {
        **dict.fromkeys("‘’‚‛′`´", "'"),
        **dict.fromkeys("“”„‟″", '"'),
        **dict.fromkeys("‐‑‒–—―−﹣－", "-"),
    }
)


class Kind(StrEnum):
    """How a node's quote and a claim's quote overlap."""

    CLAIM_INSIDE_NODE = "claim_inside_node"
    """The node's quote holds the whole claim (or the two are the same)."""
    NODE_INSIDE_CLAIM = "node_inside_claim"
    """The claim holds the whole node, as when a graph gives each study in
    a sentence its own node."""
    PARTIAL = "partial"
    """Each holds only part of the other."""


class Link(Frozen):
    claim: ClaimId
    kind: Kind
    quote: str
    """The node's quote the link was found through."""


class Node(Frozen):
    id: str
    type: str
    subtype: str = ""
    """What kind of ``type`` the graph says it is (Hypothesis, Check, ...),
    when it says so."""
    text: str = ""
    quotes: tuple[str, ...] = ()
    places: tuple[str, ...] = ()
    """Where in the paper its quotes were found (``"Results › Learning ¶2"``)."""
    links: tuple[Link, ...] = ()
    not_found: tuple[str, ...] = ()
    """Its quotes not found in the paper."""
    paper: bool = False
    """The node stands for the paper itself: a SourceDocument with the
    paper's DOI. Its quote (often the title or the reference) is not looked
    for, since it is not a passage of the text."""


class Edge(Frozen):
    """One relation in a graph: ``subject`` *relation* ``object``, by node ID."""

    subject: str
    relation: str
    object: str


class Graph(Frozen):
    file: str
    """The graph's path in ``materials/``."""
    doi: str | None = None
    """The DOI of the paper the graph says it maps."""
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...] = ()

    def unknown_ends(self) -> tuple[Edge, ...]:
        """Edges naming a node the graph does not have."""
        ids = {n.id for n in self.nodes}
        return tuple(e for e in self.edges if not {e.subject, e.object} <= ids)


class Links(Frozen):
    graphs: tuple[Graph, ...]


def fold(text: str) -> tuple[str, list[int]]:
    """``text`` as quotes are compared: lower case, spaces dropped, and one
    style of quote mark and dash; and, for each character of that, the
    place in ``text`` it came from.

    >>> fold("A “B” – c")[0]
    'a"b"-c'
    """
    chars, where = [], []
    for i, ch in enumerate(text):
        if ch.isspace():
            continue
        for c in ch.translate(_FOLD).casefold():
            chars.append(c)
            where.append(i)
    return "".join(chars), where


class _Raw(NamedTuple):
    id: str
    label: str
    text: str
    quotes: tuple[str, ...]
    paper: bool
    subtype: str


def same_doi(a: str | None, b: str | None) -> bool:
    """Whether two DOIs are the same, written as a link or not, in any case.

    >>> same_doi("https://doi.org/10.5555/X", "doi:10.5555/x")
    True
    """

    def bare(d: str) -> str:
        return re.sub(r"^(?:doi:|https?://(?:dx\.)?doi\.org/)", "", d.strip().lower())

    return bool(a and b) and bare(a) == bare(b)  # type: ignore[arg-type]


def _names(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    return [v.rsplit(":", 1)[-1] for v in values if isinstance(v, str)]


def _quotes(n: dict[str, Any]) -> tuple[str, ...]:
    anchors = n.get("anchors")
    found = [n.get("anchor"), *(anchors if isinstance(anchors, list) else [])]
    return tuple(
        dict.fromkeys(q.strip() for q in found if isinstance(q, str) and q.strip())
    )


def _ids(value: Any) -> list[str]:
    """Node IDs from an edge's end in JSON-LD: one or a list, each an ID or
    ``{"@id": ...}``."""
    values = value if isinstance(value, list) else [value]
    out = [v.get("@id") if isinstance(v, dict) else v for v in values]
    return [v for v in out if isinstance(v, str)]


def _edges(data: dict[str, Any], items: list[Any]) -> list[Edge]:
    """The edges listed under ``edges``, and those given on the nodes as
    MIRA's relations (JSON-LD), in one form, each once."""
    out: dict[Edge, None] = {}
    listed = data.get("edges")
    for e in listed if isinstance(listed, list) else ():
        if isinstance(e, dict) and all(
            isinstance(e.get(k), str) for k in ("subject", "relation", "object")
        ):
            out[
                Edge(subject=e["subject"], relation=e["relation"], object=e["object"])
            ] = None
    for n in items:
        if not isinstance(n, dict) or not isinstance(n.get("@id"), str):
            continue
        for key, value in n.items():
            name = key.rsplit(":", 1)[-1]
            for other in _ids(value) if name in RELATIONS or name in REVERSE else ():
                edge = (
                    Edge(subject=n["@id"], relation=name, object=other)
                    if name in RELATIONS
                    else Edge(subject=other, relation=REVERSE[name], object=n["@id"])
                )
                out[edge] = None
    return list(out)


def read(path: Path) -> tuple[str | None, list[_Raw], list[Edge]]:
    """A graph's paper DOI, its nodes, and its edges."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"{path}: not a JSON file ({e})") from e
    items = data.get("nodes", data.get("@graph")) if isinstance(data, dict) else None
    if not isinstance(items, list):  # a file people put there: told as a ValueError
        raise ValueError(  # noqa: TRY004
            f"{path}: not a claim graph miragold can read. It should list its "
            "nodes under 'nodes' (the claim-graphs format) or '@graph' (MIRA's "
            f"JSON-LD). Move other files out of {GRAPHS}."
        )
    paper = data.get("paper")
    doi = paper.get("doi") if isinstance(paper, dict) else None
    doi = doi if isinstance(doi, str) else None
    nodes = []
    for n in items:
        if not isinstance(n, dict):
            continue
        names = _names(n.get("type", n.get("@type")))
        label = next((t for t in names if t in NODE_TYPES), None)
        if label is None and "nodes" in data and names:
            label = names[0]
        node_id = n.get("id", n.get("@id"))
        if label is None or not isinstance(node_id, str):
            continue  # not a node: an account, a schema, ...
        text = n.get("text") or n.get("title") or ""
        subtype = n.get("subtype")
        own = n.get("doi")
        is_paper = (
            label == "SourceDocument" and isinstance(own, str) and same_doi(own, doi)
        )
        nodes.append(
            _Raw(
                node_id,
                label,
                text if isinstance(text, str) else "",
                _quotes(n),
                is_paper,
                subtype if isinstance(subtype, str) else "",
            )
        )
    return doi, nodes, _edges(data, items)


def files(workspace: Path) -> list[Path]:
    """The claim graphs in :data:`GRAPHS`."""
    root = workspace / GRAPHS
    if not root.is_dir():
        return []
    return sorted(
        p for p in root.rglob("*")
        if p.is_file() and p.suffix in (".json", ".jsonld")
        and not any(part.startswith(".") for part in p.relative_to(root).parts)
    )  # fmt: skip


def _kind(node: tuple[int, int], claim: tuple[int, int]) -> Kind:
    (a, b), (c, d) = node, claim
    if a <= c and d <= b:
        return Kind.CLAIM_INSIDE_NODE
    if c <= a and b <= d:
        return Kind.NODE_INSIDE_CLAIM
    return Kind.PARTIAL


def _link(
    nodes: Sequence[_Raw],
    paragraphs: Sequence[Paragraph],
    record: AuditRecord,
) -> tuple[Node, ...]:
    folded = [(p, *fold(p.text)) for p in paragraphs]
    spans: dict[tuple[str, int], list[tuple[ClaimId, int, int]]] = {}
    for c in record.claims:
        spans.setdefault((c.anchor.section, c.anchor.paragraph), []).append(
            (c.id, c.anchor.char_start, c.anchor.char_end)
        )
    out = []
    for node_id, label, text, quotes, is_paper, subtype in nodes:
        if is_paper:
            out.append(
                Node(
                    id=node_id,
                    type=label,
                    subtype=subtype,
                    text=text,
                    quotes=quotes,
                    paper=True,
                )
            )
            continue
        places: dict[str, None] = {}
        links: dict[tuple[ClaimId, Kind, str], None] = {}
        not_found = []
        for q in quotes:
            needle = fold(q)[0]
            found = False
            for p, hay, where in folded:
                at = hay.find(needle) if needle else -1
                while at >= 0:
                    found = True
                    places[p.place] = None
                    node = (at, at + len(needle))
                    for cid, start, end in spans.get((p.section, p.number), ()):
                        claim = (bisect_left(where, start), bisect_left(where, end))
                        shared = min(node[1], claim[1]) - max(node[0], claim[0])
                        if shared >= MIN_OVERLAP:
                            links[cid, _kind(node, claim), q] = None
                    at = hay.find(needle, at + 1)
            if not found:
                not_found.append(q)
        out.append(
            Node(
                id=node_id,
                type=label,
                subtype=subtype,
                text=text,
                quotes=quotes,
                places=tuple(places),
                links=tuple(Link(claim=c, kind=k, quote=q) for c, k, q in links),
                not_found=tuple(not_found),
            )
        )
    return tuple(out)


def write_text(workspace: Path) -> Path:
    """Write the extracted paragraphs as plain text to :data:`TEXT`, for a
    graph maker to quote from, so that its quotes are found here: each
    paragraph in order, a blank line between, and each section's name on a
    line of its own where the section changes (none for the front matter).
    Rewritten whenever the paragraphs are."""
    blocks, last = [], None
    for e in json.loads((workspace / PARAGRAPHS).read_text(encoding="utf-8")):
        if e["section"] != last and e["section"] != FRONT:
            blocks.append(e["section"])
        last = e["section"]
        blocks.append(e["text"].strip())
    path = workspace / TEXT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return path


def links(workspace: Path, record: AuditRecord) -> Links | None:
    """Each claim graph's nodes, linked to the record's claims; ``None`` when
    the audit has no graph."""
    graphs = files(workspace)
    if not graphs:
        return None
    paragraphs = read_paragraphs(workspace / PARAGRAPHS)
    out = []
    for path in graphs:
        doi, nodes, edges = read(path)
        out.append(
            Graph(
                file=path.relative_to(workspace / "materials").as_posix(),
                doi=doi,
                nodes=_link(nodes, paragraphs, record),
                edges=tuple(edges),
            )
        )
    return Links(graphs=tuple(out))


def write(workspace: Path, record: AuditRecord) -> Links | None:
    """Save :func:`links` to :data:`LINKS`, or remove that file when the
    audit has no graph."""
    found = links(workspace, record)
    path = workspace / LINKS
    if found is None:
        path.unlink(missing_ok=True)
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(found.model_dump_json(indent=1) + "\n", encoding="utf-8")
    return found


def by_claim(found: Links | None) -> dict[ClaimId, list[tuple[Graph, Node, Kind]]]:
    """For each claim, the nodes linked to it and how."""
    out: dict[ClaimId, list[tuple[Graph, Node, Kind]]] = {}
    for g in found.graphs if found else ():
        for n in g.nodes:
            for link in n.links:
                seen = out.setdefault(link.claim, [])
                if not any(
                    sg is g and sn is n and k is link.kind for sg, sn, k in seen
                ):
                    seen.append((g, n, link.kind))
    return out


def describe(found: Links | None, doi: str | None = None) -> str | None:
    """The graphs in a line, for people; ``None`` when there are none.
    ``doi`` is the manifest's, to say when a graph maps another paper."""
    if found is None:
        return None
    lines = []
    for g in found.graphs:
        linked = sum(1 for n in g.nodes if n.links)
        missing = sum(1 for n in g.nodes if n.not_found)
        unquoted = sum(1 for n in g.nodes if not n.quotes and not n.paper)
        unknown = g.unknown_ends()
        parts = [
            plural(len(g.nodes), "node"),
            f"{linked} linked to claims",
            plural(len(g.edges), "edge"),
        ]
        if missing:
            parts.append(f"{missing} with a quote not found in the paper")
        if unquoted:
            parts.append(f"{unquoted} with no quote")
        line = f"Claim graph {g.file}: {', '.join(parts)} (see {LINKS})."
        if missing:
            line += (
                " A quote is found only where the paper has the same words, "
                "ignoring case, spacing, and the style of quote marks and dashes; "
                "a quote from another version of the paper, or shortened with "
                "'…', is not. Those nodes are linked to no claim, and the report "
                "marks them and the edges that reach them. To link them, ask the "
                "graph's maker for a graph quoting this version of the paper."
            )
        if unknown:
            line += (
                f" {plural(len(unknown), 'edge')} "
                f"{'names' if len(unknown) == 1 else 'name'} a node the graph "
                "does not have: "
                + "; ".join(f"{e.subject} {e.relation} {e.object}" for e in unknown)
                + ". Check the graph with its maker."
            )
        if doi and g.doi and not same_doi(doi, g.doi):
            line += (
                f" It says it maps the paper {g.doi}, but the manifest gives {doi}: "
                "check that it is a graph of this paper."
            )
        lines.append(line)
    return "\n".join(lines)
