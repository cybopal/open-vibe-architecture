# Releasing ova

Pre-1.0 alpha releases. This file is the runbook the maintainer
follows to publish a version of `ova` to PyPI.

## Pre-flight

From `ova/`:

```
.venv/bin/pytest -q                                  # full test suite
.venv/bin/ova check --rubric --arch-root ../arch     # 0 errors; warnings reviewed
.venv/bin/ruff check src tests ../tools              # 0 lint errors
.venv/bin/ruff format --check src tests ../tools     # no format drift
.venv/bin/ova check --arch-root ../arch              # 0 errors; warnings reviewed
.venv/bin/ova audit --arch-root ../arch              # 0 drift
```

Confirm the working tree is clean (`git status`), on the branch
that's been reviewed and approved.

## Version bump

Edit two places to the same version string:

- `ova/src/ova/__init__.py` → `__version__ = "<next-version>"`
- `ova/pyproject.toml` → `version = "<next-version>"`

Versioning policy lives in [arch/evolution.md](../arch/evolution.md#versioning).

Update `CHANGELOG.md` at the repo root: rename the `Unreleased`
section header to the new version + today's date, then add a fresh
empty `Unreleased` block above it.

Commit:

```
git commit -am "release: ova 0.x.y"
```

## Build

```
cd ova
rm -rf dist build
uv build         # produces dist/ova-<version>-py3-none-any.whl + dist/ova-<version>.tar.gz
```

Inspect:

```
unzip -l dist/ova-*.whl                              # wheel contents
tar tzf dist/ova-*.tar.gz | head -20                 # sdist contents
```

Both should include `LICENSE` and `README.md`. The wheel includes
only `src/ova/`; the sdist also carries `tests/` and `RELEASING.md`.

## Smoke install

In a throwaway venv:

```
python3 -m venv /tmp/ova-smoke
/tmp/ova-smoke/bin/pip install dist/ova-*.whl
/tmp/ova-smoke/bin/ova --help
/tmp/ova-smoke/bin/python -c 'import ova; print(ova.__version__)'
rm -rf /tmp/ova-smoke
```

## Publish

Two paths; pick one per release.

### Path A — GitHub Actions trusted publisher (preferred)

Pushing a tag matching `ova-*` triggers
`.github/workflows/release.yml`, which builds and publishes via
PyPI's trusted-publisher flow (no API token in maintainer
machines).

One-time PyPI setup (maintainer, in PyPI project settings):

- Owner: `cybopal`
- Repository: `open-vibe-architecture`
- Workflow: `release.yml`
- Environment: `pypi`

Per-release steps:

```
git tag -a ova-0.x.y -m "ova 0.x.y"
git push origin ova-0.x.y
```

Watch the `Release` workflow run; the `publish-pypi` job uses the
trusted publisher, so no token handling locally.

### Path B — manual `uv publish` (fallback)

If the trusted publisher isn't set up yet, or for TestPyPI dry runs,
publish from the maintainer's machine using a token in
`~/.pypirc` or `UV_PUBLISH_TOKEN`:

```
uv publish --index testpypi      # dry run on TestPyPI
uv publish                        # real PyPI
```

Then still tag the release so the GitHub side records it:

```
git tag -a ova-0.x.y -m "ova 0.x.y"
git push origin ova-0.x.y
```

## Post-publish

```
pip install ova == 0.x.y           # in another fresh venv
ova --help                          # confirm entry point works
```

If this is a publicly-announced release (post first-PyPI), update
the GitHub release notes from the changelog block.

## What goes wrong (and how)

- **`uv build` fails on `license-files`**: hatchling needs the
  `LICENSE` file inside `ova/`, not at the repo root. The build
  config already handles this; if it breaks, check that `ova/LICENSE`
  exists and is referenced in `[project] license-files`.
- **PyPI rejects: name already taken**: re-check immediately before the first
  publish; past availability is not a reservation.
- **`description` too long**: PyPI's short-description limit is 200
  chars. The current text is well under.
- **README rendering broken on PyPI**: PyPI uses
  `description-content-type` defaulting to `text/markdown`. Our
  pyproject relies on hatchling auto-detecting this from
  `readme = "README.md"`. If rendering breaks, set
  `[project] readme.content-type = "text/markdown"` explicitly.

## After the very first release

- Decide whether to archive the historical `fractal` git branch or
  keep a `v0.x` line.
- Update the root READMEs, package README, and
  [arch/ova/README.md](../arch/ova/README.md) in the same release change to
  replace development-install language with the verified PyPI command.
- Mark `t-002` done via `ova todo done t-002` and push the
  resulting `arch/todo.yaml` change.
