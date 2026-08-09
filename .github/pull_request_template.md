## Summary

<!-- 1-3 sentences on what changed and why. -->

## Affected modules

<!-- List the arch/ module ids this PR touches. Use `ova ls` to see registered modules. -->

- `module/id`

## Architecture

- [ ] Module README updated where intent, contracts, runtime, or physical structure changed
- [ ] No hand-edits to `arch/index.yaml` / `arch/todo.yaml` / `arch/roadmap.yaml`
- [ ] `ova check` passes locally
- [ ] `ova check --rubric` passes locally; warnings reviewed
- [ ] If a foundation file changed: `ova audit` reviewed and affected modules either updated or `ova ack`'d

## Todos / Roadmap

<!-- Link any persistent todo ids closed or advanced by this PR. -->

- closes: t-XXX
- advances milestone: m-XXX (optional)

## Backwards compatibility

See [evolution.md § Public surface](../arch/evolution.md#public-surface)
for what counts as breaking. Tick what applies; if any "OR" branch is
checked, name the migration / deprecation in the Summary.

- [ ] yaml schema unchanged; OR `SCHEMA_VERSION` bumped + migration
  function written + regression test added in `tests/test_migrations.py`
- [ ] CLI command / flag names unchanged; OR the change is purely
  additive (new command, new optional flag); OR rename / removal goes
  through the deprecation cycle (stderr warn ≥ 1 minor before removal)
- [ ] Exit code semantics unchanged (`0` success / `1` op failure /
  `2` usage)
- [ ] `--json` shape unchanged for read commands (or top-level `version`
  bumped + downstream tooling notified)
- [ ] Md state file shape unchanged (frontmatter additions are non-
  breaking; renames / removals are breaking)

## Validation

- [ ] `python tools/check_public_surface.py`
- [ ] `cd ova && .venv/bin/pytest -q`
- [ ] `cd ova && .venv/bin/ova check --arch-root ../arch`
- [ ] `cd ova && .venv/bin/ova check --rubric --arch-root ../arch`
- [ ] `cd ova && .venv/bin/ruff check src tests ../tools`
- [ ] `cd ova && .venv/bin/ruff format --check src tests ../tools`
