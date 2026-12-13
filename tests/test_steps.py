# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""The table of steps that the guided audit and the commands share."""

from miragold import instructions, steps


def test_every_step_has_instructions_and_the_functions_it_is_used_through():
    names = list(steps.STEPS)
    assert names[0] == "layout" and names[-1] == "header"
    for name, step in steps.STEPS.items():
        assert step.name == name
        assert instructions.load(name).label
        for attr in ("pending_handoffs", "import_answer", "Accepted"):
            assert hasattr(step.module, attr), (name, attr)


def test_the_examples_in_each_step_s_instructions_name_its_current_version():
    import re

    for name in steps.STEPS:
        current = instructions.load(name)
        named = set(re.findall(rf'"({name} v\d+)"', current.text + current.files_text))
        assert named <= {current.label}, (name, named)


def test_a_step_that_cannot_be_planned_yet_counts_as_done(tmp_path):
    def plan(run):
        raise steps.NotReady("There is no record yet.")

    step = steps.Step(
        "crosscheck",
        steps.crosscheck,
        plan=plan,
        write=plan,
        import_answer=lambda *a: (None, []),
        describe=str,
    )
    assert step.done(steps.Run(tmp_path))


def test_settings_are_read_only_when_a_step_needs_them(tmp_path):
    run = steps.Run(tmp_path)  # no manifest here
    assert run.workspace == tmp_path
