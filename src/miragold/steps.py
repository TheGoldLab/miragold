# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""The steps an assistant does, each behind one interface.

Each step's module has functions that take what that step needs: the
settings, the record, a size. :data:`STEPS` wraps every step in a
:class:`Step` whose functions all take a :class:`Run`, in the order the
guided audit does them. The guided audit (:mod:`miragold.guide`) and the
``handoff`` and ``import`` commands (:mod:`miragold.cli`) both work from
this table, so a step is wired up here only.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from types import ModuleType
from typing import Any

from miragold import (
    compare,
    crosscheck,
    decompose,
    derive,
    docs,
    header,
    layout,
    segment,
    trace,
)
from miragold.handoffs import Problem
from miragold.paragraphs import PARAGRAPHS, read_paragraphs
from miragold.report import HEADER
from miragold.schema import AuditRecord, Status
from miragold.settings import Settings, load
from miragold.words import plural


class NotReady(Exception):
    """The step cannot be planned yet; the message says what to do first."""


@dataclass(frozen=True)
class Run:
    """What every step's functions are given."""

    workspace: Path
    given: Settings | None = None
    """The audit's settings, if already read; else read from the manifest
    when a step first needs them (layout, say, needs none)."""
    max_chars: int | None = None
    """Segment and decompose: paragraph text per handoff (default: the step's own)."""
    scripts: Sequence[str] = ()
    """Docs: scripts the run will start, besides those in the manifest."""
    approve: Callable[[Path, Sequence[str]], bool] | None = None
    """Derive: asked before a script the checks flag is run."""
    announce: Callable[[Path], None] | None = None
    """Derive: told before a script is run."""

    @cached_property
    def settings(self) -> Settings:
        return self.given or load(self.workspace)


Import = tuple[Path | None, list[Problem]]


@dataclass(frozen=True)
class Step:
    """One step: what is still to do, its handoffs, and its replies."""

    name: str
    module: ModuleType
    plan: Callable[[Run], Sequence]
    """The tasks still to hand off; raises :class:`NotReady` if it cannot tell."""
    write: Callable[[Run], Sequence[Path]]
    """Writes the handoffs still needed; the files written."""
    import_answer: Callable[[Run, str, str, str | None], Import]
    """Checks a reply (run, text, who drafted it, handoff name) and saves it."""
    describe: Callable[[Any], str]
    """What an accepted answer holds, for the message after an import."""
    applies: Callable[[Run], bool] = lambda run: True
    """Whether the guided audit has this step at all."""
    left: Callable[[Any], Sequence[str]] = lambda accepted: ()
    """What an accepted answer leaves for the user, each with what to do."""
    after_import: Callable[[Run, Path], str | None] = lambda run, saved: None
    """Run after a reply is saved. A message means the reply was not an
    answer but a request (trace asking for code), and new handoffs are out."""
    later: Callable[[Run], str | None] = lambda run: None
    """Tasks that follow once these are answered, said when listing them."""
    next_hint: str | None = ""
    """Printed after an import when no task waits; empty for the default
    (hand off anything left), ``None`` for nothing."""

    def pending(self, run: Run) -> Sequence:
        """The handoffs written and waiting for an answer."""
        return self.module.pending_handoffs(run.workspace)

    def done(self, run: Run) -> bool:
        """Whether nothing is left to hand off (or there is nothing yet to plan)."""
        try:
            return not self.plan(run)
        except NotReady:
            return True


def _plain(module: ModuleType) -> Callable[[Run, str, str, str | None], Import]:
    """The import of a step whose reply needs only the workspace."""
    return lambda run, text, by, name: module.import_answer(
        run.workspace, text, by, name
    )


def _record(run: Run) -> AuditRecord:
    record = crosscheck.record_for(run.workspace, run.settings)
    if record is None:
        raise NotReady(f"There is no record yet: run {compare.SCRIPT} first.")
    return record


def _approximate(run: Run) -> bool:
    entries = json.loads((run.workspace / PARAGRAPHS).read_text(encoding="utf-8"))
    return any(e.get("approximate") for e in entries)


def _trace_asked(run: Run, saved: Path) -> str | None:
    if saved.parent.name != trace.ASKED.name:
        return None
    asked = trace.Asked.model_validate_json(saved.read_text(encoding="utf-8"))
    trace.write_handoffs(run.workspace, run.settings)
    why = (
        "could not open the repository, so it gets an index of the code"
        if asked.no_access
        else f"asked for code from {plural(len(asked.requests), 'place')}"
    )
    return f"The assistant {why} ({asked.handoff})."


def _derive_import(run: Run, text: str, by: str, name: str | None) -> Import:
    return derive.import_answer(
        run.workspace,
        run.settings,
        text,
        by,
        name,
        approve=run.approve,
        announce=run.announce,
    )


def _docs(a: docs.Accepted) -> str:
    what = (
        f"{plural(len(a.files), 'file')} read, "
        f"{plural(len(a.answer.disagreements), 'disagreement')} noted"
    )
    if a.unchecked:
        what += f" ({plural(len(a.unchecked), 'PDF')} not checked)"
    return what


def _trace(a: trace.Accepted) -> str:
    # a procedure cites for the claim as a whole, a new result per facet
    parts = [p for c in a.answer.claims for p in (c, *c.facets)]
    return (
        f"{plural(sum(len(p.methods) for p in parts), 'Methods passage')} and "
        f"{plural(sum(len(p.code) for p in parts), 'code passage')} for "
        f"{plural(len(a.answer.claims), 'claim')}"
    )


def _derive(a: derive.Accepted) -> str:
    claims = a.answer.claims
    recomputed = sum(len(c.values) for c in claims)
    read = sum(len(c.in_code) + len(c.in_output) for c in claims)
    return (
        f"{plural(recomputed, 'value')} recomputed or run, "
        f"{read} read from the code or its saved output, "
        f"{sum(len(c.cannot) for c in claims)} that cannot be, for "
        f"{plural(len(claims), 'claim')}"
        + (
            "; none recomputed, so every value is the authors' own"
            if read and not recomputed
            else ""
        )
    )


def _compare(a: compare.Accepted) -> str:
    """The findings' statuses as the tool computed them, those that differ
    by ID, so a helper can see them without opening the saved answer."""
    counts = Counter(f.status.value for f in a.findings)
    differ = [f.id for f in a.findings if f.status is Status.DIFFERS]
    return (
        f"{plural(len(a.findings), 'finding')} for {plural(len(a.claims), 'claim')} "
        f"({', '.join(f'{n} {s}' for s, n in counts.most_common())})"
        + (f"; differs: {', '.join(differ)}" if differ else "")
    )


_ALL: list[Step] = [
    Step(
        "layout",
        layout,
        plan=lambda run: layout.plan_handoffs(run.workspace),
        write=lambda run: layout.write_handoffs(run.workspace),
        import_answer=_plain(layout),
        describe=lambda a: (
            f"{'; '.join(a.changes) or 'nothing changed'} (now in {PARAGRAPHS}; "
            f"as it was before in {layout.BEFORE})"
        ),
        left=lambda a: a.for_you,
        applies=_approximate,
        next_hint="Next: miragold handoff segment",
    ),
    Step(
        "docs",
        docs,
        plan=lambda run: docs.plan_handoffs(run.workspace, run.settings, run.scripts),
        write=lambda run: docs.write_handoffs(run.workspace, run.settings, run.scripts),
        import_answer=_plain(docs),
        describe=_docs,
        applies=lambda run: run.settings.code is not None,
    ),
    Step(
        "segment",
        segment,
        plan=lambda run: segment.plan_handoffs(
            read_paragraphs(run.workspace / PARAGRAPHS),
            segment.read_accepted(run.workspace),
            run.settings.scope,
            run.max_chars or segment.MAX_CHARS,
        ),
        write=lambda run: segment.write_handoffs(
            run.workspace, run.settings.scope, run.max_chars or segment.MAX_CHARS
        ),
        import_answer=_plain(segment),
        later=lambda run: segment.later_round(run.workspace, run.settings.scope),
        describe=lambda a: (
            f"{plural(len(a.answer.claims), 'claim')} and "
            f"{plural(len(a.answer.left_out), 'left-out piece')}"
        ),
    ),
    Step(
        "decompose",
        decompose,
        plan=lambda run: decompose.plan_handoffs(
            run.workspace, run.max_chars or decompose.MAX_CHARS
        ),
        write=lambda run: decompose.write_handoffs(
            run.workspace, run.max_chars or decompose.MAX_CHARS
        ),
        import_answer=_plain(decompose),
        describe=lambda a: (
            f"{plural(sum(len(c.facets) for c in a.answer.claims), 'facet')} "
            f"of {plural(len(a.answer.claims), 'claim')}"
        ),
    ),
    Step(
        "trace",
        trace,
        plan=lambda run: trace.plan_handoffs(run.workspace, run.settings),
        write=lambda run: trace.write_handoffs(run.workspace, run.settings),
        import_answer=lambda run, text, by, name: trace.import_answer(
            run.workspace, run.settings, text, by, name
        ),
        describe=_trace,
        applies=lambda run: run.settings.code is not None,
        after_import=_trace_asked,
    ),
    Step(
        "derive",
        derive,
        plan=lambda run: derive.plan_handoffs(run.workspace, run.settings),
        write=lambda run: derive.write_handoffs(run.workspace, run.settings),
        import_answer=_derive_import,
        describe=_derive,
    ),
    Step(
        "compare",
        compare,
        plan=lambda run: compare.plan_handoffs(run.workspace, run.settings),
        write=lambda run: compare.write_handoffs(run.workspace, run.settings),
        import_answer=_plain(compare),
        describe=_compare,
        # an audit with its own record.py builds its record without this step
        applies=lambda run: not (run.workspace / compare.SCRIPT).is_file(),
    ),
    Step(
        "crosscheck",
        crosscheck,
        plan=lambda run: crosscheck.plan_handoffs(run.workspace, _record(run)),
        write=lambda run: crosscheck.write_handoffs(run.workspace, _record(run)),
        import_answer=_plain(crosscheck),
        describe=lambda a: (
            f"{plural(len(a.answer.groups), 'group')} of values, "
            f"{plural(len(a.answer.set_aside), 'candidate')} set aside"
        ),
    ),
    Step(
        "header",
        header,
        plan=lambda run: header.plan_handoffs(run.workspace, run.settings),
        write=lambda run: header.write_handoffs(run.workspace, run.settings),
        import_answer=_plain(header),
        describe=lambda a: f"the header, now in {HEADER} (edit that file to change it)",
        next_hint=None,
    ),
]

STEPS: dict[str, Step] = {s.name: s for s in _ALL}
"""The steps an assistant does, by name, in the order they are done."""
