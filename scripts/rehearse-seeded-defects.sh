#!/usr/bin/env bash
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

# Local rehearsal of the deliberate-failure pull request: seeds one defect at a time into a
# throwaway copy of the sample projects and confirms the matching check fails (and that the
# unseeded sample passes). It runs the same commands the reusable workflows run.
#
# Usage: scripts/rehearse-seeded-defects.sh

set -uo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
failures=0

expect() {
  local label="$1" expected="$2"
  shift 2
  "$@" >"$work/last.log" 2>&1
  local status=$?
  if { [ "$expected" = fail ] && [ $status -ne 0 ]; } || { [ "$expected" = pass ] && [ $status -eq 0 ]; }; then
    echo "ok    $label (exit $status, expected $expected)"
  else
    echo "WRONG $label (exit $status, expected $expected)"
    sed 's/^/      /' "$work/last.log" | tail -15
    failures=$((failures + 1))
  fi
}

fresh_python() {
  rm -rf "$work/python"
  cp -r "$root/samples/python" "$work/python"
  rm -rf "$work/python/.venv" "$work/python/dist"
}

cd "$root"
ruff_version="0.17.6"
mypy_version="2.4.1"

echo "== Python sample"
fresh_python
cd "$work/python"
uv sync --quiet --locked --all-groups
expect "clean: pytest" pass uv run pytest -q
expect "clean: ruff check" pass uv tool run "ruff@$ruff_version" check .
expect "clean: ruff format --check" pass uv tool run "ruff@$ruff_version" format --check .
expect "clean: mypy" pass uv run --with "mypy==$mypy_version" mypy packages tests

sed -i 's/== {"count": 5/== {"count": 6/' tests/test_samples.py
expect "seeded failing test: pytest" fail uv run pytest -q

fresh_python
cd "$work/python"
printf 'import os\n' >> packages/core/sample_core/words.py
expect "seeded lint finding: ruff check" fail uv tool run "ruff@$ruff_version" check .

fresh_python
cd "$work/python"
printf '\n\ndef bad( x:int )->int: return x\n' >> packages/core/sample_core/words.py
expect "seeded format drift: ruff format --check" fail uv tool run "ruff@$ruff_version" format --check .

fresh_python
cd "$work/python"
uv sync --quiet --locked --all-groups
printf '\n\ndef wrong() -> int:\n    return "text"\n' >> packages/core/sample_core/words.py
expect "seeded type error: mypy" fail uv run --with "mypy==$mypy_version" mypy packages tests

echo "== Distribution"
fresh_python
cd "$work/python"
uv build --quiet --out-dir dist
packages="sample_core,sample_greeter,sample_stats"
expect "clean: check_wheel" pass python3 "$root/scripts/check_wheel.py" --dist-dir dist \
  --expected-packages "$packages" --require-file sample_core/data/words.txt
expect "wrong declared set: check_wheel" fail python3 "$root/scripts/check_wheel.py" --dist-dir dist \
  --expected-packages "sample_core,sample_greeter" --no-install

echo "== DCO"
git init --quiet --initial-branch=master "$work/dco"
cd "$work/dco"
git config user.name "Dev"
git config user.email "dev@example.com"
echo a >a.txt && git add a.txt && git commit --quiet -s -m "feat: base"
git branch base
echo b >b.txt && git add b.txt && git commit --quiet -s -m "feat: signed"
expect "signed commit: check_dco" pass python3 "$root/scripts/check_dco.py" --root . base..HEAD
echo c >c.txt && git add c.txt && git commit --quiet -m "feat: unsigned"
expect "unsigned commit: check_dco" fail python3 "$root/scripts/check_dco.py" --root . base..HEAD

echo "== Flutter sample"
rm -rf "$work/flutter"
cp -r "$root/samples/flutter" "$work/flutter"
cd "$work/flutter"
flutter pub get >/dev/null 2>&1
expect "clean: dart analyze" pass dart analyze
expect "clean: flutter test" pass flutter test
sed -i 's/expect(calculator.addOne(0), 1)/expect(calculator.addOne(0), 2)/' test/sample_flutter_test.dart
expect "seeded failing test: flutter test" fail flutter test
sed -i 's/expect(calculator.addOne(0), 2)/expect(calculator.addOne(0), 1)/' test/sample_flutter_test.dart
printf '\nint unusedLocal() {\n  final unused = 1;\n  return 2;\n}\n' >> lib/sample_flutter.dart
expect "seeded analyzer finding: dart analyze" fail dart analyze

echo
if [ $failures -ne 0 ]; then
  echo "$failures rehearsal step(s) behaved unexpectedly"
  exit 1
fi
echo "every rehearsal step behaved as expected"
