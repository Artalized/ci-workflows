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
"""Tests of the distribution content check (no install step)."""

import zipfile
from pathlib import Path

import check_wheel

EXPECTED = {"pkg_a", "pkg_b"}


def _wheel(
    path: Path, members: list[str], scripts: str = "[console_scripts]\nrun = pkg_a:main\n"
) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for member in members:
            archive.writestr(member, "")
        archive.writestr("demo-1.0.dist-info/entry_points.txt", scripts)
    return path


GOOD = [
    "pkg_a/__init__.py",
    "pkg_a/data/words.txt",
    "pkg_b/__init__.py",
    "demo-1.0.dist-info/METADATA",
]


def test_declared_packages_and_data_pass(tmp_path: Path) -> None:
    wheel = _wheel(tmp_path / "demo.whl", GOOD)
    problems, scripts = check_wheel.check_content(wheel, EXPECTED, ["pkg_a/data/words.txt"])
    assert problems == []
    assert scripts == ["run"]


def test_package_outside_the_declared_set_is_reported(tmp_path: Path) -> None:
    wheel = _wheel(tmp_path / "demo.whl", [*GOOD, "stowaway/__init__.py"])
    problems, _ = check_wheel.check_content(wheel, EXPECTED, [])
    assert any("unexpected ['stowaway']" in problem for problem in problems)


def test_missing_declared_package_is_reported(tmp_path: Path) -> None:
    wheel = _wheel(tmp_path / "demo.whl", ["pkg_a/__init__.py"])
    problems, _ = check_wheel.check_content(wheel, EXPECTED, [])
    assert any("missing ['pkg_b']" in problem for problem in problems)


def test_tests_caches_and_vcs_files_are_reported(tmp_path: Path) -> None:
    bad = [
        "pkg_a/tests/test_x.py",
        "pkg_a/__pycache__/x.cpython-312.pyc",
        "pkg_a/.git/config",
        "pkg_a/mod.pyc",
        "pkg_a/.gitignore",
    ]
    wheel = _wheel(tmp_path / "demo.whl", [*GOOD, *bad])
    problems, _ = check_wheel.check_content(wheel, EXPECTED, [])
    for member in bad:
        assert f"forbidden wheel member: {member}" in problems


def test_missing_bundled_data_is_reported(tmp_path: Path) -> None:
    wheel = _wheel(tmp_path / "demo.whl", ["pkg_a/__init__.py", "pkg_b/__init__.py"])
    problems, _ = check_wheel.check_content(wheel, EXPECTED, ["pkg_a/data/words.txt"])
    assert "required file missing from the wheel: pkg_a/data/words.txt" in problems


def test_wheel_without_entry_points_is_a_failure(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    _wheel(dist / "demo-1.0-py3-none-any.whl", GOOD, scripts="[other]\nx = y:z\n")
    (dist / "demo-1.0.tar.gz").write_bytes(b"")
    code = check_wheel.main(["--dist-dir", str(dist), "--expected-packages", "pkg_a,pkg_b"])
    assert code == 1


def test_exactly_one_wheel_and_one_sdist_are_required(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    _wheel(dist / "demo-1.0-py3-none-any.whl", GOOD)
    code = check_wheel.main(["--dist-dir", str(dist), "--expected-packages", "pkg_a,pkg_b"])
    assert code == 1
