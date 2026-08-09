# ova · architecture-as-md CLI

## 3.0 Module declaration block

```yaml
---
trust_class: internal-trusted
module_layer: tooling
module_type: []
overlays_applied: []
responsibility_delegation:
  threat-model: governance.md
  release-runbook: ../../ova/RELEASING.md
  rubric-grader: ova/rubric
slo_maturity: L0
hardrt_maturity: N/A
audit_posture: none
external_clients: 0
arch_md_last_verified: 2026-07-12
migration_target: N/A
foundation_seen:
  tech_stack: 67f0f6217204f3eb
  coding_standards: 3d0afc6ea82805a9
  evolution: ba168c8a05cbe6ae
  governance: 4e0ab0765ce27777
---
```

> 关联文档：
> - [`arch/overview.md`](../overview.md) —— 整个 architecture-as-md 系统总览（本模块是其中的 CLI 组件）
> - [`arch/coding_standards.md`](../coding_standards.md) —— agent-facing output / state-files 约定（本模块的硬约束源）
> - [`arch/evolution.md`](../evolution.md) —— 版本与 breaking-change 政策
> - [`arch/governance.md`](../governance.md) —— repo 级治理 / 威胁模型委托落点
> - 分离的子模块：[`rubric/README.md`](rubric/README.md) —— question-set-v1.3 §6.2 grader（`ova check --rubric`），单独成模块

## 0 一句话定位

`ova` 是 open-vibe-architecture 的确定性命令行工具。它做四件事——**把磁盘上的模块目录树镜像进 `index.yaml`**、**校验 arch/ 的结构与
交叉引用**、**原子地改写 ova 拥有的 yaml 状态**（`completion` / `todo` / `roadmap` / `features`）、
以及 **跨文件改名 / 移动模块时一把改写所有相对链接**。人和 agent 都可以调用；它不生成架构叙事，
也不自行证明文档与代码一致。

当前 `audit` 只比较四份 foundation 文档的 hash；任意代码变更到模块 README 的 drift 检测尚未实现。
Coding-agent 成功率或 token 效率增益也尚无受控实验结论。这两项是明确边界，不是当前产品承诺。

实现根目录 `ova/src/ova/`，入口二进制 `ova`（`pyproject.toml :: [project.scripts] ova = "ova.cli:app"`）。

---

## 1 设计公理

### 1.1 CLI 进程边界，不是库

唯一受祝福的入口是 `ova` 二进制（Typer app `ova.cli:app`）。一个进程边界给所有消费者（agent / 人 /
hook / 未来 CI）统一的契约：结构化 stdout（数据）、stderr（hint）、稳定 exit code。Python 包按 src
layout 组织得让未来 in-process 库可行，但当前不暴露库 API。

理由：库 API 会迫使每个消费者各自重实现「结构化输出 + 退出码 + next-action hint」这套契约。

### 1.2 ova 只写它拥有的 yaml；从不写叙事 md

`ova` 写 `index.yaml` / `todo.yaml` / `roadmap.yaml` / `features.yaml`（state，机器拥有），
**从不**生成或编辑模块叙事 md（`README.md` / 旧 `intent.md` 等，由人 + agent 拥有）。这条把
「机器记账」与「人类判断」物理分开：`completion` 是一个五态枚举，由人 / agent 显式 set，ova 不读代码、
不打分、不总结（见 [`coding_standards.md`](../coding_standards.md) §State files）。

### 1.3 单向引用，每条引用恰好一个 writer

四种实体——module / feature / todo / milestone——用**单向引用**关联，从不设反向字段：

- **module**：住 `arch/<module>/`，不指向任何其它实体。
- **feature**：`arch/features/<id>.md` frontmatter 的 `modules: [...]` + `tags: [...]`；**无** `milestone:` 字段。
- **todo**：`arch/todos/<id>.md` frontmatter 的 `module:` / `feature:` / `type:`（todo → feature 单向）。
- **milestone**：`arch/roadmap.yaml :: milestones[*].features` 是 milestone↔feature 唯一记录处。

这让每条引用恰好一个 writer：`ova refactor mv` 改 feature md 的 `modules:` 与 todo md 的 `module:`，
绝不反向改；`ova check` 沿声明方向走，断链表现为 `feature_module_missing` / `todo_feature_missing` /
`dangling_feature_ref`。

### 1.4 sync 是结构性的，绝不碰用户字段

`ova sync` 只镜像 fs 拓扑：新模块以 `completion=planned` 入 `index.yaml`、刷新 `foundation_hashes`、
（可选）`--prune` 删孤儿。它**绝不**触碰已存在模块的 user-owned 字段（`completion` / `summary` /
`updated` / `foundation_seen`）——那些只由 `ova set` / `ova ack` 改。这条让 sync 可以无脑随时跑。

### 1.5 幂等 + yaml round-trip 保真

每个 mutate 命令幂等：相同参数跑两次得到字节级相同的最终状态。每次 yaml 写入保留 key 顺序、块/行内注释、
anchor/alias 结构（`ruamel.yaml` typ=`rt`，见 §6）。写盘走 temp-file + `os.replace` 原子替换（`yaml_io.dump_yaml`）。

### 1.6 schema_version 显式，向前不兼容则拒绝

每个 ova 拥有的 yaml 带显式整数 `schema_version`。加载时 `migrations.migrate_doc` 从当前版本逐步前滚到
目标版本（每步一个 migrator，结尾保存一次）。若文件版本**高于**本 ova 支持版本，抛
`IncompatibleSchemaError` 拒绝操作——这是 ova 唯一选择「拒绝而非静默做错事」的场景。

### 1.7 filesystem-only，无网络无守护进程

ova 不联网、不长驻、不读环境变量、不读 `arch/` 之外的配置。所有副作用限定在目标 `arch/` 树内。
`paths.find_arch_root` 从 cwd 向上走找 `arch/`；`--arch-root` 是 per-invocation 覆盖。

---

## 2 决策归属

| 决策 | 归属 | 说明 |
|---|---|---|
| CLI 进程边界 vs 库 API | **owned** | §1.1；当前只暴露 `ova` 二进制 |
| 单向引用模型（4 实体 / 无反向字段） | **owned** | §1.3 |
| `index.yaml` 由 `sync` 结构性管理、user 字段只由 `set`/`ack` 改 | **owned** | §1.4 |
| schema_version 前滚 migration 框架 + forward-compat guard | **owned** | §1.6；`migrations.py` |
| 原子 yaml 写（temp + `os.replace`）+ ruamel round-trip | **owned** | §1.5；`yaml_io.py` |
| markdown 相对链接作为唯一交叉引用语法 | **owned** | §5.1；`topology.py` |
| `refactor mv` 跨文件链接改写 + index/todo/feature 重键 | **owned** | §4.5；`commands/refactor.py` |
| exit code 词表 0 / 1 / 2 | **owned** | §7.1 |
| completion 五态枚举词表 | **owned** | `planned/partial/implemented/diverged/deprecated` |
| §6.2 rubric 题目集判分 | **监管，不拥有** | 委托独立子模块 [`rubric/`](rubric/README.md)；本模块只在 `ova check --rubric` 调它 |
| question-set-v1.3 题目集本身 | delegated → [`arch/question-set-v1.3.md`](../question-set-v1.3.md) | doctrine 文档，非代码 |
| 威胁模型 / repo 治理 | delegated → [`governance.md`](../governance.md) | §10.4 |
| 发布流程 | delegated → [`ova/RELEASING.md`](../../ova/RELEASING.md) | §12.5 |
| Python 运行时 / Typer / ruamel 选型 | delegated → [`tech_stack.md`](../tech_stack.md) | repo 级 |

可逆性：

- **双向门**（试错友好）：加新 subcommand、给 `Finding` 加 `code`、`--by` 加分组维度——都向后兼容。
- **单向门**（慎重）：改 `index.yaml` / `todo.yaml` 的 schema（要写 migrator + 升 `SCHEMA_VERSION`）；
  改交叉引用语法（相对链接是全 arch/ 的契约）；改 completion 枚举词表。

---

## 3 内部结构

### 3.1 文件拓扑

```text
ova/
├── pyproject.toml            hatchling 构建 + 入口 [project.scripts] ova
├── uv.lock
├── examples/
│   └── structural-check-demo/ 可运行的 check 坏态/修复态 fixture；随 sdist 分发
├── src/ova/
│   ├── __init__.py           __version__ = "0.1.0"
│   ├── cli.py                ⭐ Typer app；arch-root 解析 + dispatch（无业务逻辑）
│   ├── paths.py              路径约定（ARCH_DIRNAME / find_arch_root / 文件名常量）
│   ├── fs_scan.py            walk arch/ 发现 module 文件夹（ModuleScan）
│   ├── topology.py           markdown link/anchor 抽取 + GitHub slugify（跳 code fence / inline backtick）
│   ├── frontmatter.py        todo/feature md 的 yaml frontmatter 读写
│   ├── yaml_io.py            单一 ruamel round-trip 实例 + 原子写
│   ├── migrations.py         schema_version 前滚 dispatch 框架
│   ├── rubric.py             §6.2 grader（属【独立子模块】，见 rubric/README.md，不在本模块 scope）
│   └── commands/
│       ├── sync.py           fs → index.yaml
│       ├── check.py          结构 + 交叉引用校验（Finding dataclass 的源）
│       ├── ls.py             列模块
│       ├── set_module.py     `ova set`：completion/summary/updated
│       ├── ack.py            `ova ack`：foundation_seen 追平
│       ├── audit.py          foundation drift 信号
│       ├── todo.py           todo.yaml + todos/<id>.md（schema v2）
│       ├── roadmap.py        roadmap.yaml milestone
│       ├── feature.py        features.yaml + features/<id>.md
│       ├── refactor.py       `ova refactor mv`
│       └── board.py          只读 board 渲染（milestone/feature/tag/...）
└── tests/                    pytest（test_check.py / test_rubric.py / ...）
```

```text
cli ──> commands ──> topology ──> {paths, fs_scan, yaml_io, frontmatter, migrations}
                 \________________________________________________________/
                                  (commands 也直接依赖 substrate)
```

### 3.2 Component → on-disk artifact

| Component | File | 角色 |
|---|---|---|
| Typer `app` + 子 app（todo/roadmap/feature/refactor） | `src/ova/cli.py` | 命令面 + dispatch |
| `find_arch_root` / 文件名常量 / 段名枚举 | `src/ova/paths.py` | 路径约定 |
| `scan_modules` / `ModuleScan` | `src/ova/fs_scan.py` | fs 发现 |
| `extract_links` / `extract_anchors` / `slugify` | `src/ova/topology.py` | 拓扑 |
| `make_yaml` / `dump_yaml`（原子写） / `load_yaml` | `src/ova/yaml_io.py` | yaml IO |
| `parse_text` / `rewrite`（frontmatter） | `src/ova/frontmatter.py` | md frontmatter |
| `migrate_doc` / `load_index` / `load_todo` / ... | `src/ova/migrations.py` | schema 前滚 |
| `Finding` dataclass + `run`/`render` | `src/ova/commands/check.py` | 结构校验 |
| 各 subcommand `run`/`add`/`done`/... | `src/ova/commands/*.py` | 操作 |

### 3.3 子模块边界与 rubric 分离

§6.2 的题目集 grader（`rubric.py` + `grade_tree`/`grade_module`）是一个**独立模块**，文档在
[`rubric/README.md`](rubric/README.md)。它与本模块的接缝很窄：`cli.py` 的 `check --rubric` 分支
`from ova import rubric as rubric_mod; rubric_mod.grade_tree(root)`，并复用本模块 `commands/check.py`
的 `Finding` dataclass 作为统一渲染形状。本 README 不展开 rubric 的 18 条 lint 规则——那是 rubric 模块的事。

### 3.4 平台 select() 矩阵

无平台条件编译。纯 Python，`requires-python = ">=3.12"`。跨平台靠 `pathlib`（`os.sep` 在
`refactor` 改写时显式归一为 `/`）。

---

## 4 运行时拓扑

### 4.1 进程模型

单进程、单线程、短命：每次 `ova <verb>` fork 一个进程，跑完即退。无后台任务、无 async runtime、
无线程池。这是一个 CLI，不是 service。

### 4.2 为什么不拆进程

无可拆——所有工作（fs scan + yaml load/dump + 字符串改写）是同步、IO-bound、毫秒级。拆进程只会徒增
IPC 与运维复杂度，零收益。

### 4.3 线程 / async task

| # | 名 | 来源 | 生命 | 职责 |
|---|---|---|---|---|
| 1 | 主线程 | Python 解释器 | 整个进程 | 解析 argv → dispatch → 单 command → 写盘 → 退出 |

无第二线程，无 async task。

### 4.4 调度模型

- **单轴 categorical**：`polled-only`（同步阻塞执行；无事件循环、无 actor、无 async runtime）。
- 一次调用执行一个 command function 到底，无并发。

### 4.5 启动顺序

```
ova <verb> [args]
  ↓
1. Typer 解析 argv（解析失败 → exit 2）
2. _resolve_arch_root: --arch-root 覆盖 / 否则 find_arch_root(cwd) 向上走找 arch/
3. dispatch 到对应 commands/<verb>.run(...)
4. command 内部:
     - migrations.load_*(arch_root)  ← yaml 加载即前滚 schema（必要时写盘）
     - 跑命令逻辑（scan / 校验 / mutate）
     - mutate 命令: yaml_io.dump_yaml 原子写（temp + os.replace）
5. typer.echo 结构化输出到 stdout；hint 到 stderr
6. raise typer.Exit(code)  ← check/audit 用 exit code 表达 findings
```

进程内无 init 阶段依赖；唯一前置是 `find_arch_root` 必须成功（否则 `BadParameter` → exit 2）。

`refactor mv` 是唯一多步副作用命令，顺序固定：①改写所有 md 链接 → ②`shutil.move` 目录 →
③重键 `index.yaml` → ④改写 todo md `module:` → ⑤改写 feature md `modules:`（见 `commands/refactor.py`）。

### 4.6 关闭路径

进程自然返回 / `typer.Exit(code)` 退出。**无 graceful shutdown 概念**——没有长驻状态、没有 inflight
请求。唯一的「关闭安全」是写盘原子性：`dump_yaml` 先写 `.<name>.tmp` 再 `os.replace`，进程在写中途被
SIGKILL 也不会留半截 yaml（最坏留一个 `.tmp` 残文件，下次写覆盖）。`refactor mv` 的多步副作用**不**在
单事务里——中途崩溃可能留下「目录已移、index 未重键」的中间态；缓解=跑完立刻 `ova check`（见 §9.1）。

---

## 5 通信表面

### 5.1 跨进程 transport

本模块无跨进程 transport。它**拥有**的「线缆」是 **arch/ 里的 markdown 相对链接 + yaml 文件格式**——
进程间不传消息，而是把约定刻在磁盘文件里供下一次调用（或其它工具 / 人）读。

| 「边」 | 生产者 | 消费者 | 编码 | 形状 |
|---|---|---|---|---|
| `arch/index.yaml` | `sync`/`set`/`ack`/`refactor` | `check`/`audit`/`ls`/`board` | yaml(schema_version=1) | 模块注册表 + foundation_hashes |
| `arch/todo.yaml` + `todos/<id>.md` | `todo *` | `board`/`check` | yaml(v2) + md frontmatter | todo 索引 + 内容 |
| `arch/roadmap.yaml` | `roadmap *` | `board`/`check` | yaml | milestone |
| `arch/features.yaml` + `features/<id>.md` | `feature *` | `board`/`check` | yaml + md frontmatter | feature 索引 + 内容 |
| 模块叙事 md 间的相对链接 | 人/agent 手写 | `check`/`audit`/`refactor` | markdown `[t](path#anchor)` | 交叉引用图 |

### 5.2 进程内通信

`categorical: 直接函数调用`。`cli.py` 直接 import 并调 `commands/<verb>.run(...)`；command 直接调
substrate（`fs_scan`/`topology`/`yaml_io`/...）。**无内部队列、无 channel、无锁**——单线程同步。

### 5.3 队列容量 / 满时策略

N/A——无队列。唯一的「缓冲」是把整个 yaml 文件读进内存（ruamel `CommentedMap`），规模见 §8.8。

### 5.4 背压

N/A——无生产/消费速率差。所有操作同步跑到完。

### 5.5 序列化版本兼容（当前状态）

本模块当前 pin 的 wire 版本：`index.yaml` schema_version=1、`todo.yaml`=2、`roadmap.yaml`/`features.yaml`
各自由对应 command 模块的 `SCHEMA_VERSION` 常量声明。加载时 `migrations.migrate_doc` 自动前滚到当前版本；
读到更高版本则 `IncompatibleSchemaError` 拒绝。**演进 / 迁移工具走 §13.6，不在此重复。**

---

## 6 状态 + 持久化

### 6.1 stateful 组件

进程内**无**持久内存状态（每次调用从盘读、写回、退出）。被管理的持久状态全在 `arch/` 树的磁盘文件：

| 状态文件 | 存储 | 拥有者 |
|---|---|---|
| `arch/index.yaml` | 磁盘 | `sync`/`set`/`ack`/`refactor` |
| `arch/todo.yaml` + `arch/todos/*.md` | 磁盘 | `todo *` |
| `arch/roadmap.yaml` | 磁盘 | `roadmap *` |
| `arch/features.yaml` + `arch/features/*.md` | 磁盘 | `feature *` |

### 6.2 持久化策略

`write-through`：每个 mutate 命令同步把变更写盘（`yaml_io.dump_yaml`，temp-file + `os.replace` 原子替换），
命令返回前即落盘。无 write-back 缓存、无 checkpoint。进程内不缓存跨调用状态。

### 6.3 重启恢复

进程是无状态的，「重启」即下一次 `ova` 调用——直接从磁盘 yaml 读当前真相，无 in-flight 状态可丢。
RPO/RTO 对 CLI 无意义（无运行态）。唯一可丢的是 `refactor mv` 中途崩溃的中间态（§4.6 / §9.1）。

### 6.4 多写者一致性

`single-writer`（每次只有一个 ova 进程跑，且单线程）。无并发写保护（无 file lock）：约定是不并行跑两个
mutate 命令——agent 串行调用，hook 也串行。这是接受的简化（见 §15 风险）。

### 6.5 备份 / 恢复

N/A（ova 自身不做备份）。`arch/` 全在 git 版本控制下——恢复 = `git checkout`。这是有意的：让 VCS 当
真相历史，ova 不重造一套。

---

## 7 质量目标 + SLO

### 7.1 Top 3 质量优先级

1. **正确性 / 数据保真**：yaml round-trip 不丢注释/顺序、原子写不留半截文件、refactor 不漏改链接。
2. **agent-ergonomics**：结构化 stdout、稳定 exit code、每个 error 带 `fix` hint（见 [`coding_standards.md`](../coding_standards.md) §Agent-facing output）。
3. **可维护性**：DAG 依赖、每 command 一文件、substrate 薄。

所有设计选择回扣这个排序：例如选 ruamel(`rt`) 而非 PyYAML 是为 #1；`Finding{code,fix}` 是为 #2。

### 7.2 SLO maturity level

`L0`——未定义任何系统化 SLI / SLO。这是一个本地 dev CLI，毫秒级、单机、无外部消费者，
SLO 框架不适用（见 §3.0 `slo_maturity: L0`）。

### 7.3 SLI（L1+）

未定义（slo_maturity=L0）。

### 7.4 SLO target（L2+）

未定义（slo_maturity=L0）。

### 7.5 Error budget（L3）

未定义（slo_maturity=L0）。

### 7.6 端到端延迟

未量化（slo_maturity=L0）。定性观察：`ova sync` 在 ~50 模块仓 < 100ms；`ova check` 是
`O(modules + cross-references)`。当前规模下无优化需求。

### 7.7 吞吐

N/A——交互式单次调用，无吞吐概念。

### 7.8 资源预算

未设硬预算。内存 ≈ 把全部 arch/ yaml + 被扫 md 读进内存（当前仓 ~5 个 yaml + 数十 md，几百 KB 量级）。
进程 RSS 是 Python 解释器基线 + 这些缓冲。CPU 一次性 burst 后退出。

### 7.9 关键路径

最频繁路径是 hook 触发的 `ova check`（每次编辑 arch/ 下文件后由 `.claude/hooks/arch-check.sh` 跑）：
`scan_modules` → `extract_links`/`extract_anchors` 遍历所有 md → 比对 index。次频繁是 `ova sync`。
两者都在 `tests/test_check.py` / `tests/test_sync.py` 覆盖。

---

## 8 失败 + 弹性

### 8.1 失败半径

ova 是 dev-time CLI，单次调用失败半径限于该次调用——不影响任何运行中的服务（ova 不参与运行时）。
最坏情形是 `refactor mv` 中途崩溃留下中间态（目录已移但 index 未重键），影响范围=本仓 arch/ 一致性，
靠 git 回滚 + 重跑 `ova check` 恢复。非 SPOF（无服务依赖它在线）。

### 8.2 restart 策略

N/A——CLI 跑完即退，无「restart」概念。被 hook 调用失败时，hook 自身决定（`arch-check.sh` 在
`index.yaml` 缺失时自禁，见 §11）。

### 8.3 弹性模式覆盖

| pattern | 覆盖 | 实现 |
|---|---|---|
| retry with backoff | ❌ | CLI 无重试；调用方决定重跑 |
| circuit breaker | N/A | 无下游服务 |
| bulkhead | N/A | 单进程 |
| rate limit | N/A | 交互式 |
| timeout | N/A | 同步本地操作，无网络 |
| fallback | 部分 | `find_arch_root` 失败 → `BadParameter` 带 hint；schema 过新 → `IncompatibleSchemaError` 带「升级 ova」hint |
| DLQ | N/A | — |

### 8.4 错误向上 propagate 边界

- usage 错（坏 flag / 缺参）→ Typer 抛 → exit 2。
- 已知操作错（`FileNotFoundError`/`KeyError`/`ValueError`）→ command wrapper（`_wrap_todo`/`_wrap_roadmap`/`_wrap_feature` 及 `set`/`ack`）catch → `error: <msg>` 到 stderr → exit 1。
- `check`/`audit` 的 findings 不抛异常，走 exit code（有 error-severity → 1，否则 0）。
- 编程错（未预期异常）→ 冒泡为 traceback（`pretty_exceptions_enable=False`，给 agent 看原始栈）。

### 8.5 雪崩防护

N/A——无并发、无下游、无负载概念。无压测。

### 8.6 灾难恢复

N/A——dev CLI 无独立部署单元、无跨区。arch/ 数据的 DR 即 git（§6.5）。

---

## 9 安全

### 9.1 Network / RPC auth & encryption posture

`posture: open-trusted-LAN`（实为「无网络」）。ova filesystem-only、不联网、无 RPC 接口、无 authn/authz。
信任边界=开发者本机文件系统。子项免展开。

### 9.2 Code-update integrity posture

N/A——ova 不是 firmware / OTA / plugin-loadable 模块。它作为 pip 包分发，完整性靠 PyPI/pip 的常规
分发链（不在本模块自有 scope；安装侧见 §12）。无动态加载用户代码的路径。

### 9.3 数据分级

处理的数据=架构叙事 md + yaml 状态（公开/内部级；本仓自身是开源候选）。无 PII、无机密、无凭证。
ova 不读环境变量、不读 `arch/` 外文件，攻击面极小。
仓库公开快照另由根目录 `.public-surface-policy.toml` + `tools/check_public_surface.py` 守门；该检查属于
repository governance，不进入 ova wheel，也不改变 CLI 的文件访问边界。

### 9.4 审计 log

`audit_posture: none`——ova 不写审计日志。所有 mutate 的历史由 git 承载（每次 yaml 改动是一个 commit），
git history 即审计源。

### 9.5 威胁模型

委托 [`governance.md`](../governance.md)。本模块特定面：①`refactor mv` 路径遍历（已守卫：`_is_under`
强制 old/new 都在 arch/ 内、拒绝 cyclic move）；②yaml 反序列化（ruamel `rt` 不执行任意构造器，安全）；
③markdown 链接改写只动 arch/ 内文件，`is_external_url` 跳过 http(s)/mailto。

---

## 10 配置 + 可观测

### 10.1 配置来源

`categorical: cmdline-only`。无配置文件、无环境变量。所有行为由 argv 决定：`--arch-root` 覆盖根、
各命令的 flag（`--prune`/`--dry-run`/`--json`/`--completion`/...）。优先级唯一：命令行参数。
缺省 arch-root = `find_arch_root(cwd)` 向上走。

### 10.2 启动时定 vs 运行时可改

全部启动时（argv 解析时）定，进程内不可改——CLI 跑完即退，无运行期热更新概念。

### 10.3 Observability stack

| 项 | present / absent | 说明 |
|---|---|---|
| logging-level | absent (gap accepted) | 无 logging 框架；输出即结果（stdout 数据 / stderr hint），CLI 本就是同步可见 |
| metrics | absent (gap accepted) | dev CLI 无指标需求 |
| traces | absent (gap accepted) | 单同步调用无分布式 trace 必要 |
| health-endpoint | absent | CLI 无 endpoint；`ova check` 退出码即「健康」自检 |
| structured-error-events | present | `Finding{severity,code,location,detail,fix}` 是结构化、机器可解析的错误事件（`--json` 暴露） |

### 10.4 关键可观测面

`ova check` 的渲染输出（`code` + `location` + `detail` + `fix`）是主要诊断面；`ova audit` 输出
drift 信号；`ova board --json` 给下游工具结构化快照。这些就是 ova 的「可观测性」——它本身是观测 arch/
健康的工具。

---

## 11 部署 + 升级

### 11.1 部署单元

`1 pip 包 / 1 console-script`。`hatchling` 构建 wheel；入口 `ova = "ova.cli:app"`（`pyproject.toml`）。
wheel 只装 `src/ova/`；tests/README/LICENSE/RELEASING 仅 sdist。

### 11.2 部署拓扑

开发者本机单装。当前装法（dev）：

```
cd ova && uv venv .venv && uv pip install -e .[dev]   # → ova/.venv/bin/ova
```

消费者装法（planned，首个 PyPI release 后，见 todo `t-002`）：`pipx install ova` 或 `uv tool install ova`。
无副本、无亲和性约束。

### 11.3 发布策略

`categorical: 不适用（dev-tool / pip 包）`。无 blue-green / canary——版本化 pip 发布，回滚 =
`pip install ova==<旧版>`。release 步骤见 [`ova/RELEASING.md`](../../ova/RELEASING.md)。

### 11.4 runbook

无独立 runbook（dev CLI）。常见排查：①`no arch/ directory found` → 从含 arch/ 的仓内跑或传 `--arch-root`；
②exit 2 → 重读 `--help` 修 flag；③`IncompatibleSchemaError` → 升级 ova；④`refactor mv` 后断链 →
跑 `ova check` 看 `broken_link`/`broken_anchor`。`ova --help` 本身写成决策辅助。

### 11.5 升级流程

升级 ova（包）= 装新版即可，无数据迁移强制停机点——yaml schema 前滚是**懒触发**：下次 load 自动前滚
（见 §1.6）。跨版本回滚到旧 ova 时，若新 ova 已把 yaml 前滚到更高 schema，旧 ova 会 `IncompatibleSchemaError`
拒绝（forward-compat guard）——这是有意的「拒绝而非做错」。

---

## 12 构建 / 测试 / 兼容

### 12.1 构建命令

```
cd ova && uv build                 # 或 python -m build；产出 wheel + sdist
cd ova && uv pip install -e .[dev] # 开发安装
```

### 12.2 测试矩阵

```
cd ova && .venv/bin/pytest -q      # 全部单测（tests/test_*.py，含 test_check / test_rubric / test_refactor / ...）
```

单测覆盖每个 command + substrate；fixtures 在 `tests/fixtures/`。`test_check.py` 还把
`examples/structural-check-demo/` 的精确坏态 finding 与修复态零 finding 锁定为回归契约。该 demo 与
tests 一起进入 sdist，因此源码 checkout 和解包后的 sdist 都执行同一契约。无 e2e / smoke 分层（CLI
单进程，单测即端到端）。覆盖率目标未硬设（L0）。GitHub Actions 在 Python 3.12 / 3.13 上运行
public-surface policy、lint、format、pytest、结构检查、rubric 检查、compile 与包构建。

### 12.3 部署 artifact 形态

`pip 包`：wheel（`py3-none-any`，纯 Python）+ sdist。wheel 只含运行时代码；sdist 额外含 tests 与
`examples/structural-check-demo/`，允许下游从源码包复验公开 demo 契约。无二进制、无 firmware。
签名/校验靠 PyPI 分发链（未自签）。

### 12.4 API 版本兼容策略

ova 的「API」是 CLI 命令面 + yaml schema：

- 加 subcommand / 加 flag / 加 `Finding.code`：向后兼容（双向门）。
- 改 yaml schema：必须写 migrator + 升对应 `SCHEMA_VERSION`（见 §1.6 / §13.6b）。
- 包版本走 [`evolution.md`](../evolution.md) 政策；当前源码版本 `0.1.0`，尚未发布到 PyPI。

### 12.5 跨平台 portability

纯 Python ≥3.12，`py3-none-any` wheel。Linux x86_64 / arm64 / Apple silicon / Windows 理论全支持
（`pathlib` + `os.sep`→`/` 归一）。实测主要在 macOS / Linux 开发机；Windows 未系统化验证（接受）。

### 12.6a Schema / wire migration — 下游 pin 半边

ova 不 pin 任何外部 wire / IDL repo——它是叶子工具，唯一外部依赖是 `ruamel.yaml>=0.18` 与
`typer>=0.12`（`pyproject.toml`），靠版本下限 + lockfile（`uv.lock`）管理。无跨仓 schema 迁移依赖。

### 12.6b Schema / wire migration — 自己拥有半边

ova 拥有 4 个 yaml schema（index/todo/roadmap/features）。演进策略：每个 schema 带整数
`schema_version`；改 shape 时在对应 command 模块写 `from-version → migrator` 并升 `SCHEMA_VERSION`；
`migrations.migrate_doc` 懒触发前滚（逐步、结尾保存一次）。当前已用过一次：todo schema 1→2
（yaml 内联 → md+yaml 拆分，`_migrate_v1_to_v2`）。下游消费者=人/agent，迁移对他们透明（load 即前滚）。
forward-compat：读到更高版本拒绝。无单独 migration guide（迁移全自动）。

---

## 13 演进 + roadmap

### 13.1 MVP 阶段

当前 milestone0 收尾 + milestone1：

- ✅ 11 个 subcommand 全实现（sync/check/ls/set/ack/audit/todo/roadmap/feature/refactor/board）
- ✅ schema migration 框架 + todo 1→2 实战迁移
- ✅ 原子 yaml 写 + round-trip
- ✅ `refactor mv` 跨文件链接改写
- ✅ `ova check --rubric` 接 question-set-v1.3 §6.2 grader（rubric 子模块）
- ⏳ 首个 PyPI release（`0.1.0`，todo `t-002`）
- ✅ legacy `src/fractal/` 退役（milestone0 Phase 5）

### 13.2 短期 / 中期 / 远期

- 短期：首发 PyPI；保持 `ova check --rubric` 全仓无 error；完成公开 alpha 的可运行示例与边界说明。
- 中期：基于代码映射实现 code-to-doc drift 信号；完成有/无 OVA 文档的受控 Agent 实验；可能拆分 `commands/read` vs `commands/mutate`。
- 远期：in-process 库 API（若有非-CLI 消费者出现）；跨仓 question-set v2（端到端跨模块题）。

### 13.3 已知 tech debt

- `refactor mv` 非单事务（§4.6）——中途崩溃留中间态。
- 无并发写保护（§6.4）——靠「不并行跑 mutate」约定。
- `audit` 只覆盖 foundation hash，不覆盖任意代码到模块 README 的 drift。
- Agent 效果增益尚未通过受控 A/B 实验验证。

### 13.4a Doc-vs-code drift

| Doc | 段落 | drift 描述 | proposed_action | owner | ETA |
|---|---|---|---|---|---|
| `audit` 名称与用户预期 | 容易被理解为任意 code↔doc drift 检测 | 实现仅比较 `foundation_seen` 与四份 foundation hash | README / CLI 文档明确限定范围；后续以 code mapping 扩展 | ova maintainer | 中期 |
| Agent productivity 命题 | 尚无任务成功率 / token 效率对照结果 | 当前只有确定性校验能力与 dogfood 经验 | 对外不宣称 uplift；完成可复现实验后再更新 | ova maintainers | 实验完成后 |

### 13.4b Intentional deferral list

- in-process 库 API：推迟到出现非-CLI 消费者（§1.1）。
- `commands/` 拆 read/mutate：推迟到 subcommand 超 12 个或出现独立 lifecycle（旧 structure.md §When to split）。

---

## 14 风险 + 开放问题

### 14.1 已知风险

| risk | 影响 | 缓解 | owner | due |
|---|---|---|---|---|
| `refactor mv` 非原子（5 步副作用） | 中途崩溃留「目录已移、index 未重键」中间态 | 跑完立即 `ova check`；git 可回滚；未来包成单事务 | ova maintainer | 中期 |
| 无并发写保护 | 两个 mutate 进程并行可互相覆盖 yaml | 约定串行调用（agent/hook 都串行）；可加 file lock | ova maintainer | 低优先 |
| code-only 变更不会触发 drift 检测 | 模块 README 可静默过期 | 对外明确边界；skill 要求代码修改时读取/回写 README；中期增加 code mapping | ova maintainer | 中期 |
| Agent 增益未量化 | 用户可能把方法论价值误解为已证实的生产率提升 | alpha 文档不宣称 uplift；以真实任务做有/无文档 A/B | ova maintainers | 实验完成后 |
| rubric grader 与本模块耦合点（`Finding` 复用 + `grade_tree` 调用） | rubric schema 改动可能波及 check 渲染 | 接缝窄且单测覆盖；rubric 独立成模块降耦合 | ova maintainer | 持续 |

### 14.2 开放问题

| open | 等什么决 | 阻塞谁 |
|---|---|---|
| 首发 PyPI 发布时点 | trusted publisher 配置与公开发布确认 | 消费者 `pipx install` |
| 是否引入 file lock 做并发写保护 | 是否出现真实并行调用场景 | 无（当前约定够用） |
| `commands/` 何时拆 read/mutate | subcommand 是否超 12 / 是否出现独立 lifecycle | 无 |

---

## 15 术语

| term | definition |
|---|---|
| **arch/** | 架构事实的 system of record；`arch/**.md` 叙事 + `arch/*.yaml` 状态 |
| **module** | `arch/<id>/` 下一个模块文档单元；v1.3 形态=单 `README.md`，legacy=4-tile 段文件 |
| **foundation file** | 四个 repo 级文件 `tech_stack/coding_standards/evolution/governance`，其 hash 入 `foundation_hashes` |
| **foundation_seen** | 某模块上次确认追平的 foundation hash 快照；`ova ack` 追平、`ova audit` 比对 |
| **completion** | 模块五态枚举：`planned/partial/implemented/diverged/deprecated`；人/agent 显式 set |
| **Finding** | `check`/`rubric` 的结构化诊断：`severity/code/location/detail/fix` |
| **schema_version** | ova 拥有的 yaml 文件头的整数版本；驱动 `migrations` 前滚与 forward-compat guard |
| **4-tile** | 旧文档形态：`intent/structure/semantics/physical` 四个 md；被 v1.3 单 README 取代 |
| **rubric** | question-set-v1.3 §6.2 grader（独立子模块 [`rubric/`](rubric/README.md)），`ova check --rubric` 调用 |

---

## Answer matrix

> Schema: question-set-v1.3
> Module type: (none)
> Overlays applied: (none — module_layer=tooling 不触发层 overlay)
> SLO maturity: L0
> trust_class: internal-trusted
> external_clients: 0
> audit_posture: none

### Baseline G1-G8

| Q | answer | anchor | rationale |
|---|---|---|---|
| Q1.1 | ✅ | §0 一句话定位 | — |
| Q1.2 | ✅ | §1.2 ova 只写它拥有的 yaml；从不写叙事 md | — |
| Q1.3 | ✅ (folded) | — | repo 内部工具；唯一利益相关方=agent + ova maintainer，见 governance.md |
| Q1.4 | ✅ | §5.1 跨进程 transport（own yaml schema + 相对链接约定） | — |
| Q1.5 | ✅ | §12.6a 下游 pin 半边（仅 ruamel.yaml / typer 库依赖） | — |
| Q1.6 | ✅ (folded) | — | repo 级 owner，ova maintainer；见 governance.md |
| Q2.1 | ✅ | §3.4 平台 select 矩阵（Python ≥3.12，纯 Python） | — |
| Q2.2 | ✅ (folded) | — | 约束委托 repo 级 coding_standards.md / ruff 配置 |
| Q2.3 | N/A | — | 无合规/数据本地化约束（dev 工具，无 PII） |
| Q2.4 | N/A | — | 内部 tooling，资源约束属 repo 级决策 |
| Q3.1 | ✅ | §1 设计公理 + §2 决策归属 | — |
| Q3.2 | ✅ | §2 决策归属（可逆性段） | — |
| Q3.3 | ✅ | §2 决策归属表 + §13.1 MVP（todo t-002 / milestone0 Phase 5） | — |
| Q3.4 | ✅ | §2 决策归属 | — |
| Q4.1 | ✅ | §3.1 文件拓扑 | — |
| Q4.2 | ✅ | §3.3 子模块边界与 rubric 分离 | — |
| Q4.3 | ✅ | §3.2 Component → on-disk artifact | — |
| Q4.4 | ✅ | §3.4 平台 select 矩阵 | — |
| Q5.1 | ✅ | §4.1 进程模型（单进程单线程短命） | — |
| Q5.2 | ✅ | §4.2 为什么不拆进程 | — |
| Q5.3 | ✅ | §4.3 线程 / async task 表 | — |
| Q5.4 | ✅ | §4.4 调度模型（polled-only） | — |
| Q5.5 | ✅ | §4.5 启动顺序 | — |
| Q5.6 | ✅ | §4.6 关闭路径 | — |
| Q6.1 | ✅ | §5.1 跨进程 transport | — |
| Q6.2 | ✅ | §5.2 进程内通信（直接函数调用） | — |
| Q6.3 | N/A | — | 无队列（单线程同步），见 §5.3 |
| Q6.4 | N/A | — | 无生产/消费速率差，见 §5.4 |
| Q6.5 | ✅ | §5.5 序列化版本兼容（当前状态） | — |
| Q7.1 | ✅ | §6.1 stateful 组件 | — |
| Q7.2 | ✅ | §6.2 持久化策略（write-through 原子写） | — |
| Q7.3 | ✅ | §6.3 重启恢复 | — |
| Q7.4 | ✅ | §6.4 多写者一致性（single-writer） | — |
| Q7.5 | ✅ | §6.5 备份 / 恢复（git 即历史） | — |
| Q8.1 | ✅ | §7.1 Top 3 质量优先级 | — |
| Q8.2 | ✅ | §7.2 SLO maturity level | — |
| Q8.3 | N/A | — | slo_maturity=L0；SLI 未定义 |
| Q8.4 | N/A | — | slo_maturity=L0；SLO target 未定义 |
| Q8.5 | N/A | — | slo_maturity=L0；error budget 未定义 |
| Q8.6 | ✅ | §7.6 端到端延迟（定性观察，未量化） | — |
| Q8.7 | N/A | — | 交互式单次调用，无吞吐概念，见 §7.7 |
| Q8.8 | ✅ | §7.8 资源预算 | — |
| Q8.9 | ✅ | §7.9 关键路径 | — |

### Baseline G9-G16

| Q | answer | anchor | rationale |
|---|---|---|---|
| Q9.1 | ✅ | §8.1 失败半径 | — |
| Q9.2 | N/A | — | CLI 跑完即退，无 restart 概念，见 §8.2 |
| Q9.3 | ✅ | §8.3 弹性模式覆盖 | — |
| Q9.4 | ✅ | §8.4 错误向上 propagate 边界 | — |
| Q9.5 | N/A | — | 无并发/下游/负载概念，无雪崩面，见 §8.5 |
| Q9.6 | N/A | — | dev CLI 无独立部署单元；arch/ 数据 DR=git，见 §8.6 |
| Q10.1 | ✅ | §9.1 Network / RPC posture（open-trusted-LAN，实为无网络） | — |
| Q10.2 | ✅ | §9.3 数据分级 | — |
| Q10.3 | ✅ (folded) | — | audit_posture=none |
| Q10.4 | ✅ (folded) | — | threat-model 委托 governance.md |
| Q11.1 | ✅ | §10.1 配置来源（cmdline-only） | — |
| Q11.2 | ✅ | §10.2 启动时定 vs 运行时可改 | — |
| Q11.3 | ✅ | §10.3 Observability stack | — |
| Q12.1 | ✅ | §11.1 部署单元（pip 包 / console-script） | — |
| Q12.2 | ✅ | §11.2 部署拓扑 | — |
| Q12.3 | ✅ | §11.3 发布策略 | — |
| Q12.4 | ✅ | §11.4 runbook | — |
| Q12.5 | ✅ | §11.5 升级流程 | — |
| Q13.1 | ✅ | §12.1 构建命令 | — |
| Q13.2 | ✅ | §12.2 测试矩阵 | — |
| Q13.3 | ✅ | §12.3 部署 artifact 形态 | — |
| Q13.4 | ✅ | §12.4 API 版本兼容策略 | — |
| Q13.5 | ✅ | §12.5 跨平台 portability | — |
| Q13.6 | ✅ | §12.6a 下游 pin 半边 + §12.6b 自己拥有半边 | — |
| Q14.1 | ✅ | §13.1 MVP 阶段 | — |
| Q14.2 | ✅ | §13.2 短期 / 中期 / 远期 | — |
| Q14.3 | ✅ | §13.3 已知 tech debt | — |
| Q14.4 | ✅ | §13.4a Doc-vs-code drift 表 + §13.4b Intentional deferral list | — |
| Q15.1 | ✅ | §14.1 已知风险 | — |
| Q15.2 | ✅ | §14.2 开放问题 | — |
| Q16.1 | ✅ | §15 术语 | — |
