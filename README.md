# ci-workflows

Reusable GitHub Actions workflows for Python and Flutter projects: continuous checks on every
branch, one wheel and one sdist built from a multi-package uv project, and publishing that only
the default branch can reach. The workflows name no project and run on free GitHub-hosted
standard runners when this repository is public.

| Workflow | File | What it does |
| --- | --- | --- |
| Python | `.github/workflows/python.yml` | Tests over a Python version matrix, `ruff check`, `ruff format --check`, `mypy`, each its own job |
| Flutter | `.github/workflows/flutter.yml` | `dart analyze` and `flutter test`, each its own job |
| DCO | `.github/workflows/dco.yml` | Every non-merge commit a pull request adds carries a `Signed-off-by` trailer matching its author |
| Build | `.github/workflows/build.yml` | One wheel and one sdist, content check, install into a clean environment and run every console entry point |
| Publish | `.github/workflows/publish.yml` | Plans what a ref may publish (development from the default branch, release from a `vX.Y.Z` tag) and builds the checked distribution; the caller uploads it with trusted publishing |

Pin a version when you call a workflow: `uses: <owner>/ci-workflows/.github/workflows/python.yml@v1`
(the moving major tag), or a full commit SHA for a stricter pin.

Every input below is optional unless it says required. Workflows take their tool versions as
inputs; the defaults are current at release time and are not updated by Dependabot, so pass your
own to pin a different version.

## Python

Runs on a uv project (a directory holding `pyproject.toml`, normally with `uv.lock`).

| Input | Default | Meaning |
| --- | --- | --- |
| `project-path` | `.` | Directory of the uv project |
| `python-versions` | `["3.12", "3.13"]` | JSON array the tests run on |
| `lint-python-version` | `3.12` | Python for the ruff and mypy jobs |
| `uv-version` | `0.12.1` | uv version |
| `ruff-version` | `0.17.6` | ruff version |
| `mypy-version` | `2.4.1` | mypy version |
| `sync-args` | `--locked --all-groups` | Arguments for `uv sync` |
| `test-args` | empty | Appended to `uv run pytest` |
| `ruff-paths` | `.` | Paths ruff checks, relative to the project |
| `mypy-paths` | `.` | Paths mypy checks, relative to the project |

```yaml
jobs:
  python:
    permissions:
      contents: read
    uses: <owner>/ci-workflows/.github/workflows/python.yml@v1
    with:
      project-path: server
      python-versions: '["3.12", "3.13"]'
```

## Flutter

| Input | Default | Meaning |
| --- | --- | --- |
| `project-path` | `.` | Directory holding `pubspec.yaml` |
| `flutter-version` | `3.47.0` | Flutter SDK version |
| `flutter-channel` | `stable` | Release channel of that version |
| `analyze-args` | empty | Appended to `dart analyze` |
| `test-args` | empty | Appended to `flutter test` |

```yaml
jobs:
  flutter:
    permissions:
      contents: read
    uses: <owner>/ci-workflows/.github/workflows/flutter.yml@v1
    with:
      project-path: app
```

## DCO

Checks the commits a pull request adds (`base..head`). Merge commits and the bot accounts
`dependabot[bot]` and `github-actions[bot]` are exempt. The job is skipped for any event other
than `pull_request`, so call it from a workflow that runs on pull requests.

| Input | Default | Meaning |
| --- | --- | --- |
| `python-version` | `3.12` | Python that runs the check script |
| `uv-version` | `0.12.1` | uv version |

```yaml
on:
  pull_request:

jobs:
  dco:
    permissions:
      contents: read
    uses: <owner>/ci-workflows/.github/workflows/dco.yml@v1
```

Run the same check locally with `scripts/check_dco.py origin/master..HEAD`.

## Build

Builds one wheel and one sdist (`uv build`), then fails unless: the wheel's top-level packages
equal `expected-packages` exactly, it holds no test, cache or version-control file, every
`required-files` entry is present, and the wheel installs into a clean environment where every
console entry point it declares exits 0. The distributions are uploaded as an artifact.

| Input | Default | Meaning |
| --- | --- | --- |
| `project-path` | `.` | Directory of the uv project |
| `expected-packages` | required | Comma-separated top-level packages the wheel must contain |
| `required-files` | empty | Newline-separated wheel paths (bundled data) that must be present |
| `entry-point-args` | `--help` | Arguments each console entry point is run with |
| `python-version` | `3.12` | Python for the build and the check |
| `uv-version` | `0.12.1` | uv version |
| `artifact-name` | `dist` | Name of the uploaded artifact |

```yaml
jobs:
  build:
    permissions:
      contents: read
    uses: <owner>/ci-workflows/.github/workflows/build.yml@v1
    with:
      project-path: dist-project
      expected-packages: "pkg_a,pkg_b"
      required-files: |
        pkg_a/data/defaults.json
```

## Publish

PyPI matches a trusted publisher against the workflow that runs the upload step and does not
support a reusable workflow in that role. The publish workflow therefore plans and builds, and
the calling repository's own workflow uploads the `publish-dist` artifact in two jobs, so the
trusted publisher names the caller's workflow file:

```yaml
on:
  push:
    branches: [master]
    tags: ["v*.*.*"]

jobs:
  build:
    permissions:
      contents: read
    uses: <owner>/ci-workflows/.github/workflows/publish.yml@v1
    with:
      project-path: dist-project
      index: testpypi
      expected-packages: "pkg_a,pkg_b"

  publish-dev:
    needs: build
    if: needs.build.outputs.mode == 'dev'
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/download-artifact@<sha> # vN
        with: {name: publish-dist, path: dist}
      - uses: pypa/gh-action-pypi-publish@<sha> # vN
        with:
          packages-dir: dist
          repository-url: https://test.pypi.org/legacy/

  publish-release:
    needs: build
    if: needs.build.outputs.mode == 'release'
    runs-on: ubuntu-latest
    environment: release
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/download-artifact@<sha> # vN
        with: {name: publish-dist, path: dist}
      - uses: pypa/gh-action-pypi-publish@<sha> # vN
        with:
          packages-dir: dist
          repository-url: https://test.pypi.org/legacy/
```

Outputs: `mode` (`dev` or `release`) and `version`.

| Input | Default | Meaning |
| --- | --- | --- |
| `project-path` | `.` | Directory of the uv project |
| `index` | `testpypi` | Target index, `testpypi` or `pypi` |
| `default-branch` | `master` | Branch tags must be reachable from and whose pushes publish a development build |
| `expected-packages` | required | As in Build |
| `required-files` | empty | As in Build |
| `entry-point-args` | `--help` | As in Build |
| `python-version` | `3.12` | Python for the plan and the build |
| `uv-version` | `0.12.1` | uv version |

How a ref is handled, decided by the `plan` job before anything is built:

| Ref | Result |
| --- | --- |
| Push to the default branch | Development publish of `X.Y.Z.devN`, `N` = the workflow run number (always increasing), to `testpypi` only |
| Tag `vX.Y.Z` on a commit reachable from the default branch, `X.Y.Z` equal to the version source | Release publish of `X.Y.Z`, after the `release` environment's required reviewer approves |
| Tag on a commit not reachable from the default branch | Refused |
| Tag whose version differs from the version source | Refused |
| Any other branch or tag (including `v1`) | Refused |

The version source is the static `version` of `[project]` in the project's `pyproject.toml`; it
must be a plain `X.Y.Z`. The development stamp is applied to the job's checkout and never
committed.

### One-time setup in the calling repository

1. Create a GitHub environment (for example `release`) and add a required reviewer; the caller's release job names it.
2. On the target index (TestPyPI or PyPI) add a trusted publisher for the project that names
   the calling repository, the **caller's** workflow file (for example `release.yml`) and, for
   the release path, the environment name. For the development path register the same workflow
   with no environment. No token is ever stored.
3. TestPyPI rejects a re-upload of an existing version: use a fresh `X.Y.Z` for every release
   rehearsal.

## Hardening rules

- Fork pull requests run without secrets; no workflow uses `pull_request_target`.
- Every third-party action is pinned to a full commit SHA, with the version in a comment, and
  Dependabot (`.github/dependabot.yml`) keeps the pins current.
- Every job declares its own least-privilege `permissions`.
- Every job runs on `ubuntu-latest`; no workflow takes a runner label as an input, so no larger
  (billed) runner can be selected.
- `scripts/check_workflows.py` enforces these rules and runs in this repository's tests.

## This repository

| Path | Content |
| --- | --- |
| `.github/workflows/ci.yml` | Runs the reusable workflows on the samples and the tooling on every push and pull request |
| `.github/workflows/release.yml` | Calls the publish workflow, then uploads the sample distribution to TestPyPI |
| `samples/python` | uv project that combines three packages, bundled data and two console entry points into one distribution |
| `samples/flutter` | Flutter package |
| `scripts/` | The scripts the workflows run (DCO check, release plan, development stamp, wheel check, workflow lint) and `rehearse-seeded-defects.sh`, a local rehearsal of the deliberate-failure pull request |
| `tests/` | Tests of the scripts: `uv sync --all-groups && uv run pytest` |

## Contributing

Sign off every commit (`git commit -s`). See the DCO workflow above.

## Licence

Apache License 2.0, see `LICENSE`.
