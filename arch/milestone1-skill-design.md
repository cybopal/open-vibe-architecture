# Milestone 1 — Skill Design (draft)

Date: 2026-05-01
Status: draft（待 Phase 1-2 CLI 实现后 promote 到 `.claude/skills/open-vibe-architecture/SKILL.md`）

设计基线：本 skill 的读者是 agent（Claude），不是人。所有内容按"agent 看完知道下一步该做什么"组织，不写背景叙述。

## SKILL.md 草案

```markdown
---
name: open-vibe-architecture
description: |
  Use when working in a repo that uses ova (open-vibe-architecture)
  for architecture-as-md. Triggers on: editing files under arch/,
  adding or modifying modules, changing tech_stack.md / coding_standards.md
  / repo-level evolution.md / governance.md, running ova commands, or
  any task that needs to reconcile code changes with the arch/ system
  of record. Do NOT use for arch/-less repos.
---

# open-vibe-architecture

This repo uses `arch/` (markdown system of record) + `ova` (Python CLI)
to keep architecture and code in sync. You are the agent that operates
both. Humans only read `arch/**.md` and `ova` output.

## Hard rules

- `arch/**.md`: you write narrative (intent, structure, semantics, …)
- `arch/*.yaml`: only `ova` writes; never hand-edit
- Before touching code, read the owning module's md
- After touching code, decide if md needs writing back; if yes, do it
- Run `ova check` after any non-trivial arch or code change
- Cross-references between modules use markdown relative links
  (e.g. `[errors](../errors/structure.md)`); never invent custom syntax

## Seven sections per module

`intent | structure | semantics | runtime | physical | evolution | governance`

- Required: `intent`, `structure`, `semantics`, `physical`
- Local optional: `runtime` (only if module has runtime specifics)
- Inherit from repo root: `evolution`, `governance` — only create local
  file when this module's policy actually diverges from repo-level

See `ova --help` for command surface; this skill teaches when to call
which, not the syntax.

## Decision tree

### A. Adding a new module

1. Decide path: `arch/<parent>/<new>/`
2. Write the 4 required section md files (intent first, then structure,
   semantics, physical)
3. Apply the recursive-split heuristic before going further:
   - structure lists ≥5 child components with distinct responsibilities → split
   - intent/semantics can't fit in ~150 lines → split
   - children have independent lifecycle / owner / evolution → split
   - children have internal contract boundaries → split
   - multiple unrelated evolution decisions in one module → split
   Do not split when: same responsibility just split by file size, or
   resulting submodules can't fill ≥2 sections each
4. Add cross-references to other modules via markdown relative links
5. `ova sync` so index.yaml registers the new module
6. `ova set <path> --completion planned --summary "<one line>"`
7. If concrete work items exist: `ova todo add ...`

### B. Modifying an existing module

1. Read `intent.md`, `structure.md`, `semantics.md` of the module first
2. If the change breaks intent → update `intent.md` BEFORE writing code
3. If the change is implementation-only → write code, then update
   `physical.md` (and `runtime.md` if relevant)
4. If completion advanced (e.g. partial → implemented) → `ova set
   <path> --completion <new>`
5. If a tracked todo is closed by this change → `ova todo done <id>`
   or `ova todo link-mr <id> <mr-url>`

### C. Foundation file changed (tech_stack / coding_standards / repo-level evolution / governance)

1. `ova audit foundation` — returns affected modules with confidence:
   - `high`: module explicitly references the changed file
   - `low`: module only inherits implicitly
2. For each `high`: read the diff + the module's mds, judge semantic
   impact, update mds and `ova set --updated` if affected
3. For each `low`: usually `ova ack <module> --foundation <name>`
   after a quick read; if real impact found, treat as `high`
4. Never silently bump foundation_seen hashes without reading

### D. Starting a new PR

1. `ova todo` — see all manual + generated todos in one place
2. Pick an item, identify the modules it touches
3. Follow A / B / C above as appropriate
4. Fill the PR template: affected modules, md updated y/n, todo id

## Never do

- Hand-edit `arch/index.yaml` / `arch/todo.yaml` / `arch/roadmap.yaml`
- Write status/score/completion as prose inside module md
- Skip the module md and edit code directly
- Create placeholder modules with no intent
- Invent cross-reference syntax other than markdown relative links

## Always do first

- Before code change in a module: read its md
- Before changing a foundation file: `ova audit foundation` to scope impact
- When unsure of arch state: `ova check` to surface current invariants
- When picking work: `ova todo` to see the unified backlog
```

## 设计要点（不进 SKILL.md，只供本 milestone review）

- **触发关键词**写在 description 里，确保 Claude 在 `arch/` 仓库召回；同时写明 "Do NOT use for arch/-less repos" 防止过度召回
- **不塞命令清单**：所有具体命令规格指向 `ova --help`，skill 只讲"什么场景调什么类的命令"
- **决策树按场景而非按命令组织**：agent 看 task 类型（新增 / 修改 / foundation / PR）就能定位流程
- **"Hard rules" 是单向不变量**：把不可违反的边界放最前，让 Claude 即使只读了开头也能拿到关键约束
- **四种"Always do first"** 直接对应 four-class scenario 的入口操作，降低 Claude 决策成本

## 与 CLAUDE.md 的分工

| 文件 | 长度 | 内容 | 触发 |
| --- | --- | --- | --- |
| `CLAUDE.md` | 5-10 行 | 项目用 ova、入口在 skill、一条铁律（动 code 前看 md） | 永远在上下文 |
| skill | 一屏 | 决策树 + 边界 + 高频错误 | 命中关键词召回 |
| `ova --help` | 完整 | 命令规格 SoT | Claude 实际调用前查 |

## 待 Phase 3 验证

- skill 描述的"触发关键词"在干净仓库里是否真的会被召回（在不同 task 文案上测试）
- 决策树长度是否让 agent 在做小任务时也愿意全读（如果太长会跳过）
- 错误消息 + skill 决策树是否能让 agent 在 `ova check` 失败时立即定位修复方向，无需问用户
