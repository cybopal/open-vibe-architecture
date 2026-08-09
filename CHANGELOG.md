# Changelog

This file tracks user-facing changes for `ova`. Pre-1.0 versions
do not maintain backward compatibility — see
[arch/evolution.md](arch/evolution.md#versioning) for the policy.

## Unreleased

### Added

- Intentionally broken structural-check demonstration under
  `ova/examples/structural-check-demo/` for a five-minute first run.
- Regression coverage for the demonstration's exact broken and repaired states.
- Repository-level public-surface policy with hashed private-identifier
  fingerprints plus generic local-path and private-network checks, enforced in
  CI without publishing the identifiers themselves.

### Changed

- Reframed the public alpha contract around capabilities that are implemented
  and directly testable. Code-to-document drift detection and coding-agent
  productivity uplift are now explicit open questions, not implied claims.
- Replaced the deprecated four-file Quickstart with the canonical single-README
  workflow in both English and Simplified Chinese documentation.
- CI now runs on Python 3.12 and 3.13 and dogfoods `ova check --rubric`.
- Updated contribution, security, issue, pull-request, package, and release
  documentation to match the current OVA product.
- Added cleanup instructions and pinned example fixtures to LF line endings so
  the demonstration remains reproducible across working-tree configurations.
- Included the demonstration in the source distribution so its regression test
  runs from both a repository checkout and an unpacked sdist.
- Replaced private dogfood repository names, module metrics, platform details,
  ticket ids, and developer paths with explicitly synthetic or anonymized
  examples throughout the public architecture corpus.

## 0.1.0 — Unpublished release candidate

Package version and release automation prepared for the first PyPI release.
The package is not on PyPI yet; use a development checkout until publication.

### Added

- **`ova check --rubric`** — the question-set-v1.3 §6.2 grader
  (`ova/src/ova/rubric.py`): parses the §3.0 declaration block + answer
  matrix, enforces baseline G1-G16 + declared-overlay coverage,
  answer-token validity, anchor resolution, **fold-consistency
  (declaration ↔ matrix) + freshness**, schema-version-aware. Mutation-tested.
- **README.md as the canonical module shape** — a module is now a folder
  with a `README.md` (single doc + §3.0 + answer matrix); the legacy 4-tile
  (`intent`/`structure`/`semantics`/`physical`) is deprecated and flagged by
  `--rubric`.
- **ova's own `arch/` migrated to v1.3** — the tool now passes its own
  `ova check --rubric` (dogfood).

### Added (post-milestone-0)

- **Schema-version migration framework** (`ova/src/ova/migrations.py`):
  generic dispatch + per-file `_migrate_*` functions. Forward-compat
  refusal on newer schemas (`IncompatibleSchemaError`); v0 files (no
  `schema_version` key) auto-stamped on first read.
- **`arch/evolution.md` "Public surface" table** mapping each
  contract (CLI names, flags, exit codes, `--json` shape, yaml
  schemas, md state file shapes) to its BC discharge mechanism.
- **PR template "Backwards compatibility" checklist** forcing every
  PR to think through yaml/CLI/exit-code/JSON impact.
- **Skill "Always do during execution" section** + branch F
  (Working a feature lifecycle) + branch E (Bootstrapping arch/ in
  a non-arch repo).
- **`coding_standards.md` "Mechanics vs decisions"** rule + "Adding
  a schema migration" 5-step how-to.
- **Feature concept** (`ova feature add/show/list`): files at
  `arch/features/<id>.md` with frontmatter (`modules: []`,
  `tags: []`), H1, `## Description`, `## Acceptance` checklist,
  `## Execution log`. Status derived on read from acceptance tick
  count: `unspecified` / `unverified` / `partial` / `verified`.
  ova does NOT parse, run, or validate acceptance bullets — only
  counts ticks.
- **`ova board [--by milestone|feature|tag|module|status|flat]`**:
  multi-perspective markdown / JSON render of milestones, features,
  todos. Pure read; never mutates state.
- **Milestone ↔ feature linkage** (single-direction):
  `roadmap.yaml` schema bumped 1 → 2 with `features: []` per
  milestone. New commands: `ova roadmap attach <m> <f...>`,
  `ova roadmap detach <m> <f...>`, `ova roadmap show <m>`. Plus
  `ova roadmap add --feature` (pre-attach), `ova feature add
  --milestone` (sugar), `ova todo set-feature <t> <f|--clear>`.
- **`ova check` new rules**: `feature_md_missing` (error),
  `feature_module_missing` (error), `todo_feature_missing` (error),
  `dangling_feature_ref` (error: milestone lists a non-existent
  feature id), `feature_in_multiple_milestones` (warn:
  non-`verified` feature attached to 2+ active milestones).
- **`ova refactor mv`** now also rewrites feature md `modules:`
  list and existing logic still rewrites todo md `module:`
  frontmatter on rename.
- **Todo schema 2** (md+yaml split): `arch/todo.yaml` carries
  state-only fields (id / path / status / created / completed /
  linked_mr); content lives in `arch/todos/<id>.md` (frontmatter:
  module / feature / type, H1, `## Acceptance` checklist,
  `## Notes`). Schema-1 todos auto-migrate on first read.

### Changed

- `ova roadmap list` table gains a feature-count column showing
  how many features each milestone has attached.
- `ova board --by milestone` now lists ONLY each milestone's
  attached features (previously mis-rendered every feature under
  every milestone). Trailing "features without a milestone" block
  shows unaffiliated features. JSON output gains
  `milestones[*].feature_ids` and top-level
  `unaffiliated_feature_ids`.

## milestone 0 rebuild

The repository was rebuilt around an `arch/` markdown system of
record plus the new `ova` CLI. The legacy `fractal` package, MCP
server, and accompanying docs were removed; git history preserves
the prior code under tags pointing at `fractal` 0.2.0.

### Added

- `ova` CLI with subcommands: `sync`, `check`, `ls`, `set`,
  `ack`, `audit`, `todo`, `roadmap`, `refactor`.
- `arch/` directory layout with seven section vocabulary
  (`intent` / `structure` / `semantics` / `runtime` / `physical` /
  `evolution` / `governance`) and four foundation files at the root
  (`tech_stack.md` / `coding_standards.md` / `evolution.md` /
  `governance.md`).
- Claude Code skill at
  `.claude/skills/open-vibe-architecture/SKILL.md` with the full
  decision tree.
- PostEdit hook at `.claude/hooks/arch-check.sh` that runs
  `ova check` automatically on edits under `arch/`.
- PR template at `.github/pull_request_template.md`.
- Self-hosted architecture: this repository's own `arch/` describes
  the `ova` package itself.

### Removed

- Legacy `src/fractal/` Python package and its MCP server.
- Legacy `docs/` directory (replaced by `arch/**.md`).
- Legacy root `tests/` and `examples/` directories.
- `AGENTS.md` Claude Code policy doc (replaced by `CLAUDE.md` plus
  the skill).
- Root `pyproject.toml` for the `fractal` package (the only
  remaining package metadata is `ova/pyproject.toml`).

## fractal 0.2.0 (historical)

Last release of the prior `fractal` package, before the milestone 0
rebuild. Preserved in git history; not reissued.

- Added English and Simplified Chinese localized resources for
  templates, prompts, rules, integration packs, and export strings.
- Added official integration packs for Codex, Claude, and Cursor.
- Added `doctor`, `templates show`, `integrations list`, and
  `integrations export` CLI commands.
- Added MCP discovery tools for template details, integration
  packs, and design capabilities.
- Made `document_language` affect localized resources and exports.
- Added real `engine` driver behavior by auto-advancing through
  prefilled downstream stages.
- Added governance docs, CI workflows, and release guidance.
