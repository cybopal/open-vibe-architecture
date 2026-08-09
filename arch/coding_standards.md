# Coding Standards

Rules that apply repo-wide. Module-level deviations require a local
`coding_standards.md` (none currently exist).

## Module organization

- `ova/src/ova/<area>.py` for cross-command utilities (yaml_io, paths,
  fs_scan, topology).
- `ova/src/ova/commands/<verb>.py` for each subcommand. One file per
  user-visible command, named after the command (`sync.py`, `check.py`,
  `set_module.py`, …).
- `ova/src/ova/cli.py` only wires typer subcommands; no business logic.
- Module md under `arch/` mirrors logical structure, not file layout
  one-to-one — see [structure decomposition rules](milestone0.md#递归拆分规则).

## Naming

- Snake-case for files, functions, variables.
- `set_module.py` (not `set.py`) because `set` is a builtin and shadows
  in imports; the typer command is exposed as `ova set`.
- Public helpers in module-level modules export a small surface (≤5
  functions) — if the surface grows past that, split the module.

## Error handling

- `ova` commands exit non-zero on failure with a single-line error to
  stderr. The error message MUST include a next-action hint ("run
  `ova sync` to register the module", not "module not found").
- Internal helpers raise specific exceptions (`FileNotFoundError`,
  `ValueError`, custom `OvaError` subclasses) — no `except Exception`
  outside the typer command boundary.
- Never silently swallow yaml parse errors — surface the file path and
  line number.

## Agent-facing output

The CLI is invoked by Claude. Output is consumed token-by-token, so:

- **No colors, no spinners, no progress bars.**
- **No interactive prompts** — agents cannot answer; commands either
  succeed, fail with a hint, or accept all decisions via flags.
- **`--json` for queries** — `ls`, `audit`, `todo list`, `roadmap list`
  must support `--json` for structured consumption.
- **`--help` is a decision aid** — every command's docstring tells the
  agent *when* to call it, not just *how*.
- **stderr carries hints**, stdout carries data. Agents pipe stdout.

## Tests

- `pytest` only. Fixture data under `ova/tests/fixtures/`.
- One test file per source module: `test_<source>.py`.
- Every command has at least one happy-path and one error-path test.
- Tests must not require network or external services.
- `cd ova && .venv/bin/pytest -q` is the canonical run command.

## Lint and format

- `ruff` is the only lint and format tool. Configured in
  `ova/pyproject.toml` (`target-version = "py312"`, `line-length =
  120`).
- Rule selection: `E`, `F`, `I`, `B`, `UP`.
  - `E` / `F` — pycodestyle errors + pyflakes (default).
  - `I` — import order (isort-equivalent), auto-fixed.
  - `B` — bugbear; common Python gotchas. The most-likely manual
    fix is `B904` (raise inside `except` must use
    `raise ... from exc` or `raise ... from None`); the convention
    is `from exc` to preserve the chain for debugging.
  - `UP` — pyupgrade; modernize syntax for `target-version`. Most
    common fix is `UP045`: `Optional[X]` → `X | None` (PEP 604).
- Run before opening a PR:
  - `cd ova && .venv/bin/ruff check src tests ../tools`
  - `cd ova && .venv/bin/ruff format --check src tests ../tools`
- Fix anything ruff flags. `ruff check --fix` is safe; review
  `ruff format` diffs before applying because the formatter will
  collapse multi-line constructs that fit within `line-length`.
- Multi-line string fixtures used as test data (e.g. md content in
  `tests/test_topology.py`) should use `textwrap.dedent` on a
  triple-quoted string. ruff format leaves those alone, but it
  collapses adjacent-literal concatenations into a single physical
  line, which destroys data-as-code readability.

## Documentation language

- Module md and architecture docs: written in the language the working
  team uses (currently Chinese for design/discussion documents,
  English for foundational and code-adjacent files).
- All identifiers, comments, commit messages, and CLI help strings:
  English.
- Phase 6 will introduce `*.zh-CN.md` style language variants for
  module md; until then, mixed is acceptable.

## Commits

- Imperative mood, present tense, no trailing period in the subject.
- Subject ≤72 chars; wrap body at 80.
- Reference `arch/` modules, todo ids, or milestone numbers when
  relevant — they're the durable handles.
- `https://claude.ai/code/...` trailer when the commit was authored
  through Claude Code.

## State files: yaml is the index, md is the content

The general rule across `arch/`: yaml files are the **index**
(machine-readable state, written only by `ova`); md files are the
**content** (rich prose, written by humans / agents). Agents writing
yaml have a habit of being terse; pushing content into md keeps
descriptions, acceptance criteria, and execution logs verbose
enough to be useful.

This applies to:

| Concept | Content (md, agent-written) | Index (yaml, ova-managed) |
| --- | --- | --- |
| Module | `arch/<module>/intent.md` etc. (7-section) | `arch/index.yaml` |
| Todo | `arch/todos/<id>.md` | `arch/todo.yaml` |
| Feature | `arch/features/<id>.md` | `arch/features.yaml` |
| Milestone | `arch/milestone<N>.md` (loose binding pre-1.0) | `arch/roadmap.yaml` |

### Todo md format

Each persistent todo is a file at `arch/todos/<id>.md`. Required
shape:

```markdown
---
module: ova/commands
feature: F-001       # optional, parent feature id
type: feature        # optional: feature / fix / refactor / chore / docs
---

# title here (single H1, used as the display title)

## Acceptance

- [ ] machine-checkable bullet (see "Acceptance phrases" below)
- [ ] another bullet
- [ ] anything not in the registry is treated as "manual review"

## Notes

Free prose. Design discussion, gotchas, links, anything useful for
whoever picks the todo up.
```

`arch/todo.yaml` then carries only the **state-only** fields per
todo: `id`, `path` (relative to `arch/`), `status` (open / done /
abandoned), `created`, `completed`, `linked_mr`. Module / feature /
type / title live in the md and are read by `ova` at list time.

### Feature md format

Feature md files live at `arch/features/<id>.md`. Required shape:

```markdown
---
modules: [ova/cli, ova/io]   # list of module ids this feature touches
tags: [auth, perf]           # free-form labels; agent decides
---

# title (single H1, used as display title)

## Description

What this feature is, in prose.

## Acceptance

- [ ] free-form criterion (any text the agent decides constitutes "done")
- [ ] another bullet
- [x] tick when verified

## Execution log

### YYYY-MM-DD — short note

What changed, what was decided, links to PRs.
```

`arch/features.yaml` carries only state-only fields per feature:
`id`, `path`, `created`. **Status is derived on read** from
acceptance ticks (`unspecified` / `unverified` / `partial` /
`verified` — see `ova feature list`).

### Acceptance is free text

Acceptance bullets in todo md and feature md are **free-form text**:
the agent decides what each criterion means and ticks it when
satisfied. ova does NOT parse, run, or validate the bullet content
— it only counts `[ ]` vs `[x]`. A bullet may describe:

- a unit test (any framework: pytest, go test, jest, cargo test, etc.)
- an integration / e2e scenario
- manual joint-debug ("联调") procedure
- benchmark threshold ("p99 < 50ms after 1k req warmup")
- production observation ("running 7 days without crash")
- anything else the agent considers proof of done

ova is a filesystem + yaml + render tool, not a test runner. Test
execution is the agent's / project's responsibility — ova just
records what was ticked.

### Suggested tag vocabulary (soft)

Tags are free-form arrays in feature md frontmatter. To reduce
typo divergence on common categories, prefer these when applicable
(not enforced; just a softer convention):

- domain: `auth`, `payments`, `search`, `infra`
- concern: `perf`, `security`, `a11y`, `i18n`, `ux`
- lifecycle: `experiment`, `tech-debt`, `cleanup`, `migration`
- audience: `internal`, `public-api`, `cli`

## Mechanics vs decisions

ova provides **mechanics** (move, sync, check, todo state, schema
migration); architectural **decisions** (when to split a module,
where to draw module boundaries, what to name things, when to ack
drift, when to retire a module) live with the agent through the
skill decision tree + module md.

Concrete consequences:

- ova commands MUST NOT embed "do X then Y then Z" workflow
  sequences. If you find yourself adding a command that runs other
  commands in a fixed order, stop — that's the skill's job.
- README / examples / templates demonstrate **mechanics** (input → output),
  never **prescribed workflow** ("first build a shallow module, then
  split"). Workflow recommendations belong in the skill, where
  they're recall-context-aware.
- New commands face the same test: would documenting it require
  writing "and now you should..." instructions? That's a smell that
  the command crossed the line.

Violation example: `ova bootstrap` (rejected during planning) would
have run "create arch/, write 5 foundation md stubs, identify modules,
mkdir + write 4 sections each" — that's prescribed workflow, not
mechanics. The replacement is `ova module add <path>` (single-module
skeleton, no sequence), with the workflow living in skill branch E.

## Adding a schema migration

When a yaml file's shape changes, follow the pattern documented in
[evolution.md § Schema migrations](evolution.md#schema-migrations):

1. Bump `SCHEMA_VERSION` in `ova/src/ova/commands/<file>.py`.
2. Write a `_migrate_v<N>_to_v<N+1>(doc, arch_root) -> doc` function
   in the same file. Do NOT set `schema_version` or save inside it —
   the framework in `ova.migrations.migrate_doc` does both. The
   migrator may write side files (e.g. generating per-todo md during
   the schema 1 → 2 todo migration).
3. Register the migrator in the module's `MIGRATORS` dict, keyed by
   "from-version".
4. Add a regression test in `ova/tests/test_migrations.py` that seeds
   a v\<N\> fixture and asserts the post-migration state.
5. Update [evolution.md "Public surface"](evolution.md#public-surface)
   if the bump renamed or removed any externally observable field.

The framework handles forward-compat (newer-than-supported version
raises `IncompatibleSchemaError`) and the v0-without-schema-version
case (treated as v0 → walk forward). You don't need to special-case
either in the migrator.

## What we don't enforce

- Type coverage percentage (use type hints freely; no mypy gate yet).
- Docstring format on every function (write them when intent isn't
  obvious from the signature; default to none).
- Import ordering beyond what `ruff` configures.
