# Deferred Design

Open design questions we have explicitly decided **not** to answer
yet. Each entry names the question, lists the options we considered,
explains why we deferred, and states the signal that would trigger
picking it back up.

This file is a parking lot, not a roadmap. Entries here are not
scheduled — they live here precisely because we don't have enough
signal to schedule them. When an entry gets answered, move the
conclusion into the relevant module's md (or a foundation file) and
delete the entry.

---

## D-001 — Cross-repo arch references

**Question.** How does `arch/` in repo A reference a module owned by
repo B? Today every cross-reference is a markdown relative path
inside one tree; that scheme breaks the moment a module's owner
lives in a different repository.

**Concrete trigger.** A consuming repo wants to declare "my service
depends on `shared-utils:utils/auth`" with the same kind of link
fidelity (`ova check`, `ova refactor mv` rewrites) we get inside one
repo.

### Options considered

- **Full GitHub URL.** `[utils](https://github.com/example-org/shared-utils/blob/main/arch/utils/intent.md)`.
  - Pro: works today, no schema change, `is_external_url` already
    skips it.
  - Con: `ova check` cannot validate the target; no version pin
    (target file may have moved); ugly to read; URL rot.
- **Registered external sources + short prefix.** Add an
  `external_sources` map to `arch/index.yaml`:
    ```yaml
    external_sources:
      shared-utils:
        url: https://github.com/example-org/shared-utils
        ref: v0.3.1
    ```
    Reference syntax `[utils](shared-utils:utils/intent.md)`. `ova
    check` validates the prefix exists; optionally fetches the
    remote tree to validate the path.
  - Pro: explicit version pin; readable; ova has a hook to extend.
  - Con: violates "no custom link scheme" hard rule
    ([milestone0 § 跨引用语法](milestone0.md#跨引用语法已定)) — the
    rule may need to be relaxed to "no custom scheme **for in-repo
    references**".
- **git submodule / subtree of `arch/`.** Pull the foreign repo's
  `arch/` into the local tree under `arch/_external/<name>/`.
  - Pro: relative-path links keep working unchanged.
  - Con: submodules are a known footgun; fetch cost; conflates
    code-level dependency with arch-level dependency.
- **Do nothing; mention in prose.** Cross-repo dependencies live in
  `overview.md` as plain English — no machine-checkable link.
  - Pro: zero design cost; doesn't lock us in.
  - Con: no validation, no rewrite-on-rename, no audit signal.

### Why deferred

Three sub-questions are unanswered and we don't yet have a real
multi-repo scenario to ground the answers:

1. **Version pinning.** When the foreign repo's module changes, is
   ours considered drifted? On what cadence does `ova audit`
   re-resolve the foreign hash?
2. **Visibility.** What if the foreign repo is private? Does `ova
   check` need credentials? How do CI runs validate links they
   cannot fetch?
3. **`ova check` semantics.** Is the goal a fast offline check
   (validate prefix only) or a full remote validation (fetch and
   resolve the path + anchor)? They imply very different
   performance and dependency profiles.

Picking an option without answers to those three locks us into a
shape that's hard to revisit later.

### Trigger to pick this back up

Either of:

- Two repos in the same organization that are actively cross-linked
  in their `overview.md` prose, with at least one ongoing PR that
  would have benefited from `ova refactor mv` rewriting the foreign
  link.
- A user (open-source, post-Phase 5) files an issue asking how to
  reference a module from another repo.

Until one of those lands, the answer remains "do not link across
repos; describe the dependency in `overview.md` prose."

### Interaction with other deferred work

- **Legacy classification** ([evolution § deprecated vs legacy](evolution.md#deprecated-vs-legacy)):
  if cross-repo references land, foreign-owned legacy modules need
  an unambiguous status that doesn't depend on the foreign repo's
  `completion` field — which we don't control.
- **i18n** ([D-002](#d-002-view-layer-full-arch-i18n)):
  cross-repo references must specify language variant or be
  language-agnostic; design TBD.

---

## D-002 — View layer / full arch/ i18n

**Question.** Should `ova` (or a sibling tool) ship a read-only
*view layer* over `arch/**.md` — a renderer / browser / static
site / query surface — and if so, can that view layer subsume
deeper i18n needs (translations rendered side-by-side, alternate
language presentations) instead of forcing parity into the source
md files?

**Concrete trigger.** Some combination of:

- a real translation team forms and asks for arch/ in a non-English
  language without willing to pay the "every PR maintains both
  source and translated md" tax;
- contributors ask for a browse-friendly rendering (linked TOC,
  cross-module navigation, drift / completion overlays) beyond what
  reading raw md gives;
- multiple `arch/` trees coexist (cross-repo, see
  [D-001](#d-001-cross-repo-arch-references)) and need a unified
  reader.

### Background — why this is one entry

milestone 0 originally scoped Phase 6 as full arch/ i18n: every
module md gets `*.zh-CN.md` siblings, `ova check` enforces parity,
skill / errors / templates localized at runtime. At milestone 0
closeout we walked that back ([milestone0 § Phase 6](milestone0.md#phase-6-i18n重新评估后缩减范围))
because:

- pre-1.0 has no translation team; forcing every PR to update two
  copies of every md doubles work for an audience of zero;
- agents (Claude, Codex, Cursor) read English fine — non-English
  users mostly need the *user-facing* docs (README, CONTRIBUTING)
  translated, not the architecture md;
- translation drift is harder to detect than code drift; "parity
  check" in `ova check` just enforces "same section names exist",
  not "the content actually matches".

The cleaner path — when there *is* demand — is a view layer that
reads the canonical English md, optionally pairs it with a
translated overlay (stored separately, e.g.
`arch_translations/zh-CN/<module>/intent.md`), and presents both
side-by-side. The source-of-truth stays single-language; the view
layer absorbs the bilingual presentation cost.

This is also how milestone 0 originally classified rendering
itself: explicitly excluded from the rebuild
([milestone0 § 不做](milestone0.md#不做明确排除) — "TUI / monitor /
渲染层"), to be revisited when there's a concrete reader need.

### Options considered

- **Static site generator** (mdbook, MkDocs, Docusaurus) with a
  lightweight `ova` plugin that surfaces completion / drift /
  todos as overlays.
  - Pro: existing tooling; familiar to readers; handles translations
    via the framework's built-in i18n.
  - Con: two systems to keep aligned; another release surface.
- **Custom static renderer** built into `ova` (`ova render`).
  - Pro: single tool; can directly use `ova check` / `audit`
    output as native overlays.
  - Con: maintain another HTML pipeline; reinvents what generic
    SSGs already do well.
- **Web service** (FastAPI / similar) reading arch/ live.
  - Pro: drift / todo state always fresh.
  - Con: hosting; not local-first; conflicts with arch/ being a
    repo-bound system of record.
- **Translation overlay only, no renderer** — store translations
  under `arch_translations/<lang>/...` paired by relative path, no
  parity enforcement, raw-md reading on both sides.
  - Pro: minimal new infra; handles the bilingual case without a
    renderer.
  - Con: no tooling to keep them in sync; readers must manually
    pair files.

### Why deferred

No concrete demand yet. The view layer's design hinges on which
pain it's actually solving:

1. "Browse arch/ comfortably" wants a renderer.
2. "Read arch/ in another language" wants translation overlays.
3. "Cross-repo arch index" wants a multi-tree reader (see
   [D-001](#d-001-cross-repo-arch-references)).

Designing for one without seeing which is the real ask gates the
others poorly. We should pick the option that maps to the trigger
that fired, not pre-build all three.

### Trigger to pick this back up

Any of:

- A non-English contributor team forms and the bilingual user docs
  (README, CONTRIBUTING) prove insufficient — they need module-level
  arch md in their language.
- An open-source user files an issue asking for a rendered docs
  site or for arch/ navigation beyond raw md.
- D-001 (cross-repo references) gets answered, and the answer
  requires a unified reader to make the cross-repo links useful.

### Interaction with other deferred work

- **D-001 cross-repo references**: a view layer is the natural place
  to render cross-repo links (especially with version pin /
  visibility / fetch logic).
- **Module md `runtime.md`**: a view could overlay live state
  (process tree, deployments) without polluting the source md.

### Survey — 2026-06-18 (decision: stay deferred)

A prior-art design survey was run for the render/view layer (14 options:
docs-as-code / SSOT-CQRS / pipes-and-filters patterns; MkDocs+Material,
Sphinx+MyST, mdBook, Docusaurus, Backstage TechDocs, Pelican, Zensical,
mkdocs-gen-files, mkdocs-static-i18n; and a from-scratch `ova render`).

**Decision: keep D-002 deferred.** None of the three triggers above has
fired — there is no imminent need for a polished docs site, so committing
to a renderer dependency now (for what may only ever be local markdown
browsing) is premature. Ship the Python checker layer first.

**If re-triggered, the lead candidate is `Material for MkDocs` +
`mkdocs-gen-files`**: a one-file build hook reads `ova check --rubric` /
`ova board --json` and writes derived pages + per-module badges into
MkDocs' in-memory virtual FS, so `arch/**/README.md` is provably never
mutated (the renderer stays a CQRS read-projection); pure-Python, no second
toolchain. Caveat: the MkDocs base is in maintenance/sunset — the bounded
exit is **Zensical** (same team, reads the same `mkdocs.yml`). The
i18n-first alternative is **Sphinx + MyST** (best gettext i18n, but heavier
`conf.py` boilerplate fights the low-maintenance priority). Build-from-
scratch is unjustified given `mkdocs-gen-files` already provides the exact
overlay seam.

(Full comparison + rendered HTML decision page produced by the
`design-survey` skill; kept outside the repo as a working artifact.)
