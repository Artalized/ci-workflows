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

"""Check a built distribution: exactly one wheel and one sdist, the right content, and it runs.

Checks, in order:

1. `dist/` holds exactly one wheel and one sdist.
2. The wheel's top-level packages equal the declared set and no member is a test, a cache or a
   version-control file.
3. Every `--require-file` (bundled package data) is in the wheel.
4. The wheel installs into a clean environment and every console entry point it declares runs
   with the entry-point arguments and exits 0.

Usage:

    scripts/check_wheel.py --dist-dir dist --expected-packages pkg_a,pkg_b \\
        --require-file pkg_a/data/words.txt
"""

import argparse
import configparser
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

FORBIDDEN_PARTS = frozenset(
    {
        "tests",
        "test",
        "__pycache__",
        ".git",
        ".hg",
        ".svn",
        ".github",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
    }
)
FORBIDDEN_NAMES = frozenset({".gitignore", ".gitattributes", ".gitmodules"})
FORBIDDEN_SUFFIXES = (".pyc", ".pyo")


def find_distributions(dist_dir: Path) -> tuple[Path, Path]:
    """Return the single wheel and the single sdist of dist_dir."""
    wheels = sorted(dist_dir.glob("*.whl"))
    sdists = sorted(dist_dir.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError(
            f"expected exactly one wheel and one sdist in {dist_dir}, "
            f"found {len(wheels)} wheel(s) and {len(sdists)} sdist(s)"
        )
    return wheels[0], sdists[0]


def top_level_packages(members: list[str]) -> set[str]:
    """Return the top-level directories of a wheel that are not metadata."""
    names = {member.split("/", 1)[0] for member in members if "/" in member}
    return {name for name in names if not name.endswith((".dist-info", ".data"))}


def forbidden_members(members: list[str]) -> list[str]:
    """Return the wheel members that must never ship."""
    found = []
    for member in members:
        parts = member.split("/")
        if (
            FORBIDDEN_PARTS.intersection(parts[:-1])
            or parts[-1] in FORBIDDEN_NAMES
            or parts[-1].endswith(FORBIDDEN_SUFFIXES)
        ):
            found.append(member)
    return found


def console_scripts(wheel: zipfile.ZipFile) -> list[str]:
    """Return the console entry point names the wheel declares."""
    entry_points = [
        name for name in wheel.namelist() if name.endswith(".dist-info/entry_points.txt")
    ]
    if not entry_points:
        return []
    parser = configparser.ConfigParser()
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(wheel.read(entry_points[0]).decode("utf-8"))
    if not parser.has_section("console_scripts"):
        return []
    return list(parser["console_scripts"])


def check_content(
    wheel_path: Path, expected_packages: set[str], required_files: list[str]
) -> tuple[list[str], list[str]]:
    """Return the content problems found and the console entry points of the wheel."""
    problems: list[str] = []
    with zipfile.ZipFile(wheel_path) as wheel:
        members = wheel.namelist()
        scripts = console_scripts(wheel)
    packages = top_level_packages(members)
    if packages != expected_packages:
        extra = sorted(packages - expected_packages)
        missing = sorted(expected_packages - packages)
        problems.append(f"top-level packages differ: unexpected {extra}, missing {missing}")
    problems.extend(f"forbidden wheel member: {member}" for member in forbidden_members(members))
    problems.extend(
        f"required file missing from the wheel: {name}"
        for name in required_files
        if name not in members
    )
    return problems, scripts


def run_entry_points(wheel_path: Path, scripts: list[str], arguments: list[str]) -> list[str]:
    """Install the wheel into a clean environment and run every console entry point."""
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as workdir:
        venv = Path(workdir) / "venv"
        subprocess.run(["uv", "venv", "--quiet", str(venv)], check=True)
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--quiet",
                "--python",
                str(venv / "bin" / "python"),
                str(wheel_path),
            ],
            check=True,
        )
        for script in scripts:
            result = subprocess.run(
                [str(venv / "bin" / script), *arguments],
                capture_output=True,
                text=True,
                check=False,
                cwd=workdir,
            )
            status = "ok" if result.returncode == 0 else f"exit {result.returncode}"
            print(f"entry point {script} {' '.join(arguments)}: {status}")
            if result.returncode != 0:
                problems.append(f"entry point {script} failed: {result.stderr.strip()}")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist-dir", type=Path, default=Path("dist"))
    parser.add_argument(
        "--expected-packages", required=True, help="Comma-separated top-level packages."
    )
    parser.add_argument("--require-file", action="append", default=[], help="Wheel member path.")
    parser.add_argument("--entry-point-args", default="--help")
    parser.add_argument("--no-install", action="store_true", help="Skip the install and run step.")
    args = parser.parse_args(argv)

    try:
        wheel_path, sdist_path = find_distributions(args.dist_dir)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"wheel: {wheel_path.name}\nsdist: {sdist_path.name}")

    expected = {name.strip() for name in args.expected_packages.split(",") if name.strip()}
    problems, scripts = check_content(wheel_path, expected, args.require_file)
    if not scripts:
        problems.append("the wheel declares no console entry point")
    if not args.no_install and not problems:
        problems.extend(run_entry_points(wheel_path, scripts, args.entry_point_args.split()))

    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"wheel ok: packages {sorted(expected)}, entry points {scripts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
