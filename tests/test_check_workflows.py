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
"""Tests of the workflow supply-chain lint, including the repository's own workflows."""

from pathlib import Path

import check_workflows
import yaml

SHA = "a" * 40
WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def _problems(text: str) -> list[str]:
    return check_workflows.workflow_problems(yaml.safe_load(text))


GOOD = f"""
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: owner/action@{SHA}
      - uses: ./local
"""


def test_a_hardened_workflow_has_no_problems() -> None:
    assert _problems(GOOD) == []


def test_a_tag_reference_is_not_a_pin() -> None:
    problems = _problems(GOOD.replace(f"@{SHA}", "@v4"))
    assert problems == ["job build: owner/action@v4: not pinned to a full commit SHA"]


def test_a_short_sha_is_not_a_pin() -> None:
    assert _problems(GOOD.replace(f"@{SHA}", "@abc1234"))


def test_pull_request_target_is_refused() -> None:
    problems = _problems(GOOD.replace("on: [push]", "on:\n  pull_request_target:"))
    assert "triggers on pull_request_target" in problems


def test_a_job_without_permissions_is_reported() -> None:
    problems = _problems(GOOD.replace("    permissions:\n      contents: read\n", ""))
    assert problems == ["job build: no permissions declared"]


def test_write_all_is_reported() -> None:
    problems = _problems(
        GOOD.replace("      contents: read\n", "").replace("permissions:", "permissions: write-all")
    )
    assert problems == ["job build: permissions write-all"]


def test_a_larger_runner_is_reported() -> None:
    problems = _problems(GOOD.replace("ubuntu-latest", "ubuntu-latest-4-cores"))
    assert problems == ["job build: runs-on 'ubuntu-latest-4-cores' is not a standard runner"]


def test_a_called_reusable_workflow_must_be_pinned_unless_local() -> None:
    called = "on: [push]\njobs:\n  call:\n    permissions: {}\n    uses: owner/repo/.github/workflows/w.yml@v1\n"
    assert _problems(called) == [
        "job call: owner/repo/.github/workflows/w.yml@v1: not pinned to a full commit SHA"
    ]
    local = called.replace("owner/repo/.github/workflows/w.yml@v1", "./.github/workflows/w.yml")
    assert _problems(local) == []


def test_the_repository_workflows_pass_their_own_rules() -> None:
    assert check_workflows.main([str(WORKFLOWS)]) == 0


def test_entry_point_args_are_passed_as_one_attached_value() -> None:
    # A value that starts with "--" (the default is "--help") is parsed as a flag by argparse
    # when passed as a separate word, so the workflows must attach it with "=".
    for name in ("build.yml", "publish.yml"):
        text = (WORKFLOWS / name).read_text(encoding="utf-8")
        assert '--entry-point-args="$ENTRY_POINT_ARGS"' in text, name
        assert '--entry-point-args "$ENTRY_POINT_ARGS"' not in text, name


def test_the_reusable_publish_workflow_never_uploads() -> None:
    # PyPI does not support a reusable workflow as the trusted publisher, so the upload step and
    # the id-token permission belong to the calling workflow, never to publish.yml.
    text = (WORKFLOWS / "publish.yml").read_text(encoding="utf-8")
    assert "id-token" not in text
    assert "gh-action-pypi-publish" not in text
