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
"""Tests of the DCO sign-off check."""

from pathlib import Path

import check_dco
import pytest
from conftest import make_git


def _commit(
    message: str, author_email: str = "dev@example.com", name: str = "Dev"
) -> check_dco.Commit:
    return check_dco.Commit("a" * 40, name, author_email, message.splitlines()[0], message)


def test_matching_sign_off_passes() -> None:
    commit = _commit("feat: x\n\nSigned-off-by: Dev <dev@example.com>")
    assert check_dco.find_unsigned([commit]) == []


def test_sign_off_email_is_compared_case_insensitively() -> None:
    commit = _commit("feat: x\n\nSigned-off-by: Dev <DEV@Example.com>")
    assert check_dco.find_unsigned([commit]) == []


def test_missing_sign_off_is_reported() -> None:
    commit = _commit("feat: x")
    assert check_dco.find_unsigned([commit]) == [commit]


def test_sign_off_for_another_email_is_reported() -> None:
    commit = _commit("feat: x\n\nSigned-off-by: Other <other@example.com>")
    assert check_dco.find_unsigned([commit]) == [commit]


@pytest.mark.parametrize("bot", ["dependabot[bot]", "github-actions[bot]", "Dependabot[bot]"])
def test_allowlisted_bots_are_exempt(bot: str) -> None:
    commit = _commit("chore: bump", name=bot, author_email="bot@example.com")
    assert check_dco.find_unsigned([commit]) == []


def test_range_check_over_a_real_repository(repo: Path) -> None:
    git = make_git(repo)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git("add", "a.txt")
    git("commit", "--quiet", "-s", "-m", "feat: base")
    git("branch", "base")
    (repo / "b.txt").write_text("b", encoding="utf-8")
    git("add", "b.txt")
    git("commit", "--quiet", "-m", "feat: unsigned")

    assert check_dco.main(["--root", str(repo), "base..HEAD"]) == 1


def test_merge_commits_are_not_checked(repo: Path) -> None:
    git = make_git(repo)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git("add", "a.txt")
    git("commit", "--quiet", "-s", "-m", "feat: base")
    git("branch", "base")
    git("checkout", "--quiet", "-b", "feature")
    (repo / "b.txt").write_text("b", encoding="utf-8")
    git("add", "b.txt")
    git("commit", "--quiet", "-s", "-m", "feat: feature work")
    git("checkout", "--quiet", "master")
    (repo / "c.txt").write_text("c", encoding="utf-8")
    git("add", "c.txt")
    git("commit", "--quiet", "-s", "-m", "feat: master work")
    git("merge", "--quiet", "--no-ff", "-m", "Merge feature without a sign-off", "feature")

    assert check_dco.main(["--root", str(repo), "base..HEAD"]) == 0


def test_bad_range_exits_with_usage_error(repo: Path) -> None:
    assert check_dco.main(["--root", str(repo), "nope..HEAD"]) == 2
