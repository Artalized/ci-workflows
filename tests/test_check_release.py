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
"""Tests of the release plan: dev builds, tag reachability and version agreement."""

from pathlib import Path

import pytest
from check_release import RefusedError, make_plan
from conftest import make_git


def _seed_origin(repo: Path, project: Path) -> tuple[str, str]:
    """Commit a project on master, mirror it as origin/master, then add a stray branch commit."""
    git = make_git(repo)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git("add", "a.txt")
    git("commit", "--quiet", "-m", "feat: on master")
    master_sha = git("rev-parse", "HEAD")
    git("update-ref", "refs/remotes/origin/master", master_sha)
    git("checkout", "--quiet", "-b", "stray")
    (repo / "b.txt").write_text("b", encoding="utf-8")
    git("add", "b.txt")
    git("commit", "--quiet", "-m", "feat: only on the stray branch")
    return master_sha, git("rev-parse", "HEAD")


def test_push_to_master_plans_a_dev_publish(repo: Path, project: Path) -> None:
    plan = make_plan("refs/heads/master", "x", project, "master", "testpypi", repo)
    assert (plan.mode, plan.version, plan.index) == ("dev", "1.2.3", "testpypi")


def test_dev_publish_to_pypi_is_refused(repo: Path, project: Path) -> None:
    with pytest.raises(RefusedError, match="only ever published to testpypi"):
        make_plan("refs/heads/master", "x", project, "master", "pypi", repo)


def test_other_branches_never_publish(repo: Path, project: Path) -> None:
    with pytest.raises(RefusedError, match="never publishes"):
        make_plan("refs/heads/feature", "x", project, "master", "testpypi", repo)


def test_tag_on_a_commit_reachable_from_master_plans_a_release(repo: Path, project: Path) -> None:
    master_sha, _ = _seed_origin(repo, project)
    plan = make_plan("refs/tags/v1.2.3", master_sha, project, "master", "testpypi", repo)
    assert (plan.mode, plan.version) == ("release", "1.2.3")


def test_tag_on_an_unreachable_commit_is_refused(repo: Path, project: Path) -> None:
    _, stray_sha = _seed_origin(repo, project)
    with pytest.raises(RefusedError, match="not reachable from master"):
        make_plan("refs/tags/v1.2.3", stray_sha, project, "master", "testpypi", repo)


def test_tag_that_disagrees_with_the_version_source_is_refused(repo: Path, project: Path) -> None:
    master_sha, _ = _seed_origin(repo, project)
    with pytest.raises(RefusedError, match="disagrees with the version source"):
        make_plan("refs/tags/v1.2.4", master_sha, project, "master", "testpypi", repo)


@pytest.mark.parametrize("ref", ["refs/tags/v1", "refs/tags/v1.2", "refs/tags/release-1.2.3"])
def test_tags_that_are_not_releases_are_refused(repo: Path, project: Path, ref: str) -> None:
    with pytest.raises(RefusedError, match="never publishes"):
        make_plan(ref, "x", project, "master", "testpypi", repo)


def test_unknown_index_is_refused(repo: Path, project: Path) -> None:
    with pytest.raises(RefusedError, match="index must be one of"):
        make_plan("refs/heads/master", "x", project, "master", "elsewhere", repo)


def test_missing_master_history_is_refused_not_passed(repo: Path, project: Path) -> None:
    git = make_git(repo)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git("add", "a.txt")
    git("commit", "--quiet", "-m", "feat: no origin")
    with pytest.raises(RefusedError, match="not available in this checkout"):
        make_plan("refs/tags/v1.2.3", git("rev-parse", "HEAD"), project, "master", "testpypi", repo)
