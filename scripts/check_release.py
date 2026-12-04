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

"""Decide what a publishing run may do, before anything is built.

A push to the default branch plans a development publish. A `vX.Y.Z` tag plans a release
publish, but only when the tagged commit is reachable from the default branch and X.Y.Z equals
the version source. Any other ref, a non-release tag, an unreachable commit or a version
disagreement is refused with a non-zero exit and nothing is built.

The plan is printed as `key=value` lines, and appended to the file named by `GITHUB_OUTPUT`
when that variable is set.

Usage:

    scripts/check_release.py --ref refs/tags/v1.2.3 --sha <commit> --project-path samples/python
"""

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from project_version import RELEASE_VERSION_RE, VersionSourceError, read_version

INDEXES = ("testpypi", "pypi")

_TAG_REF_RE = re.compile(r"^refs/tags/v(\d+\.\d+\.\d+)$")
_BRANCH_PREFIX = "refs/heads/"


class RefusedError(Exception):
    """The run is not allowed to publish."""


@dataclass(frozen=True)
class Plan:
    """What a publishing run is allowed to do."""

    mode: str
    version: str
    index: str

    def lines(self) -> list[str]:
        return [f"mode={self.mode}", f"version={self.version}", f"index={self.index}"]


def is_reachable(root: Path, sha: str, default_branch: str) -> bool:
    """True when sha is an ancestor of (or equal to) origin/<default_branch>."""
    tip = f"refs/remotes/origin/{default_branch}"
    known = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", tip],
        capture_output=True,
        check=False,
    )
    if known.returncode != 0:
        raise RefusedError(
            f"{tip} is not available in this checkout; fetch the full history of "
            f"{default_branch} before planning a release"
        )
    ancestry = subprocess.run(
        ["git", "-C", str(root), "merge-base", "--is-ancestor", sha, tip],
        capture_output=True,
        check=False,
    )
    return ancestry.returncode == 0


def make_plan(
    ref: str, sha: str, project_path: Path, default_branch: str, index: str, root: Path
) -> Plan:
    """Return the plan for a ref, or raise RefusedError."""
    if index not in INDEXES:
        raise RefusedError(f"index must be one of {', '.join(INDEXES)}, got {index!r}")
    try:
        source_version = read_version(project_path)
    except VersionSourceError as error:
        raise RefusedError(str(error)) from error
    if not RELEASE_VERSION_RE.match(source_version):
        raise RefusedError(
            f"the version source says {source_version!r}, which is not a plain X.Y.Z version"
        )

    tag_match = _TAG_REF_RE.match(ref)
    if tag_match:
        tag_version = tag_match.group(1)
        if tag_version != source_version:
            raise RefusedError(
                f"tag version {tag_version} disagrees with the version source {source_version}"
            )
        if not is_reachable(root, sha, default_branch):
            raise RefusedError(f"commit {sha[:12]} is not reachable from {default_branch}")
        return Plan("release", source_version, index)

    if ref == f"{_BRANCH_PREFIX}{default_branch}":
        if index != "testpypi":
            raise RefusedError("a development build is only ever published to testpypi")
        return Plan("dev", source_version, index)

    raise RefusedError(f"{ref} is neither {default_branch} nor a vX.Y.Z tag, so it never publishes")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", required=True, help="The full git ref, for example $GITHUB_REF.")
    parser.add_argument("--sha", required=True, help="The commit the ref points at.")
    parser.add_argument("--project-path", type=Path, default=Path("."))
    parser.add_argument("--default-branch", default="master")
    parser.add_argument("--index", default="testpypi")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository checkout.")
    args = parser.parse_args(argv)

    try:
        plan = make_plan(
            args.ref, args.sha, args.project_path, args.default_branch, args.index, args.root
        )
    except RefusedError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1

    for line in plan.lines():
        print(line)
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as handle:
            handle.write("\n".join(plan.lines()) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
