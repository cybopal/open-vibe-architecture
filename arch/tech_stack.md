# Tech Stack

Decisions fixed before module-level work. Changing anything here
requires `ova audit` and consenting updates from every module that
references the changed file.

## Primary language

**Python ≥3.12.** The system-of-record is markdown; the CLI is the only
code surface that ships. Python is the lowest-friction language for a
yaml round-trip + filesystem CLI, and matched the legacy `src/fractal/`
runtime (removed in Phase 5) so contributors didn't context-switch
during the rebuild.

No second language. If the tool ever needs anything outside Python's
reach, that is a signal to revisit this decision, not to add a sidecar.

## Build and packaging

- **Build backend**: `hatchling` (declared in `ova/pyproject.toml`).
- **Layout**: `ova/src/ova/` (src layout — prevents accidental imports
  from the working tree during tests).
- **Distribution**: PyPI as `ova`. Phase 5 deliverable.

## Dependency management

- **Lock + venv**: `uv` (lockfile at `ova/uv.lock`).
- **Install for development**: `uv pip install -e .[dev]` from `ova/`.
- **No global `pip install`** — reproducibility lives in the lockfile.

## Runtime dependencies (kept deliberately small)

| Package | Floor | Why |
| --- | --- | --- |
| `ruamel.yaml` | ≥0.18 | Only round-trip YAML library that preserves comments, key order, and anchors — the mutate commands require this. PyYAML rewrites the file. |
| `typer` | ≥0.12 | Declarative click wrapper; agents read `--help` to decide which command to run, and typer's auto-generated help is enough without us hand-rolling argparse. |

Adding a new runtime dep requires a written rationale in the depending
module's `physical.md` and a one-line entry here.

## Dev dependencies

| Package | Floor | Why |
| --- | --- | --- |
| `pytest` | ≥8.0 | Test runner. No alternate framework. |
| `ruff` | ≥0.15 | Lint + format. `target-version = "py312"`, `line-length = 120`. Configured in `ova/pyproject.toml`. Runs as `uvx ruff check` / `uvx ruff format` (no install needed) or after `uv pip install -e .[dev]`. |

## What is explicitly out of scope

- **Async runtime** — every operation is filesystem + yaml; sync code is
  faster to write, faster to read, and easier to test.
- **Database** — yaml on disk is the database.
- **Web framework** — there is no service to serve.
- **TUI / colored output / interactive prompts** — agents are the user;
  see [coding_standards.md#agent-facing-output](coding_standards.md#agent-facing-output).
- **MCP server** — explicitly rejected in [milestone0](milestone0.md);
  the skill + hook combination replaces it.
