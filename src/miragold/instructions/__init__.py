# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Written instructions for the steps that need judgment (decision 0011).

Each step's instructions are a Markdown file in this package, given to
whichever assistant does the step: a website assistant, a model the tool
calls, or a coding assistant. The file starts with a short header naming
the step and its version::

    ---
    step: segment
    version: 1
    ---

An answer names the version it followed (``"segment v1"``), so the record
can say which instructions produced each item (decision 0010).

A part meant for only one kind of assistant sits between marker lines:
``<!-- pasted only -->`` for a task pasted into a chat or sent through the
API, ``<!-- files only -->`` for a coding assistant that reads the
workspace itself, each closed by ``<!-- end -->``. Each kind gets only its
own parts, so it reads nothing that does not apply (decision 0020).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib.resources import files

_PART = re.compile(r"<!-- (pasted|files) only -->\n(.*?)<!-- end -->\n", re.DOTALL)


@dataclass(frozen=True)
class Instructions:
    step: str
    version: int
    text: str
    """The instructions, without the header, for a task pasted or sent."""
    files_text: str
    """The instructions for a coding assistant that reads the workspace."""

    @property
    def label(self) -> str:
        """How an answer names these instructions, e.g. ``"segment v1"``."""
        return f"{self.step} v{self.version}"


def _keep(text: str, kind: str) -> str:
    """``text`` with only the marked parts for ``kind``, markers removed."""
    return _PART.sub(lambda m: m.group(2) if m.group(1) == kind else "", text)


def load(step: str) -> Instructions:
    """The current instructions for ``step``."""
    raw = (files(__package__) / f"{step}.md").read_text(encoding="utf-8")
    _, header, text = raw.split("---\n", 2)
    fields = dict(line.split(":", 1) for line in header.strip().splitlines())
    fields = {k.strip(): v.strip() for k, v in fields.items()}
    if fields.get("step") != step:
        raise ValueError(f"{step}.md names step {fields.get('step')!r}")
    text = text.lstrip()
    return Instructions(
        step=step,
        version=int(fields["version"]),
        text=_keep(text, "pasted"),
        files_text=_keep(text, "files"),
    )
