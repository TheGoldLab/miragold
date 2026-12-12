import json

import pytest

from miragold import cli, handoffs, layout
from miragold.paragraphs import PARAGRAPHS

TOOK = "Mice licked more after the reward tone."
LATER = "Licking began 120 ms after onset."
CUT = "The rate was fitted with a line"
GOES_ON = "where t is the time from onset."
NEXT = "We next asked whether the mice learned the order."


def entry(text, n, section="Results", **extra):
    return {
        "section": section,
        "paragraph": n,
        "text": text,
        "pages": [n],
        "approximate": True,
        **extra,
    }


def workspace(tmp_path, entries):
    path = tmp_path / PARAGRAPHS
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(entries), encoding="utf-8")
    return tmp_path


ENTRIES = [
    entry(f"{TOOK} {NEXT}", 1, doubts=[len(TOOK) + 1]),
    entry(CUT, 2),
    entry(GOES_ON, 3),
    entry(LATER, 4),
]


def reply(*fixes, **decisions):
    return json.dumps(
        {
            "instructions": "layout v2",
            "decisions": [
                {"spot": s, "new_paragraph": v} for s, v in decisions.items()
            ],
            "fixes": list(fixes),
        }
    )


def test_find_spots():
    spots = layout.find_spots(ENTRIES)
    # the doubt inside paragraph 1, and the break after the unfinished
    # sentence; the break before LATER is not in doubt
    assert [(s.id, s.index, s.offset) for s in spots] == [
        ("B1", 0, len(TOOK) + 1),
        ("B2", 2, 0),
    ]
    assert spots[0].before == TOOK and spots[0].after == NEXT
    assert spots[1].before == CUT and spots[1].place == "Results ¶3"
    assert layout.find_spots([{**e, "approximate": False} for e in ENTRIES]) == []


def test_the_reference_list_is_left_out(tmp_path):
    refs = [
        entry("1. Made-Up, A. A made-up title. J. Ex.", 1, "References"),
        entry("Stud 3, 1–9 (2026). 2. Other, B.", 2, "References"),
        entry("Another made-up title.", 1, "References › Stud"),
    ]
    entries = [*ENTRIES, *refs]
    assert len(layout.find_spots(entries)) == len(layout.find_spots(ENTRIES))
    ws = workspace(tmp_path, entries)
    (md,) = layout.write_handoffs(ws)
    text = md.read_text(encoding="utf-8")
    assert "Made-Up, A." not in text and "References" not in text
    assert "(The reference list, 3 paragraphs, is left out.)" in text


def test_rough_note_when_many_breaks_are_in_doubt(tmp_path):
    # two spots in four paragraphs is many; one in four is not
    assert "unsure about 2 paragraph breaks in 4" in layout.rough_note(
        workspace(tmp_path, ENTRIES)
    )
    calm = [{**ENTRIES[0], "doubts": []}, *ENTRIES[1:]]
    assert layout.rough_note(workspace(tmp_path / "calm", calm)) == ""


def test_import_splits_and_joins(tmp_path):
    ws = workspace(tmp_path, ENTRIES)
    (md,) = layout.write_handoffs(ws)
    assert f"### B1 (Results ¶1)\n\n> …{TOOK} ‖ {NEXT}…" in md.read_text(
        encoding="utf-8"
    )
    saved, problems = layout.import_answer(ws, reply(B1=True, B2=False), "someone")
    assert problems == []
    accepted = layout.Accepted.model_validate_json(saved.read_text(encoding="utf-8"))
    assert accepted.changes == (
        "1 paragraph split in two",
        "1 pair of paragraphs joined",
    )
    before = json.loads((ws / layout.BEFORE).read_text(encoding="utf-8"))
    assert before == ENTRIES
    got = json.loads((ws / PARAGRAPHS).read_text(encoding="utf-8"))
    assert [(e["paragraph"], e["text"]) for e in got] == [
        (1, TOOK),
        (2, NEXT),
        (3, f"{CUT} {GOES_ON}"),
        (4, LATER),
    ]
    assert got[2]["pages"] == [2, 3]
    assert got[2]["page_starts"] == [[0, 2], [len(CUT) + 1, 3]]
    assert not any("doubts" in e for e in got)
    assert layout.plan_handoffs(ws) == []


def test_import_keeps_what_was_right(tmp_path):
    ws = workspace(tmp_path, ENTRIES)
    layout.write_handoffs(ws)
    _, problems = layout.import_answer(ws, reply(B1=False, B2=True), "someone")
    assert problems == []
    got = json.loads((ws / PARAGRAPHS).read_text(encoding="utf-8"))
    assert [e["text"] for e in got] == [e["text"] for e in ENTRIES]


def test_import_problems(tmp_path):
    ws = workspace(tmp_path, ENTRIES)
    layout.write_handoffs(ws)
    _, problems = layout.import_answer(
        ws,
        json.dumps(
            {
                "instructions": "layout v2",
                "decisions": [
                    {"spot": "B1", "new_paragraph": True},
                    {"spot": "B1", "new_paragraph": False},
                    {"spot": "B9", "new_paragraph": True},
                ],
            }
        ),
        "someone",
    )
    assert [handoffs.kind(p) for p in problems] == [
        "unknown-spot",
        "repeated-spot",
        "missing-spot",
    ]
    assert json.loads((ws / PARAGRAPHS).read_text(encoding="utf-8")) == ENTRIES


def test_import_refuses_changed_paragraphs(tmp_path):
    ws = workspace(tmp_path, ENTRIES)
    layout.write_handoffs(ws)
    (ws / PARAGRAPHS).write_text(json.dumps(ENTRIES[:3]), encoding="utf-8")
    _, problems = layout.import_answer(ws, reply(B1=True, B2=False), "someone")
    assert [handoffs.kind(p) for p in problems] == ["paragraphs-changed"]


def test_no_spots_in_the_front_matter_or_after_a_legend_title():
    title = "A made-up figure"  # a title the tool split off, with no full stop
    entries = [
        entry(CUT, 1, "Front matter"),
        entry(GOES_ON, 2, "Front matter"),
        entry(title, 1, "Figure 1 legend"),
        entry("panel A shows accuracy.", 2, "Figure 1 legend"),
        entry(CUT, 3, "Figure 1 legend"),
        entry(GOES_ON, 4, "Figure 1 legend"),
    ]
    assert [(s.index, s.offset) for s in layout.find_spots(entries)] == [(5, 0)]


def test_command_says_what_changed_and_what_comes_next(tmp_path, capsys):
    ws = workspace(tmp_path, ENTRIES)
    layout.write_handoffs(ws)
    answer = tmp_path / "reply.txt"
    answer.write_text(reply(B1=True, B2=False), encoding="utf-8")
    cli.main(["import", "layout", str(answer), str(ws), "--by", "someone"])
    out = capsys.readouterr().out
    assert out.startswith(
        "Accepted layout: 1 paragraph split in two; 1 pair of paragraphs "
        f"joined (now in {PARAGRAPHS}; as it was before in {layout.BEFORE})"
    )
    assert out.rstrip().endswith("Next: miragold handoff segment")


# The look-over (part 2). Labels: F1.x front matter, R1.x "Results",
# R2.x "Results › Fake heading", M1.x "Methods".
BODY = "Accuracy rose over sessions. It reached 80% by day 5."
LEGEND = "Figure 2. Accuracy by session. Error bars, SEM."
HEADER = "Example Journal of Studies"


def paper(*extra):
    return [
        entry("A made-up title", 1, "Front matter"),
        entry(f"{BODY} {LEGEND} {NEXT}", 1, pages=[2, 3],
              page_starts=[[0, 2], [len(BODY) + 1, 3]]),
        entry("Licking rose", 2),
        entry("with reward.", 1, "Results › Fake heading"),
        entry(HEADER, 1, "Methods", pages=[4]),
        entry(LATER, 2, "Methods", pages=[4]),
        *extra,
    ]  # fmt: skip


def look(tmp_path, entries, *fixes, pages=None):
    ws = workspace(tmp_path, entries)
    if pages is not None:
        text = ws / "work" / "extract" / "published.txt"
        text.write_text(
            "".join(f"=== PAGE {n} ===\n{p}\n" for n, p in enumerate(pages, 1)),
            encoding="utf-8",
        )
    (md,) = layout.write_handoffs(ws)
    # keep every break the tool made, as the tool cut them
    decide = {s.id: s.broken for s in layout.pending_handoffs(ws)[0].spots}
    saved, problems = layout.import_answer(ws, reply(*fixes, **decide), "someone")
    got = json.loads((ws / PARAGRAPHS).read_text(encoding="utf-8"))
    return md.read_text(encoding="utf-8"), saved, problems, got


def test_the_task_numbers_sentences_and_lists_sections(tmp_path):
    md, *_ = look(tmp_path, paper())
    assert "- S3: Results › Fake heading (from R2.1)" in md
    assert "### R1.1 (Results, p. 2–3)" in md
    assert "[2] It reached 80% by day 5.\n[3] Figure 2." in md
    # the legend text in R1.1 names Figure 2, and no legend section exists
    assert "## Cited, but no legend found\n\nFigure 2" in md


def test_a_legend_in_the_text_is_moved_to_its_legend(tmp_path):
    fix = {"fix": "legend", "paragraph": "R1.1", "sentences": [3, 5], "of": "Figure 2"}
    _, _, problems, got = look(tmp_path, paper(), fix)
    assert problems == []
    assert got[1]["text"] == f"{BODY} {NEXT}"
    assert got[1]["pages"] == [2, 3]
    legend = got[-1]
    assert (legend["section"], legend["paragraph"]) == ("Figure 2 legend", 1)
    assert legend["text"] == LEGEND and legend["pages"] == [3]


def test_legend_text_goes_after_what_the_legend_has(tmp_path):
    entries = paper(entry("Figure 2. Accuracy.", 1, "Figure 2 legend", pages=[5]),
                    entry("(A) Day 1.", 2, "Figure 2 legend", pages=[5]))  # fmt: skip
    fix = {"fix": "legend", "paragraph": "M1.1", "of": "Figure 2"}
    _, _, problems, got = look(tmp_path, entries, fix)
    assert problems == []
    assert got[-1]["text"] == f"(A) Day 1. {HEADER}"
    assert got[-1]["page_starts"] == [[0, 5], [len("(A) Day 1. "), 4]]


def test_headings_made_and_undone(tmp_path):
    _, _, problems, got = look(
        tmp_path,
        paper(),
        {"fix": "not_heading", "section": "S3"},
        {"fix": "join", "paragraph": "R1.2"},
        {"fix": "heading", "paragraph": "M1.1", "level": 2},
    )
    assert problems == []
    results = [e["text"] for e in got if e["section"] == "Results"]
    assert results[-1] == "Licking rose Fake heading with reward."
    assert [(e["section"], e["text"]) for e in got[-1:]] == [
        (f"Methods › {HEADER}", LATER)
    ]
    saved = tmp_path / "work" / "layout" / "answers" / "layout.json"
    accepted = layout.Accepted.model_validate_json(saved.read_text(encoding="utf-8"))
    assert "1 heading put back into the text" in accepted.changes


def test_a_paragraph_moved_to_another_section(tmp_path):
    fix = {"fix": "section", "paragraph": "M1.2", "to": "S2", "where": "start"}
    _, _, problems, got = look(tmp_path, paper(), fix)
    assert problems == []
    assert next(e["text"] for e in got if e["section"] == "Results") == LATER
    assert [e["paragraph"] for e in got if e["section"] == "Results"] == [1, 2, 3]


def test_clutter_is_removed_only_when_short_and_printed_on_other_pages(tmp_path):
    pages = [f"Text one. {HEADER}", f"{HEADER} Text two.", "", HEADER]
    fixes = (
        {"fix": "clutter", "paragraph": "M1.1"},
        {"fix": "clutter", "paragraph": "R1.1", "sentences": [1, 1]},
        {"fix": "missing", "paragraph": "R1.2", "note": "The sentence stops."},
    )
    _, saved, problems, got = look(tmp_path, paper(), *fixes, pages=pages)
    assert problems == []
    assert HEADER not in [e["text"] for e in got]
    assert got[1]["text"].startswith("Accuracy rose")  # not on other pages
    accepted = layout.Accepted.model_validate_json(saved.read_text(encoding="utf-8"))
    assert accepted.changes == ("1 piece of page clutter removed",)
    assert [line.split(":")[0] for line in accepted.for_you] == [
        "R1.1, sentence 1",
        "R1.2",
    ]
    assert "The sentence stops." in accepted.for_you[1]


def test_fixes_that_cannot_be_made_are_sent_back(tmp_path):
    fixes = (
        {"fix": "split", "paragraph": "R9.9", "before": 2},
        {"fix": "split", "paragraph": "R1.1", "before": 9},
        {"fix": "join", "paragraph": "R1.2"},  # fine: R1.3? no, last of Results
        {"fix": "legend", "paragraph": "R1.1", "of": "the second figure"},
        {"fix": "clutter", "paragraph": "R1.1", "sentences": [2, 3]},
        {"fix": "heading", "paragraph": "R1.1", "level": 1},
        {"fix": "not_heading", "section": "S1"},
        {"fix": "section", "paragraph": "M1.2", "to": "S9"},
    )
    _, saved, problems, got = look(tmp_path, paper(), *fixes)
    assert saved is None and got == paper()
    assert [handoffs.kind(p) for p in problems] == [
        "unknown-paragraph",
        "unknown-sentence",
        "join-across",
        "unknown-figure",
        "fixes-disagree",
        "long-heading",
        "fixed-section",
        "unknown-section",
        "fixes-disagree",
    ]


def test_one_sentence_may_be_one_number():
    for given in (2, [2], [2, 2]):
        answer = layout.parse_answer(
            reply({"fix": "clutter", "paragraph": "R1.1", "sentences": given})
        )
        assert answer.fixes[0].sentences == (2, 2)


def test_a_field_left_out_is_named_in_plain_words():
    with pytest.raises(handoffs.AnswerError) as e:
        layout.parse_answer(reply({"fix": "split", "paragraph": "R1.1"}))
    assert e.value.problems == [
        "In fix 1, split, before: this is needed but not given."
    ]
