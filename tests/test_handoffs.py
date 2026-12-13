# Copyright (c) 2026, Joshua I. Gold
# SPDX-License-Identifier: BSD-2-Clause
import doctest

import pytest
from pydantic import BaseModel, ConfigDict, field_validator

from miragold import handoffs, words


class _Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claims: list[str]
    size: float

    @field_validator("size")
    @classmethod
    def _positive(cls, size: float) -> float:
        if size <= 0:
            raise ValueError("a size must be above zero")
        return size


def test_problems_with_an_answer_are_said_in_plain_words():
    with pytest.raises(handoffs.AnswerError) as e:
        handoffs.parse_reply('{"claims": ["a"], "size": -1, "colour": "red"}', _Answer)
    assert sorted(e.value.problems) == [
        "In colour: this is not part of the answer; leave it out.",
        "In size: a size must be above zero.",
    ]


def test_words_examples():
    assert doctest.testmod(words).failed == 0
