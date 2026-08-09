# Evolution Policy

Default rules every module inherits. Override only when a module's
release cadence or stability contract genuinely differs from the repo
baseline (none currently override).

## Versioning

Pre-1.0:

- We ship `0.x.y` while the schema (yaml shape, section names, command
  surface) is still settling. Phase 5 cuts the first PyPI release.
- Minor bumps may break compatibility; patch bumps don't.

Post-1.0 (planned, not yet in effect):

- Semantic versioning. Schema is the public contract; CLI flags and
  command names are the public contract; internal Python APIs are not.

## Breaking changes

A change is "breaking" if it:

- Renames or removes a yaml field that pre-1.0 alpha users have on
  disk.
- Renames or removes a CLI command, subcommand, or flag.
- Changes the seven-section vocabulary (`intent`, `structure`,
  `semantics`, `runtime`, `physical`, `evolution`, `governance`).
- Changes `ova check`'s exit code semantics.

Process:

1. Open a PR labeled `breaking`. The PR description names the
   downstream effect and the migration path.
2. Update the relevant module's md (intent or semantics) before
   touching code.
3. After merge, mention the change in [milestoneN.md](milestone0.md)
   for the active milestone.
4. Pre-1.0: bump minor. Post-1.0: bump major.

We do not run a compatibility shim layer pre-1.0. Users on alpha
versions are expected to read the changelog and migrate.

## Deprecation

When a feature is being phased out:

1. Mark its module `completion: deprecated` via `ova set`.
2. Add a top-of-file note in the module's `intent.md` explaining the
   replacement and the deadline ("removed in 0.5" or "after milestone
   X").
3. The CLI may emit a one-line stderr deprecation hint when the user
   touches the deprecated path; never block the call.
4. At the deadline, delete with `ova refactor mv` (to a graveyard) or
   straight removal in a `breaking`-labeled PR.

### `deprecated` vs "legacy"

`completion: deprecated` is the only formal status today. We use it
for any module that meets at least one of:

- has a documented replacement (in this repo or elsewhere),
- has a removal deadline (in a milestone or `physical.md`),
- is no longer accepting new behavior — only critical fixes.

In informal discussion you'll see "legacy" used for a module that is
still in production but does not meet the criteria above (no
replacement, no removal date, just frozen). We do **not** model
this as a separate `completion` state today. The original sample
that motivated the question — the `fractal-legacy` module covering
`src/fractal/` — turned out to genuinely satisfy the
deprecated-with-replacement-and-deadline shape and was removed in
Phase 5 ([milestone0 § Phase 5](milestone0.md#phase-5-旧代码退场-开源准备)).

If a second module appears that is "production, frozen, no
replacement, no deadline" and using `completion: deprecated` for it
would mislead readers, that is the trigger to add a sixth state
(`legacy`) via the breaking-change process above. Until then,
`deprecated` covers the ground; clarify the specific shape in the
module's `intent.md` rather than inventing schema.

See also [deferred-design.md](deferred-design.md) for the open
question of cross-repo arch references, which would interact with
how foreign-owned legacy modules are referenced.

## Public surface

Pre-1.0 we ship `0.x.y`; **minor bumps may break the contracts below,
patch bumps must not**. Post-1.0, breaking any of these requires a
major bump.

| Surface | What's stable | BC discharge mechanism |
| --- | --- | --- |
| **CLI command names** | `ova sync` / `check` / `ls` / `set` / `ack` / `audit` / `todo` / `roadmap` / `refactor` and all subcommands | rename / remove → deprecation cycle (stderr warn for ≥1 minor, then bump) |
| **CLI flag names** | every flag documented in `ova <cmd> --help` | rename / remove → deprecation cycle |
| **CLI exit codes** | `0` success, `1` validation/operation failure, `2` typer usage error | semantics change → major bump |
| **`--json` output shape** | every read command's `--json` body (top-level keys + per-row keys) | bump JSON shape `version` (TBD; not yet emitted) + write reader fallback in tooling that consumes it |
| **YAML schema** | `arch/index.yaml`, `arch/todo.yaml`, `arch/roadmap.yaml`, `arch/features.yaml` shape per their `schema_version` | lazy forward migration via `ova/src/ova/migrations.py`; future-version files raise `IncompatibleSchemaError` (= "upgrade ova") |
| **Md state file shape** | `arch/todos/<id>.md` frontmatter keys (`module` / `feature` / `type`) and required H1 / `## Acceptance` / `## Notes` headings; `arch/features/<id>.md` frontmatter keys (`modules` / `tags`) and required H1 / `## Description` / `## Acceptance` / `## Execution log` headings | additive frontmatter keys are non-breaking; renaming or removing requires bump |
| **Seven-section vocabulary** | `intent` / `structure` / `semantics` / `runtime` / `physical` / `evolution` / `governance` | adding a section is breaking; renaming or removing is breaking |
| **Module foundation policy** | `tech_stack.md` / `coding_standards.md` / `evolution.md` / `governance.md` exist at `arch/` root and are inherited by every module | renaming or splitting requires bump |

**Not part of the public surface** (free to change at any version):

- stdout text format (use `--json` if you parse output)
- stderr text format (it's hints for humans / agents)
- internal Python API: `ova.commands.*`, `ova.frontmatter`, `ova.migrations`, etc. signatures
- `--help` wording

## Schema migrations

Yaml schema changes go through `ova/src/ova/migrations.py`:

1. **Bump `SCHEMA_VERSION`** in the relevant command module
   (`commands/sync.py` for index.yaml, `commands/todo.py` for todo.yaml,
   `commands/roadmap.py` for roadmap.yaml).
2. **Write a migrator function** `_migrate_v<N>_to_v<N+1>(doc, arch_root) -> doc`
   in the same module. Don't set `schema_version` or save inside it —
   the framework does that. Migrators may write side files (e.g. the
   schema 1 → 2 todo migration generates `arch/todos/<id>.md`).
3. **Register it** in the module's `MIGRATORS` dict
   (`{previous_version: _migrate_v<N>_to_v<N+1>}`).
4. **Add a regression test** in `ova/tests/test_migrations.py` that
   seeds a v\<N\> fixture and asserts the v\<N+1\> shape after load.
5. **Update this file's "Public surface" table** if the bump renamed
   or removed any externally observable field.

Forward compatibility is automatic: a yaml file with `schema_version`
greater than `SCHEMA_VERSION` raises `IncompatibleSchemaError` with
an "upgrade ova" hint. A yaml file with no `schema_version` key (very
old ova) is treated as version 0 and walked forward.

Hand-editing yaml to migrate is forbidden — see
[milestone0 boundaries](milestone0.md#核心边界).

## What we don't do

- Long-term LTS branches. There is one supported line at any time
  pre-1.0.
- Patch backports for older minors pre-1.0.
- Auto-upgrades that mutate a user's `arch/` without their command.
