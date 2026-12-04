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

"""Check that every commit in a range carries a DCO `Signed-off-by` trailer.

Each non-merge commit must carry a `Signed-off-by: Name <email>` line whose email is the commit
author's. Merge commits are never listed (`git log --no-merges`) and commits by the allowlisted
bot accounts are exempt.

Usage:

    scripts/check_dco.py <base>..<head>

Run it locally before pushing, for example `scripts/check_dco.py origin/master..HEAD`.
"""

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# The one place the exemption list lives. Matched case-insensitively against the commit
# author's name and email.
EXEMPT_AUTHORS = frozenset({"dependabot[bot]", "github-actions[bot]"})

_SIGNOFF_RE = re.compile(r"^Signed-off-by:\s*.+?<([^<>\s]+)>\s*$", re.IGNORECASE)
_FIELD_SEPARATOR = "\x1f"
_RECORD_SEPARATOR = "\x1e"

FIX_HINT = (
    "Fix: `git commit --amend -s` for the latest commit, or `git rebase --signoff <base>` "
    "for every commit on the branch, then force-push. New commits: `git commit -s`."
)


@dataclass(frozen=True)
class Commit:
    """The parts of a commit the sign-off check reads."""

    sha: str
    author_name: str
    author_email: str
    subject: str
    message: str


def signoff_emails(message: str) -> set[str]:
    """Return the lower-cased emails of every Signed-off-by line in message."""
    emails: set[str] = set()
    for line in message.splitlines():
        match = _SIGNOFF_RE.match(line.strip())
        if match:
            emails.add(match.group(1).lower())
    return emails


def is_exempt(commit: Commit) -> bool:
    """True for commits by an allowlisted bot account."""
    return (
        commit.author_name.lower() in EXEMPT_AUTHORS
        or commit.author_email.lower() in EXEMPT_AUTHORS
    )


def is_signed_off(commit: Commit) -> bool:
    """True when a sign-off line carries the commit author's email."""
    return commit.author_email.lower() in signoff_emails(commit.message)


def find_unsigned(commits: list[Commit]) -> list[Commit]:
    """Return the commits that need a sign-off and do not have one."""
    return [commit for commit in commits if not is_exempt(commit) and not is_signed_off(commit)]


def list_commits(root: Path, revision_range: str) -> list[Commit]:
    """Return the non-merge commits in revision_range."""
    log_format = _FIELD_SEPARATOR.join(["%H", "%an", "%ae", "%s", "%B"]) + _RECORD_SEPARATOR
    result = subprocess.run(
        ["git", "-C", str(root), "log", "--no-merges", f"--format={log_format}", revision_range],
        check=True,
        capture_output=True,
        text=True,
    )
    commits = []
    for record in result.stdout.split(_RECORD_SEPARATOR):
        fields = record.strip("\n").split(_FIELD_SEPARATOR, 4)
        if len(fields) == 5:
            commits.append(Commit(*fields))
    return commits


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision_range", help="Commits to check, for example origin/master..HEAD.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Repository to read the commits from (default: the current directory).",
    )
    args = parser.parse_args(argv)

    try:
        commits = list_commits(args.root, args.revision_range)
    except subprocess.CalledProcessError as error:
        print(f"error: {error.stderr.strip() or error}", file=sys.stderr)
        return 2

    unsigned = find_unsigned(commits)
    if unsigned:
        for commit in unsigned:
            print(f"{commit.sha[:12]} {commit.subject}: no Signed-off-by for {commit.author_email}")
        print(f"{len(unsigned)} of {len(commits)} commit(s) lack a DCO sign-off")
        print(FIX_HINT)
        return 1

    print(f"All {len(commits)} commit(s) carry a DCO sign-off")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
