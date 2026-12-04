#!/usr/bin/env python3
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

"""Lint workflow files for the supply-chain rules this repository holds itself to.

Rules, applied to every file under the workflows directory:

- every `uses:` of a third-party action is pinned to a full 40-character commit SHA (a local
  `./` reference is exempt);
- no workflow triggers on `pull_request_target`;
- every job declares its own `permissions`, and none grants `write-all`;
- every job that runs on a runner uses a standard GitHub-hosted label, never a larger runner.

Usage:

    uv run --with pyyaml scripts/check_workflows.py .github/workflows
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import yaml

STANDARD_RUNNERS = frozenset({"ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04"})
_FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def triggers(workflow: dict[Any, Any]) -> set[str]:
    """Return the event names a workflow triggers on (YAML parses the key `on` as True)."""
    value = workflow.get("on", workflow.get(True, {}))
    if isinstance(value, str):
        return {value}
    if isinstance(value, list):
        return {str(item) for item in value}
    if isinstance(value, dict):
        return {str(key) for key in value}
    return set()


def uses_problems(uses: str) -> list[str]:
    """Return the problems of one `uses:` value."""
    if uses.startswith("./"):
        return []
    _, _, reference = uses.partition("@")
    if uses.startswith("docker://") or not _FULL_SHA_RE.match(reference):
        return [f"{uses}: not pinned to a full commit SHA"]
    return []


def job_problems(name: str, job: dict[str, Any]) -> list[str]:
    """Return the problems of one job."""
    problems = []
    permissions = job.get("permissions")
    if permissions is None:
        problems.append(f"job {name}: no permissions declared")
    elif permissions == "write-all":
        problems.append(f"job {name}: permissions write-all")
    if "uses" in job:
        problems.extend(f"job {name}: {problem}" for problem in uses_problems(str(job["uses"])))
    if "runs-on" in job:
        runner = job["runs-on"]
        if not (isinstance(runner, str) and runner in STANDARD_RUNNERS):
            problems.append(f"job {name}: runs-on {runner!r} is not a standard runner")
    for step in job.get("steps", []):
        if "uses" in step:
            problems.extend(
                f"job {name}: {problem}" for problem in uses_problems(str(step["uses"]))
            )
    return problems


def workflow_problems(workflow: dict[Any, Any]) -> list[str]:
    """Return the problems of one parsed workflow file."""
    problems = []
    if "pull_request_target" in triggers(workflow):
        problems.append("triggers on pull_request_target")
    for name, job in (workflow.get("jobs") or {}).items():
        problems.extend(job_problems(str(name), job))
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflows_dir", type=Path)
    args = parser.parse_args(argv)

    files = sorted([*args.workflows_dir.glob("*.yml"), *args.workflows_dir.glob("*.yaml")])
    if not files:
        print(f"error: no workflow files in {args.workflows_dir}", file=sys.stderr)
        return 2

    failed = 0
    for path in files:
        problems = workflow_problems(yaml.safe_load(path.read_text(encoding="utf-8")))
        for problem in problems:
            print(f"{path.name}: {problem}", file=sys.stderr)
        failed += len(problems)
    if failed:
        print(f"{failed} problem(s) in {len(files)} workflow file(s)", file=sys.stderr)
        return 1
    print(f"{len(files)} workflow file(s) pass the supply-chain rules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
