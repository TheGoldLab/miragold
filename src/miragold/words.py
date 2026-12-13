# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
"""Wording shared by the messages the tool writes."""

from collections.abc import Mapping
from typing import Any


def plural(n: int, noun: str) -> str:
    """``"1 claim"``, ``"2 claims"``."""
    return f"{n} {noun}{'s' if n != 1 else ''}"


EXTRA = "this is not part of the answer; leave it out"
"""What a field the answer does not take is told."""


def invalid(err: Mapping[str, Any]) -> str:
    """A pydantic error's message in plain words: the tool's own checks
    without pydantic's "Value error, " in front, and a field not taken said
    as :data:`EXTRA`.

    >>> invalid({"type": "value_error", "msg": "Value error, a value must be finite"})
    'a value must be finite'
    """
    if err["type"] == "extra_forbidden":
        return EXTRA
    return err["msg"].removeprefix("Value error, ")
