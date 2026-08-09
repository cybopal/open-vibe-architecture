# Open Vibe Architecture

This repo uses **`arch/`** (markdown system of record) + **`ova`** (Python CLI) to help contributors keep architecture and code aligned.

- Architecture lives in `arch/**.md`. State (`index.yaml` / `todo.yaml` / `roadmap.yaml`) is **only** written by `ova`; never hand-edit those files.
- Before touching code in a module, read its `arch/<module>/README.md` (§3.0 declaration block + body sections + answer matrix). The legacy 4-tile (`intent`/`structure`/`semantics`/`physical`) is deprecated.
- After touching code, run `ova check` and `ova check --rubric`. These validate architecture artifacts; they do not detect arbitrary code-only drift. Update completion / todo state via `ova set` / `ova todo` rather than editing yaml directly.
- Cross-references between modules use markdown relative links; renames go through `ova refactor mv`.
- For full workflow and decision rules, the `open-vibe-architecture` skill auto-loads on relevant tasks.

The legacy `src/fractal/` package is being phased out (milestone0 Phase 5); do not extend it. New work goes through `ova`.
