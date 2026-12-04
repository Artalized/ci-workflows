# Copyright 2026 Dennis Logghe
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Tests of the sample packages and their bundled data."""

import pytest

from sample_core import load_words
from sample_greeter import greet
from sample_greeter.cli import main as greet_main
from sample_stats import summarize
from sample_stats.cli import main as stats_main


def test_bundled_words_load() -> None:
    assert load_words()[:2] == ["alpha", "beta"]


def test_greeting_uses_the_bundled_template() -> None:
    assert greet("Ada") == "Hello, Ada! First word: alpha."


def test_summary_counts_the_bundled_words() -> None:
    assert summarize() == {"count": 5, "longest": 7}


def test_entry_points_print_and_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert greet_main(["Grace"]) == 0
    assert stats_main([]) == 0
    printed = capsys.readouterr().out
    assert "Hello, Grace!" in printed
    assert "count=5" in printed


import os  # noqa-free unused import: a deliberate ruff finding


def test_deliberate_failure() -> None:
    assert 1 == 2
