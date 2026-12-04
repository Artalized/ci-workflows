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

"""Read and rewrite the version of a uv/PEP 621 project.

The version source is the static `version` key of the `[project]` table in the project's
`pyproject.toml`. Every release decision in this repository (tag check, development stamp)
goes through this module so the version has exactly one reader and one writer.
"""

import re
import tomllib
from pathlib import Path

RELEASE_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")

_PROJECT_HEADER_RE = re.compile(r"^\[project\]\s*(#.*)?$")
_TABLE_HEADER_RE = re.compile(r"^\[.*\]\s*(#.*)?$")
_VERSION_LINE_RE = re.compile(r'^(version\s*=\s*)"([^"]*)"(\s*(#.*)?)$')


class VersionSourceError(Exception):
    """The project does not expose a usable static version."""


def pyproject_path(project_path: Path) -> Path:
    """Return the pyproject.toml of a project directory."""
    return project_path / "pyproject.toml"


def read_version(project_path: Path) -> str:
    """Return the static `[project] version` of the project."""
    manifest = pyproject_path(project_path)
    if not manifest.is_file():
        raise VersionSourceError(f"no pyproject.toml in {project_path}")
    with manifest.open("rb") as handle:
        project = tomllib.load(handle).get("project", {})
    version = project.get("version")
    if not isinstance(version, str):
        raise VersionSourceError(f"{manifest} has no static [project] version")
    return version


def write_version(project_path: Path, version: str) -> None:
    """Rewrite the `[project] version` line in place, leaving every other line untouched."""
    manifest = pyproject_path(project_path)
    lines = manifest.read_text(encoding="utf-8").splitlines(keepends=True)
    in_project = False
    for index, line in enumerate(lines):
        stripped = line.rstrip("\r\n")
        if _PROJECT_HEADER_RE.match(stripped):
            in_project = True
        elif _TABLE_HEADER_RE.match(stripped):
            in_project = False
        elif in_project:
            match = _VERSION_LINE_RE.match(stripped)
            if match:
                ending = line[len(stripped) :]
                lines[index] = f'{match.group(1)}"{version}"{match.group(3)}{ending}'
                manifest.write_text("".join(lines), encoding="utf-8")
                return
    raise VersionSourceError(f"{manifest} has no static [project] version line to rewrite")
