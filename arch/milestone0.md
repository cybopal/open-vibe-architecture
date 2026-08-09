# Milestone 0 — Rebuild Plan

Date: 2026-05-01
Status: draft

## 目标

- 抛弃 MCP 驱动
- `arch/` 文件夹 + md 为最小控制单位（已在裸 Claude 上验证可行）
- yaml 持有可原子变更的状态（index / todo / roadmap / completion）
- Python CLI 做 sync / mutate / lint / query（开源分发）
- Skill + `CLAUDE.md` + MR 模板共同教 Claude 与人类协作者

## 不做（明确排除）

- MCP server / adapter
- Rust 重写（Python ruamel.yaml 已能满足 yaml round-trip）
- 1:1 老 fractal Python → 新 Python 翻译；老代码当遗产读，不当蓝本
- TUI / monitor / 渲染层
- CLI 写 md 内容、打分、生成 summary
- 试图通过工具完全消除 arch ↔ code 漂移（接受漂移 + 定期 audit）

## 设计基线（最重要）

**`ova` CLI 是给 agent（Claude）调用的工具，不是给人用的。人只读 `arch/` 下的 md 和 `ova` 的输出。**

由此推导出：

- CLI 输出默认结构化、信息完整，token-efficient 优先于人类排版
- `--help` 写决策准则（"什么情况用这个命令"）而不是只列语法 —— Claude 读 help 决定调不调
- 错误消息必须自带"下一步该做什么"，因为 Claude 读完 stderr 立即决策
- **不做**：彩色输出、TUI、交互式 prompt、确认对话框（agent 无法回答）
- 语义判断（"这个 diff 真的影响哪些 module"）不在 CLI 范围 —— CLI 只给结构信号（谁显式引用、谁默认继承），语义由 Claude 在 audit 时判断
- 仓库 `.claude/settings.json` 必须预授权 `ova *` 子命令，否则 permission prompt 会成为最大噪音源

人类的接触面：

- 读 `arch/**.md`（系统 of record）
- 读 `ova todo` / `ova check` 输出（看当下状态）
- 审 PR、审 audit 结论
- **不**手动调 `ova set` / `ova todo add`

## 命名（已定）

| 角色 | 名字 | 备注 |
| --- | --- | --- |
| PyPI 包名 | `ova` | 已确认在 PyPI 未占用（JSON API 404） |
| CLI binary | `ova` | 三字符、好打、与包名一致 |
| Skill 名 | `open-vibe-architecture` | 与 repo 一致，SEO / 召回友好 |
| Repo | `open-vibe-architecture` | 不改名 |

老 `fractal` 包名保留为 legacy，不再 release。

## 核心边界

- **md**：叙述、设计意图、tradeoff、约束。Claude / 人类写。
- **yaml**：状态、原子事实、可机器消费的 index。CLI 写，人类与 Claude 不手编。
- **CLI**：约束执行 + 状态 mutate，不产生散文。**调用方是 agent，不是人。**
- **Skill**：导航 + 决策树，不塞模板。
- **MR 模板 / 仓库级 prompt**：把"需求 → 设计 → todo → 代码 → MR"的链路串起来，作为 audit 的入口。

## 七 section 术语

继承自老仓库 `src/fractal/core/resolved.py:23` 的 `SECTION_NAMES`：

```
intent | structure | semantics | runtime | physical | evolution | governance
```

注意：这是横向语义切片，**不是**纵向分层（UI/Core/Infra 那种 layer）。整套新设计统一用 "section" 这个词。

Sparse 原则继承自 `src/fractal/resources/prompts/recursive_decomposition.md:9`：不强求每个节点 7 section 全填。

## 目录约定（草案）

```
arch/
  overview.md              # 总架构 / 跨模块说明
  tech_stack.md            # 语言、运行时、构建/依赖工具及理由（开发前置决策）
  coding_standards.md      # 命名、错误处理、测试、文档、提交规范
  evolution.md             # 仓库级演进策略（默认被所有 module 继承）
  governance.md            # 仓库级治理（owner、决策流程、变更门槛；默认被所有 module 继承）
  index.yaml               # 模块清单 + completion + updated + summary（递归扁平视图）
  roadmap.yaml             # 里程碑 + 状态
  todo.yaml                # 原子 todo（id / module / status / linked_mr / notes）
  milestone0.md            # 本文件
  <module>/
    intent.md
    structure.md
    semantics.md
    physical.md
    runtime.md         (optional)
    evolution.md       (optional, 仅当与仓库级不同)
    governance.md      (optional, 仅当与仓库级不同)
    <submodule>/           # 递归：同样 7 section 形态
      intent.md
      ...
      <subsubmodule>/      # 继续递归直至模块大小合适
        ...
```

### 七 section 默认填写规则

- 默认必填：`intent` / `structure` / `semantics` / `physical`
- 局部可选：`runtime`（仅当 module 有运行时差异）
- **默认从仓库根继承**：`evolution` / `governance`
  - module 不创建本地 md = 默认引用 `arch/evolution.md` / `arch/governance.md`
  - 只在 module 与仓库级策略**有偏差**时才创建本地 md，并在文件头声明覆盖范围
- CLI sync 时缺失文件不报错，只在 `index.yaml` 标 `inherited` 或 `missing`

### 递归拆分规则

`arch/` 是递归结构。每个 module 文件夹内既可以是叶子（只有 7 section md），也可以再嵌套 `<submodule>/`。

Agent 在开始实现一个 module 之前，必须先判断它是否需要继续拆分。继续拆分的信号（任一命中即考虑拆）：

- `structure.md` 列出的子组件 ≥ 5 个，且子组件之间职责差异明显
- 单一 module 的 intent / semantics 无法在一页 md（约 ~150 行）内说清
- 子组件之间有独立的 lifecycle、owner 或演进节奏
- 子组件之间存在内部接口边界（不只是函数调用，而是契约）
- 同一 module 出现多个不相关的 evolution 决策

不该拆的信号：

- 子组件只是同一职责的实现拆分
- 拆分后每个子 module 都填不出 ≥ 2 个 section
- 拆分理由是"代码行数多"而非"语义边界多"

CLI 不强制拆分粒度，但 `ova check` 会对"列出子组件 ≥ 8 个但没有 submodule 文件夹"发警告。

### Arch 根层的开发前置决策

`arch/` 根除了模块结构，还必须在开发前固化四类基础决策：

- `tech_stack.md`：主语言、次语言（如有）、运行时版本、构建/依赖管理、关键三方库选型及理由
- `coding_standards.md`：命名、模块组织、错误处理范式、日志、测试约定、提交信息、文档语言
- `evolution.md`：默认演进策略（版本节奏、破坏性变更门槛、deprecation 流程）
- `governance.md`：默认治理（owner 模型、review 要求、决策记录方式）

后两份默认被所有 module 继承，可在 module 级覆盖。四份文件的存在性由 `ova check` 强制（缺失即 fail）。

## 同步策略：接受漂移 + 多点 audit

不存在自动保证 arch ↔ code 一致的银弹。设计上接受漂移，靠以下手段把漂移控制在可观察、可定期清理的范围：

- **`completion` 字段**：每个 module 在 `index.yaml` 持有完成度，沿用老 fractal 的五档：
  - `planned` — 设计存在但未开始实现
  - `partial` — 部分实现
  - `implemented` — 完整实现且与设计一致
  - `diverged` — 代码存在但已经偏离设计意图（最有价值的一档，audit 信号源）
  - `deprecated` — 兼容保留，不再演进
- **`updated` + 文件 mtime 对比**：CLI 标记 stale module（updated 远早于实际代码 mtime）
- **MR 模板**：每个 MR 必须填"涉及的 arch module"和"是否需要更新对应 md"两栏；模板进 `.github/pull_request_template.md`
- **仓库级开发提示**：`CLAUDE.md` 顶部 + skill 决策树都强制"动 code 前先看 module md，动完看是否要回写 md"
- **todo 链路**：从需求到 MR 全程在 `todo.yaml` 留 id，MR 关闭时 CLI 触发对应 todo 的 close 提示
- **定期 audit**：`ova audit` 命令一次性列出所有 stale / inherited 与 actual 偏差超过阈值的 module，作为人或 Claude 周期性清理的入口

明确放弃的：CI 强制 arch 同步、自动从代码反推 md。这两条要么过度阻塞开发，要么生成的 md 没人读。

## 跨引用语法（已定）

**所有 module / section 之间的引用统一用 markdown 相对路径**，例如：

```markdown
依赖 [errors](../errors/structure.md) 的错误码定义。
覆盖仓库级 [governance](../../governance.md) 的 review 流程。
本接口实现 [parser API](../parser/semantics.md#public-api)。
```

理由：

- 人类可读、IDE / GitHub 原生渲染可点
- 引用路径**就是**实际的目录拓扑关系（深度可读、跨模块跳跃可见）
- 不引入自定义 scheme，没有 lock-in

代价（已有应对）：

- module 改名 / 移动需要全局 rewrite → 由 `ova refactor mv <old> <new>` 兜底，不让人手做
- 跨多层模块引用路径会很长 → 这本身就是"耦合过远"的信号，值得在 review 时看见

### 拓扑双向校验

`ova check` 把"目录拓扑"和"markdown 拓扑"当两个独立来源交叉验证：

- **Folder graph**：扫 `arch/` 目录树，得到父子 / 兄弟 / 嵌套深度
- **Markdown graph**：解析所有 md 里的相对链接，得到声明的依赖与 children
- **Mismatch 类型**：
  - parent 的 `structure.md` 列了 child A/B，但目录只有 A → declared-but-missing
  - 目录有 child C，但 parent 的 `structure.md` 没提 → orphan folder
  - 引用 `../../core/utils/structure.md` 指向不存在的 path → broken link
  - heading anchor `#error-codes` 在目标文件中不存在 → broken anchor
  - A → B 且 B → A 的非层级引用 → circular dependency 警告

这套双重 source of truth 是接受漂移策略的关键补丁：人和 Claude 写 md 时不用手维护索引，CLI 周期性 audit 时一次拉出所有不一致。

## Phases

### Phase 0 — 基础结构

- 初始化 `ova` Python 包（`uv` 或 `hatch`，与老 `src/fractal/` 隔离）
- 一个 yaml round-trip spike：用 `ruamel.yaml` 读 → 改一个字段 → 写回，验证保留注释和 key 顺序
- **退出条件**：spike 通过

### Phase 1 — Python CLI MVP

- `ova sync`         文件系统 ↔ index.yaml 对账
- `ova check`        schema + 七 section 必填 + 拓扑双向校验（folder ↔ markdown）+ broken link / anchor / circular ref
- `ova ls` / `--json`  查询
- `ova audit`        列出 stale / drift candidate
- **退出条件**：能 round-trip 一个真实模块的 yaml 而不重排

### Phase 2 — 原子 mutate

- `ova set <path> --completion / --summary / --updated`
- `ova todo add / done / move / link-mr`
- `ova roadmap add / complete`
- `ova refactor mv <old> <new>`：移动/重命名 module 文件夹并自动 rewrite 所有指向它的相对路径引用
- **退出条件**：所有 mutate 命令幂等、保留 yaml 注释；`ova refactor mv` 后 `ova check` 通过

### Phase 3 — Skill + CLAUDE.md + MR 模板

- `CLAUDE.md`（5-10 行）：项目用什么管架构、入口在哪、一条铁律（动 code 前必看 module md）
- Skill：边界规则 + 决策树 + 常见错误（不塞命令清单）
- Skill 决策树必须包含：
  - 实现一个 module 前先判断是否要继续拆分（按上面递归拆分规则）
  - 任何代码改动前先核对 `tech_stack.md` / `coding_standards.md`
  - 改完看是否需要回写 module md / 推进 todo / 改 completion
- `.github/pull_request_template.md`：涉及 module、md 是否更新、关联 todo
- `.claude/settings.json` 配置：
  - PostEdit hook：在 `arch/**` 或 module 实际代码路径有改动时自动跑 `ova check`，把校验结果当作 user feedback 喂回 Claude，漂移当场暴露
  - permissions：预授权 `ova *` 所有子命令，避免 agent 调用时反复弹 prompt
- 错误消息自带修复建议
- **退出条件**：在一个干净仓库里用 skill 跑完一次"需求 → 新增模块 → 判断是否拆分 → 落 7 section → 实现 → MR"全链路

### Phase 4 — 用自己重构自己

- 把 open-vibe-architecture 自身的 `arch/` 用新工具填出来
- 顺便发现工具缺什么
- **退出条件**：自身 `ova check` 通过、Phase 0-3 没暴露阻塞性缺陷

### Phase 5 — 旧代码退场 + 开源准备

- `src/fractal/` 标记 legacy（README 顶部加 deprecated banner）
- 旧 `docs/` 默认整体丢弃；只迁移满足"有独立信息价值且新设计无对应物"的少数页面（例：`why-fractal.md` 的概念阐述）
- `pyproject.toml` 锁版本，不再 release 老包
- 新 `ova` 包独立发布到 PyPI
- 决定要不要 archive 老分支还是保留 v0.x 维护分支
- 完善 README、CONTRIBUTING、examples，面向开源用户

### Phase 6 — i18n（重新评估后缩减范围）

milestone 0 收尾时重新评估：完整 arch/ i18n（每个 module md 都有
`*.zh-CN.md` 并由 `ova check` 强制 parity）的成本远高于收益——
pre-1.0 没有翻译团队，agent 读英文无障碍，让源 md 强制双语会让每
个 PR 工作量翻倍且翻译质量难以保障。

实际落地的范围（已完成）：

- 用户文档（`README.md`、`README.zh-CN.md`、`CONTRIBUTING.md`、
  `CHANGELOG.md`）保持中英双语；Phase 5 已完成
- `arch/**.md` 与 skill / ova stderr 一律用英文为主；中文设计
  讨论可以混在 md 散文里，由 [coding_standards § documentation
  language](../arch/coding_standards.md#documentation-language)
  明确放行

明确放弃的：

- 每个 module md 的 `*.zh-CN.md` 语言变体
- `ova check` 校验语言变体之间的 section parity
- skill / ova 错误消息的运行时 locale 切换

完整 i18n 与可能承载它的 view 层一起放进
[deferred-design § D-002](deferred-design.md#d-002-view-layer-full-arch-i18n)，
触发条件具备时再启动；不再绑定到 milestone 0 的 phase 计划里。

### Phase 6 退出 = milestone 0 闭环

milestone 0 至此六个 phase 全部完成（Phase 0-5 实做，Phase 6 范围
收敛）。仓库进入 PyPI 发布前的 release-prep 状态；后续工作进入
roadmap.yaml 的下一个 milestone（待人起草），不再属于 milestone 0。

## 已决（前期讨论收敛）

- `completion`：先用 5 档枚举，后续如有需要再加百分比
- PostEdit hook：加，作为 Phase 3 deliverable
- 旧 `docs/`：默认整体丢弃，例外按"有独立信息价值且新设计无对应物"逐项判断
- 递归拆分阈值：留 skill 启发式，不进 `coding_standards.md`
- i18n：milestone 0 收尾时缩减范围（仅用户文档双语，arch/ 保持英文）；完整版进
  [deferred-design D-002](deferred-design.md#d-002-view-layer-full-arch-i18n)

## 未决问题

- `tech_stack.md` / `coding_standards.md` / 仓库级 `evolution.md` `governance.md` 变更时如何触发下游 module 重新 audit（候选：`ova check` 标 stale、PostEdit hook 直接列出受影响 module）

## 风险

- **七 section 在 sparse 节点上文件爆炸** → 已通过 evolution/governance 仓库级继承 + runtime 局部可选缓解；如果实际仍嫌多，下一步考虑允许 module 用单一 `README.md` 内嵌 section 锚点的扁平形态
- **接受漂移导致 arch 长期失真** → 靠 MR 模板 + `ova audit` 周期清理；如果半年内 audit 暴露的漂移率太高，需要重新评估是否要加 CI gate
- **Claude 不按约定改 yaml 而手编** → 错误消息 + skill 强提示；最坏情况加 PostEdit hook 强制走 CLI
- **开源后社区分歧** → 七 section 模型可能被认为过重；保留 README 的"对比 / 替代方案"章节，让用户自己评估是否适用
