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
"""Tests of the version reader and writer and of the development stamp."""

from pathlib import Path

import pytest
import stamp_dev_version
from packaging.version import Version
from project_version import VersionSourceError, read_version, write_version


def test_reads_the_project_table_version(project: Path) -> None:
    assert read_version(project) == "1.2.3"


def test_write_touches_only_the_project_version_line(project: Path) -> None:
    write_version(project, "1.2.3.dev7")

    text = (project / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "1.2.3.dev7"  # keep' in text
    assert '[tool.other]\nversion = "9.9.9"' in text


def test_missing_version_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    with pytest.raises(VersionSourceError):
        read_version(tmp_path)


def test_dev_version_appends_the_run_number() -> None:
    assert stamp_dev_version.dev_version("1.2.3", 42) == "1.2.3.dev42"


def test_dev_version_run_numbers_increase_in_pep440_order() -> None:
    assert Version("1.2.3.dev9") < Version("1.2.3.dev10") < Version("1.2.3")


@pytest.mark.parametrize("bad", ["1.2", "1.2.3.dev1", "1.2.3rc1"])
def test_dev_version_needs_a_plain_release_version(bad: str) -> None:
    with pytest.raises(VersionSourceError):
        stamp_dev_version.dev_version(bad, 1)


def test_dev_version_needs_a_positive_run_number() -> None:
    with pytest.raises(VersionSourceError):
        stamp_dev_version.dev_version("1.2.3", 0)


def test_stamp_main_rewrites_the_project(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = stamp_dev_version.main(["--project-path", str(project), "--run-number", "5"])

    assert code == 0
    assert capsys.readouterr().out.strip() == "1.2.3.dev5"
    assert read_version(project) == "1.2.3.dev5"
