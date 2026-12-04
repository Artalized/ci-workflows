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
"""Shared fixtures: throwaway git repositories and a minimal project."""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

GitRunner = Callable[..., str]


def make_git(repo: Path) -> GitRunner:
    """Return a function that runs git inside repo with a fixed identity."""

    def run(*args: str, author: str = "Dev <dev@example.com>") -> str:
        name, _, email = author.partition(" <")
        environment = {
            "GIT_AUTHOR_NAME": name,
            "GIT_AUTHOR_EMAIL": email.rstrip(">"),
            "GIT_COMMITTER_NAME": name,
            "GIT_COMMITTER_EMAIL": email.rstrip(">"),
            "PATH": os.environ["PATH"],
            "HOME": str(repo),
        }
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            text=True,
            env=environment,
        )
        return result.stdout.strip()

    return run


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """An initialised repository whose default branch is master."""
    directory = tmp_path / "repo"
    directory.mkdir()
    git = make_git(directory)
    git("init", "--quiet", "--initial-branch=master")
    return directory


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A minimal project directory with a static version."""
    directory = tmp_path / "project"
    directory.mkdir()
    (directory / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n\n'
        '[project]\nname = "demo"\nversion = "1.2.3"  # keep\n\n'
        '[tool.other]\nversion = "9.9.9"\n',
        encoding="utf-8",
    )
    return directory
