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

"""Stamp a development version (X.Y.Z.devN) into a project's pyproject.toml.

The release version X.Y.Z stays the version source; a push to the default branch publishes
X.Y.Z.devN where N is the workflow run number, which only increases. The stamp is applied to
the checkout of the publishing job and is never committed.

Usage:

    scripts/stamp_dev_version.py --project-path samples/python --run-number 42
"""

import argparse
import sys
from pathlib import Path

from project_version import RELEASE_VERSION_RE, VersionSourceError, read_version, write_version


def dev_version(release_version: str, run_number: int) -> str:
    """Return the development version for a release version and a run number."""
    if not RELEASE_VERSION_RE.match(release_version):
        raise VersionSourceError(
            f"version {release_version!r} is not a plain X.Y.Z release version; "
            "a development version is derived from one"
        )
    if run_number < 1:
        raise VersionSourceError(f"run number must be a positive integer, got {run_number}")
    return f"{release_version}.dev{run_number}"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-path", type=Path, default=Path("."))
    parser.add_argument("--run-number", type=int, required=True)
    args = parser.parse_args(argv)

    try:
        stamped = dev_version(read_version(args.project_path), args.run_number)
        write_version(args.project_path, stamped)
    except VersionSourceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(stamped)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
