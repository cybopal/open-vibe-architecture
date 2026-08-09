# Question Set v1.3 · 架构文档验收题目集

> Status: Draft 5 — **convergence candidate**. 经 R1（小型 service）+ R2（stateful control service）+ R3（embedded control）匿名 pilot dogfood 迭代后版本。
> Purpose: 把 ova 产出标准从 "seven sections per module" template 改成 "题目集 acceptance test"
> Scope: 单仓单模块层面；跨仓 / 跨域协调题在 v2 扩展
> Diff from v1.2: 见 §13 changelog（R3 embedded-control pilot 发现的 hard-RT / code-update integrity / LE 扩展 / write-rare-flash / Q5.4 服务条件化）

---

## 1. 设计原则

1. **题目是 acceptance test，不是 template field**——doc 形式自由，但每题必须有落点。
2. **"不适用 / 暂未定 / 等 MVP-N"也是答**——必须显式 N/A 或 TODO + 理由，空白 = fail。
3. **题目分层**：通用基线（每模块必答） + 层级 overlay（core / domains / services 各加几题） + 模块类型 overlay（公共 API / 数据存储 / UI / 边缘 / 成本承担 等可选叠加）。
4. **答案类型**：定性（categorical）/ 定量（quantitative）/ 叙事（narrative）/ 清单（list）/ 决策（decision-with-rationale）/ 关系图（diagram）。skill lint 按类型校验。
5. **题目稳定 > 题目全**：v1.1 控制在 ~60 题以内；只追加不重排，废弃用 deprecated 标记。
6. **委托声明优先**：对于"thin shell"模块（自身只是宿主，把 wire / restart / observability 委托给上游），允许在 doc 头部声明 *responsibility delegation*，把对应题目集体折叠成"see <pointer>"。避免 30 行重复的"内部 / 委托 / 无"。

---

## 2. 与主流框架的对应关系

题目集不是从零发明，而是从工业实践萃取的最小公倍集。每类题目会标注它来自哪些框架，方便交叉验证完整性。

| 框架 | 重点 | 影响题目分类 |
|---|---|---|
| **arc42** (12 sections) | 通用模板 | G1 Identity / G2 Constraints / G3 Decisions / G6 Quality / G11 Risks / G12 Glossary |
| **AWS Well-Architected** (6 pillars) | 云架构评审 | G7 Reliability / G8 Performance / G9 Security / G10 Operability / O-cost-bearing overlay |
| **ISO/IEC 25010** (8 quality chars) | 质量模型 | G6 Quality goals / G8 Performance / G9 Security / G14 Compatibility |
| **Kruchten 4+1** (5 views) | 多视角 | G4 Structure / G5 Runtime / G10 Deployment |
| **Mark Richards** (3 char categories) | 操作 / 结构 / 横切 | G6 Quality goals 拆分维度 |
| **SRE** (SLI / SLO / error budget) | 可靠性度量 | G6 Quality goals 量化 + SLO maturity tier |
| **Microservices resilience patterns** | 失败模式 | G7 Failure & Resilience |

---

## 3. 通用基线题（universal baseline · 每模块必答）

### 3.0 · Module declaration block（必答 · 文档头部）

每个模块 README 顶部必须有一个**声明块**，让 `ova check` 能在 lint 阶段做委托折叠。这一块不是题目，而是元数据：

```yaml
---
trust_class: internal-trusted   # public-facing | internal-trusted | internal-restricted
module_layer: services          # core | domains | services | firmware | infra | tooling | legacy
module_type:                    # 用于决定要叠加哪些 type overlay；可多选
  - data-store                  # → 叠加 L-data-store
  # 其它合法值：public-api | ui-surface | edge-firmware | volatile-state | cost-bearing
overlays_applied:               # 显式列出本模块叠加了哪些 overlay
  - O-service                   # 由 module_layer 自动推导
  - L-data-store
responsibility_delegation:      # 把"我不拥有"的关注点指出去，避免重复 N/A
  # 允许 fan-out：相同主类用 <主类>-<id> 后缀，e.g. wire-schema-parameter
  wire-schema-parameter: example-platform/runtime/parameter      # G6 / G13 部分题委托
  wire-schema-power: example-platform/runtime/power              # 多 wire 拥有不同上游
  restart-policy: ops/oci-runtime-image                          # G9 Q9.2 委托
  threat-model: <repo>/governance.md                             # G10 Q10.4 委托
slo_maturity: L0                # L0 / L0-with-soft-notes / L1 / L2 / L3
hardrt_maturity: N/A            # N/A | HardRT-N0 | HardRT-N1 | HardRT-N2 | HardRT-N3（v1.3 NEW; FW / 实时模块用）
audit_posture: none             # none | event-log | structured-audit | external-siem
external_clients: 0             # 整数；0 = monorepo-internal-only；用于 LA.* 折叠
arch_md_last_verified: 2026-05-08   # YYYY-MM-DD；驱动 Q14.4 freshness 校验
---
```

**Lint 行为：**
- `trust_class: internal-trusted` ⇒ Q10.1 默认折叠为 "posture = open-trusted-LAN, see trust_class"
- `audit_posture: none` ⇒ Q10.3 默认折叠为 "no audit, see audit_posture"（v1.2 新增）
- `responsibility_delegation` 中某 key ⇒ 对应题允许只给指针；**Q3.4 委托行 lint 自动从声明块生成**（v1.2 新增），doc 不必再重复表
- `responsibility_delegation` 路径必须真实存在（lint 校验 path）（v1.2 新增）
- `slo_maturity: L0` ⇒ Q8.3 / Q8.4 / Q8.5 / Q8.7 集体标 "L0 — SLI / SLO 未定义"；Q8.6 / Q8.9 仍需独立答（v1.2 新增明确说明）
- `slo_maturity: L0-with-soft-notes` ⇒ 允许 Q8.6 (latency) 给定性观察（如"sub-ms on target device"）（v1.2 新增）
- `external_clients: 0` 且 `module_type: public-api` 已声明 ⇒ LA.1-LA.4 集体折叠为 "lockstep-internal: 0 external clients"（v1.2 新增）
- `arch_md_last_verified` 距今 > 90 天 ⇒ Q14.4 lint warn（v1.2 新增）
- `module_type: data-store` ⇒ L-data-store overlay 自动启用
- `module_type: volatile-state` ⇒ G7 Q7.2 允许 `volatile-only` 答案，免 persist 子题（v1.2 新增）
- `module_type: edge-firmware` 或 声明 `hardrt_maturity: HardRT-N*` ⇒ G8 Q8.2 折叠为"see hardrt_maturity"，改用 HardRT 平行 ladder（v1.3 新增）
- `module_layer: services` 或 `domains` ⇒ Q5.4 走 a/b 双轴；`module_layer: firmware` 或 `core` ⇒ Q5.4 走单轴 categorical（v1.3 新增）
- `module_layer: legacy` ⇒ G8.* (performance/SLO) 折叠为 "legacy maintenance only — no SLO commitments"；G14.1-G14.3 (evolution/roadmap) 折叠为指向 sunset/migration target；G9.* (resilience) 仍展开 —— legacy 路径仍要保稳；额外要求 §3.0 写 `migration_target:` 指向接替模块或 sunset rationale（v1.3 addendum 2026-05-11，来自匿名 second pilot）
- 缺声明块 = lint failure

### G1 · Identity, Scope & Stakeholders（身份、边界、利益相关方）

> 来源：arc42 §1 + §3，4+1 logical view

| ID | 问题 | 类型 |
|---|---|---|
| Q1.1 | 这个模块解决什么问题？一句话定位是什么？ | narrative |
| Q1.2 | **不做**什么？哪些相邻能力被显式排除在外？非目标指向哪里？ | list |
| Q1.3 | 主要利益相关方有谁（用户 / 调用方 / 运维 / 合规 / 计费）？他们各自最在乎什么？**对内部 infra 模块允许 1-2 个内部 team 一句话答完**。 | list |
| Q1.4 | 它 own 哪些 IDL / proto / 公共类型？**或：明确"不 own 任何 wire，只 own 配置 schema / key 命名空间"也是合法答案。** | list |
| Q1.5 | 它 consume 哪些外部 IDL / proto？依赖哪些上游模块？ | list |
| Q1.6 | 谁是 owner team / on-call？升级路径？**模块级 OWNERS 缺失时允许指向 repo 级 OWNERS / CODEOWNERS / 治理文档。** | categorical |

### G2 · Constraints（硬约束）

> 来源：arc42 §2

| ID | 问题 | 类型 |
|---|---|---|
| Q2.1 | 技术约束：必须用 / 不能用的语言、运行时、框架（如 C++20、Bazel、no STL exceptions）？ | list |
| Q2.2 | 组织约束：必须遵守的代码规范、CR 流程、CI gate？**模块自身无特殊约束 ⇒ 指向 repo 级 governance 即可。** | list |
| Q2.3 | 法规 / 合规约束（GDPR / 等保 / 出口管制 / 数据本地化）？ | list |
| Q2.4 | 时间 / 预算 / 人力约束（影响架构选择的资源约束）。**通常仅 product-tier 模块需要答；内部 infrastructure / 工具类模块允许 N/A "属 repo 级决策"**。 | narrative |

### G3 · Decisions / ADRs（架构决策）

> 来源：arc42 §4 + §9，ADR 文化

| ID | 问题 | 类型 |
|---|---|---|
| Q3.1 | 关键决策：每个有影响力的设计选择是什么？为什么这样选？被淘汰的备选项是什么？ | decision-with-rationale |
| Q3.2 | 决策的可逆性：哪些是**单向门**（不可逆，要慎重）？哪些是**双向门**（试错友好）？**仅对模块自己拥有的决策回答；委托给上游的决策走 Q3.4**。 | categorical |
| Q3.3 | 这些决策对应的 ADR / 设计文档 / MR / Linear ticket 链接？ | list |
| Q3.4 | **决策归属层**（v1.2 重定义）：仅回答"本模块**拥有**或**监管**的决策"；委托给上游的决策由 §3.0 `responsibility_delegation` 自动 lint 生成，不必在 Q3.4 重复。监管 = 模块对上游决策有 veto / 影响力但不拥有。 | list (table) |

### G4 · Structure（静态分解）

> 来源：4+1 development view，arc42 §5（Building Block View）

| ID | 问题 | 类型 |
|---|---|---|
| Q4.1 | 由哪些子模块 / 文件 / 包组成？拓扑图（mermaid / ascii，层级 ≤ 3）。 | narrative + diagram |
| Q4.2 | 在 `core/` `domains/` `services/` 哪一层？为什么是这一层？层级纪律（依赖方向、禁止 import）。 | categorical + narrative |
| Q4.3 | Bazel / Cargo / Python target 名 + 落盘路径表。 | list (table) |
| Q4.4 | 平台 select() 矩阵（如有）：哪些代码只在某平台启用？ | list |

### G5 · Runtime Topology（运行时拓扑）

> 来源：4+1 process view，arc42 §6

| ID | 问题 | 类型 |
|---|---|---|
| Q5.1 | **几个进程**？每个进程的角色名 + 是否独立 binary？ | quantitative + list |
| Q5.2 | 为什么这样拆 / 不拆进程？拆的成本（IPC 开销、运维复杂度）与收益（隔离、独立扩缩）是什么？ | narrative |
| Q5.3 | 每个进程**几个线程 / async task**？分别管什么？**> 3 线程时使用 5 列表格 `# / 名 / 来源（lib/手起） / 生命（永生 / per-RPC / 短任务）/ 职责`**。**bare-metal MCU 列 main loop + 各 ISR (向量号 / 优先级 / 触发源 / 职责)**（v1.3 加 FW 适配）。 | quantitative + table |
| Q5.4 | **调度模型**（v1.3 重新合并）：单轴 categorical：`OS-thread` / `async-runtime: tokio/smol/自研` / `actor` / `event-loop` / `bare-metal: main loop + interrupt controller` / `cooperative` / `polled-only` / `RTOS: <name>`。**`module_layer: services` 或 `domains` 时必须额外答 Q5.4b 传输层调度**；其他层默认单轴。 | categorical |
| Q5.4b | **传输层调度**（仅 `module_layer: services` / `domains` 必答）：transport 自带的 callback pool / executor 是什么模型？与服务宿主调度是否混用？（v1.3 收窄触发条件） | categorical |
| Q5.5 | 启动顺序：进程间依赖 + 进程内 init 阶段。 | narrative |
| Q5.6 | **关闭路径**：graceful shutdown 是否实现？若否，跌倒方式（SIGKILL / panic / 异常）+ 影响范围（数据丢失？inflight RPC？）+ 是否计划补全。 | narrative |

### G6 · Communication（跨进程 + 进程内通信）

> 来源：arc42 §6，microservices service mesh

| ID | 问题 | 类型 |
|---|---|---|
| Q6.1 | 跨进程 transport：zenoh / gRPC / shm / unix socket / pipe？每条边一行（caller, callee, transport, encoding, RPC pattern, 主题/服务名）。 | list (table) |
| Q6.2 | 进程内通信：channel（mpsc / spmc / broadcast）/ lock + shared mem / actor mailbox / 直接调用？**模块自身不运行队列 ⇒ 答"无内部队列，依赖 transport 层（如 zenoh）"也合法**。 | categorical |
| Q6.3 | 队列容量 + 满时策略（block / drop-oldest / drop-newest / panic）？ | quantitative + categorical |
| Q6.4 | 背压机制：上游怎么感知下游慢了？ | narrative |
| Q6.5 | 序列化版本兼容**当前状态**（v1.2 收窄）：proto / flatbuffers 字段加减约定，本模块当前 pin 的 wire 版本与下游消费者的兼容窗口。**wire 演进 / 迁移路径走 Q13.6，不在 Q6.5 重复。** | narrative |

### G7 · State & Persistence（状态与持久化）

| ID | 问题 | 类型 |
|---|---|---|
| Q7.1 | 哪些组件是 stateful 的？状态在内存 / 磁盘 / 远端哪一处？ | list |
| Q7.2 | 持久化策略（v1.3 加 `write-rare-flash` 一档）：`volatile-only`（无任何持久化，重启即丢，e.g. 编排状态机）/ `write-through` / `write-back` / `checkpoint` / `不持久但有副本` / `write-rare-flash`（仅在用户显式保存 / 配置变更时写一次到 flash / EEPROM；不是每次 mutation；e.g. FW 校准参数）。**`module_type: volatile-state` 自动选 volatile-only**。 | categorical |
| Q7.3 | 重启后状态如何恢复？是否会丢数据？丢什么不丢什么（RPO / RTO）？ | narrative + quantitative |
| Q7.4 | 多写者一致性：OCC / 锁 / 主从 / 单写者？ | categorical |
| Q7.5 | 备份 / 恢复：是否有？周期？演练频率？ | categorical |

### G8 · Quality Goals & SLOs（质量目标 + 服务等级）

> 来源：arc42 §1 quality goals + §10，ISO 25010，SRE
>
> **v1.1 重构**：原 Q8.2-Q8.7 共 6 题在低成熟度模块全部 ⚠️ TODO 造成噪音。改为 **SLO 成熟度分级 (L0 / L1 / L2 / L3)**，level 决定哪些子题必答。

| ID | 问题 | 类型 |
|---|---|---|
| Q8.1 | **Top 3 质量优先级排序**（如 latency > correctness > maintainability）。一致性约束：模块的所有设计选择要回扣到这个排序。 | list (ranked) |
| Q8.2 | **SLO maturity level**（SRE-style 适用 best-effort 模块）：L0 = 未定义任何 SLI；**L0-with-soft-notes** = 有非系统化的 hot-path 观察；L1 = 有系统化 SLI，无 target；L2 = 有 SLO target，无 error budget policy；L3 = 完整 SRE。声明在 §3.0 头部。**hard-RT 模块（FW / 实时控制）改用 Q8.2-RT**。 | categorical |
| Q8.2-RT | **HardRT maturity level**（v1.3 NEW，hard-RT 模块平行替代 Q8.2）：HardRT-N0 = 无 timing 文档；HardRT-N1 = 有周期约束和显式 ISR budget 声明但未测；HardRT-N2 = 有 WCET / 中断延迟测量数据；HardRT-N3 = 完整 schedulability proof / WCET tooling。`hardrt_maturity:` 在 §3.0 声明。 | categorical |
| Q8.3 | **L1+ 必答**：SLI（measurable indicators）：延迟 / 错误率 / 吞吐 / 饱和度 / 可用性，分别怎么测？ | list |
| Q8.4 | **L2+ 必答**：SLO（reliability targets）：例 "p99 延迟 < 50ms over 7d 滚动窗口"。 | quantitative |
| Q8.5 | **L3 必答**：Error budget 策略：消耗 50% / 75% / 100% 时各做什么？ | narrative |
| Q8.6 | 端到端**延迟**目标：p50 / p99 / max。在哪条路径上量？**L0 模块允许定性观察（如 "sub-ms on target device"），但需标注未量化**。 | quantitative |
| Q8.7 | 吞吐目标：消息/秒、帧/秒、QPS。 | quantitative |
| Q8.8 | **资源预算**：进程 RSS / 关键缓冲区上限 / CPU 稳态 % / 峰值 %。 | quantitative |
| Q8.9 | 关键路径（hot path）是哪条？测量在哪个测试 / 监控里？ | narrative |

### G9 · Failure & Resilience（失败模型 + 弹性）

> 来源：AWS Reliability pillar，microservices resilience patterns，SRE

| ID | 问题 | 类型 |
|---|---|---|
| Q9.1 | 失败半径：本模块某进程 crash 影响哪些上下游？是否构成 SPOF？ | narrative |
| Q9.2 | restart 策略：自动 / 看门狗 / supervisord / 手动？指数退避？最大重试？**若委托给 OCI runtime / systemd / k8s ⇒ 给指针**。 | categorical + quantitative |
| Q9.3 | 弹性模式覆盖：retry（with backoff）/ circuit breaker / bulkhead / rate limit / timeout / fallback / DLQ。每条勾选用了哪些。 | list (checklist) |
| Q9.4 | 异常向上 propagate 的边界：哪些错误就地处理，哪些向调用方汇报，哪些向运维汇报（alert）？ | narrative |
| Q9.5 | 雪崩防护：是否有压测验证临界点？跌倒后能否自我恢复？ | narrative |
| Q9.6 | 灾难恢复：跨可用区 / 跨机房 / 跨区域是否需要？RPO / RTO 目标？ | quantitative |

### G10 · Security & Privacy（安全 + 隐私）

> 来源：AWS Security pillar，arc42 §8 crosscutting，Mark Richards cross-cutting
>
> **v1.1 重构**：原 Q10.1-Q10.4 在内部模块大量退化为单行"trusted boundary, none"。合并为 **Auth/Encryption Posture** 单题。

| ID | 问题 | 类型 |
|---|---|---|
| Q10.1a | **Network / RPC auth & encryption posture**（v1.3 重命名，原 Q10.1）：one of {`open-trusted-LAN`, `mTLS-internal`, `token-AuthN`, `oauth-AuthN-AuthZ`, `zero-trust`}。posture 非 open-trusted-LAN ⇒ 子项展开（authn 机制 / authz 策略 / at-rest 加密 / in-transit 加密 / 密钥管理）。 | categorical + (conditional narrative) |
| Q10.1b | **Code-update integrity posture**（v1.3 NEW，FW / OTA / plugin-loadable 模块必答；其他模块允许 N/A 但需指出原因）：one of {`unsigned`, `crc-only`, `signature-required`, `secure-boot-chained`, `tee-enclave`}。`unsigned` / `crc-only` 的模块**必须**列出威胁面（bus-resident attacker / supply-chain compromise）。 | categorical + (conditional list) |
| Q10.2 | 数据分级：处理的数据敏感级别（公开 / 内部 / 机密 / PII）？ | categorical |
| Q10.3 | 审计 log：哪些事件必留审计（mutate operations / auth events）？保留期？ | list |
| Q10.4 | 已识别威胁 + 缓解策略（STRIDE / 攻击面分析）。**委托给 repo 级 governance ⇒ 给指针**。 | narrative |

### G11 · Configuration & Observability（配置面 + 可观测）

> 来源：arc42 §8，AWS Operational Excellence，microservices observability
>
> **v1.1 重构**：原 Q11.3-Q11.6 在无 metric / trace / health 的薄壳模块退化为 4 行 "无"。合并为 **Observability Stack** checklist。

| ID | 问题 | 类型 |
|---|---|---|
| Q11.1 | 配置来源：YAML / parameter_runtime / env / cmdline。优先级。 | categorical + narrative |
| Q11.2 | 启动时定 vs 运行时可改：哪些字段可热更新？通知机制？ | list |
| Q11.3 | **Observability stack**（v1.2 加 5th 列）：checklist `[logging-level, metrics, traces, health-endpoint, structured-error-events]`。每项展开：present / absent / replaced-by-X（替代品如"state topic + heartbeat 当 health"），若 present 给关键字段 / 命名规范 / endpoint 路径；若 absent 标为已识别 gap（接受 / 已分配补全 / 待评估）。 | checklist + (conditional list) |

### G12 · Operability（可运维性）

> 来源：AWS Operational Excellence，SRE，arc42 §7 Deployment View

| ID | 问题 | 类型 |
|---|---|---|
| Q12.1 | 部署单元：1 binary 1 process？容器？多进程协同？ | categorical |
| Q12.2 | 部署拓扑：单机 / 多机 / 跨机房？副本数？亲和性约束？ | narrative + diagram |
| Q12.3 | 发布策略：blue/green / canary / rolling / recreate / OCI image swap / 不适用（dev-only）？回滚机制？ | categorical |
| Q12.4 | runbook / on-call playbook：常见故障模式 + 排查步骤。链接（即便指向 TODO）。 | narrative or link |
| Q12.5 | 升级流程：兼容性窗口、跨版本数据迁移、强制停机点。 | narrative |

### G13 · Build, Test, Deploy & Compatibility（构建、测试、部署、兼容）

> 来源：ISO 25010 Compatibility / Maintainability / Portability，AWS Operational Excellence
>
> **v1.1 重编号**：原 G14；G13 (Cost) 已 demote 到 §5 overlay。

| ID | 问题 | 类型 |
|---|---|---|
| Q13.1 | 构建命令：本模块单独构建怎么跑？ | list |
| Q13.2 | 测试矩阵：单元 / 集成 / smoke / e2e 各跑哪些 target？CI 必跑哪条？覆盖率目标？ | list + quantitative |
| Q13.3 | 部署 artifact 形态：binary / shared lib / container / firmware blob？签名 / 校验？ | categorical |
| Q13.4 | API 版本兼容策略：proto field 加减、breaking change 流程、deprecation 周期。 | narrative |
| Q13.5 | 跨平台 portability：Linux x86_64 / arm64 / Apple silicon / Windows / 嵌入式？哪些 target 支持？ | list |
| Q13.6a | **Schema / wire migration tooling — 下游 pin 半边**（v1.2 split）：本模块**依赖**外部 wire 或 schema（e.g. foundation pin / IDL repo），N → N+1 的迁移工具是什么？谁运行？兼容窗口多久？跨版本回滚是否支持？**任何 pin 上游模块的核心问题**。 | narrative |
| Q13.6b | **Schema / wire migration tooling — 自己拥有半边**（v1.2 NEW）：本模块**自己拥有**的 wire（如 action proto），版本演进策略是什么？deprecation 周期？给下游消费者的 migration tool / guide？**与 LA.4 合并：模块同时叠 L-public-api 时，LA.4 等同于 Q13.6b。** | narrative |

### G14 · Evolution & Roadmap（演进路线）

> 来源：arc42 §11 部分
>
> **v1.1 重编号**：原 G15。

| ID | 问题 | 类型 |
|---|---|---|
| Q14.1 | MVP 阶段（M0 / M1 / ...）每段交付什么？当前在哪一阶段？ | list |
| Q14.2 | 短期（1 quarter）+ 中期（1 year）+ 远期（>1 year）的演进方向。 | narrative |
| Q14.3 | 已知 tech debt 清单 + 退役方向。 | list |
| Q14.4a | **Doc-vs-code drift — 主动 drift**（v1.2 split）：表格 `Doc | 段落 | drift描述 | 建议动作 | owner | ETA`。每行必须可被对照代码验证。声明 lint：每条 drift 必须含 `proposed_action`（v1.2 NEW）。`arch_md_last_verified` 距今 > 90 天 ⇒ lint warn。 | list (table) |
| Q14.4b | **Intentional deferral list**（v1.2 NEW）：被故意推迟、不算 drift 的 deferred-debt（如 arch md 写"M2 阶段补 SLO"）。条目需链 Q15.1 风险表或 todo.yaml；不计入 Q14.4a 的 stale。 | list |

### G15 · Risks & Open Issues（风险）

> 来源：arc42 §11
>
> **v1.1 重编号**：原 G16。

| ID | 问题 | 类型 |
|---|---|---|
| Q15.1 | 已知技术风险（架构层面，不是 bug 层面）：每条 risk 有：描述 + 影响 + 缓解 / 回避方案 + owner + due date。 | list |
| Q15.2 | 开放问题（unresolved）：当前没决定的事，等什么条件才能决？阻塞谁？ | list |

### G16 · Glossary（术语表）

> 来源：arc42 §12
>
> **v1.1 重编号**：原 G17。

| ID | 问题 | 类型 |
|---|---|---|
| Q16.1 | 模块引入的领域 / 技术术语（如 "interaction_id" "turn" "session" "feature set"），定义 + 与其他模块同名概念的辨析。 | list (term → definition) |

> 模块没引入新术语：N/A + 一句话说明。

---

## 4. 层级 Overlay 题（按 core/domains/services 叠加）

### O-core · `core/*` 算法 / 计算库

| ID | 问题 | 类型 |
|---|---|---|
| OC.1 | 算法**正确性**指标：测试集 + 阈值（mAP / RMSE / IoU）。 | quantitative |
| OC.2 | 数值稳定性：精度边界（fp16 / fp32 / fp64）、退化输入处理。 | narrative |
| OC.3 | 复杂度：时间 / 空间 big-O。 | categorical |
| OC.4 | 是否 deterministic？给定输入是否 bit-identical 输出？ | categorical |
| OC.5 | 禁止依赖清单（foundation / zenoh / yaml-cpp / 文件系统等都不允许）。 | list |

### O-domain · `domains/*` 编排层

| ID | 问题 | 类型 |
|---|---|---|
| OD.1 | 编排拓扑：DAG / pipeline / graph executor / 状态机？ | categorical |
| OD.2 | 状态机的状态枚举 + 合法转移图。 | diagram |
| OD.3 | 节点之间的 FIFO 队列：容量 + 满时策略。 | list |
| OD.4 | 并发上限：同时多少 turn / session / chain 在跑？ | quantitative |
| OD.5 | 禁止依赖：不允许 foundation runtime / zenoh / YAML / 推理 SDK / fs / env。 | list |

### O-service · `services/*` 配置 + 运行时绑定层

| ID | 问题 | 类型 |
|---|---|---|
| OS.1 | bind / wire 顺序：从读 YAML → 构造 foundation adapter → 注入 domain → Start() 的步骤。 | narrative |
| OS.2 | 信号处理 + main loop：SIGINT / SIGTERM 怎样退出？lifecycle node 在哪一阶段就绪？**若无 graceful 实现，明确说"靠 SIGKILL 跌倒"+ §G5 Q5.6 中已展开影响**。 | narrative |
| OS.3 | 健康检查端点：HTTP / zenoh action / parameter exposing / 不暴露 / 委托给 OCI orchestrator？ | categorical |
| OS.4 | 是否注册到 lifecycle 节点 / discovery？**含 `transport-implicit-via-zenoh` 这一档**。 | categorical |
| OS.5 | 部署单元：1 binary 1 process？还是多进程协同？ | categorical |

---

## 5. 模块类型 Overlay 题（按需叠加，可选）

只有当模块**确实是这个类型**才叠加（在 §3.0 module declaration block 的 `module_type:` 列表里声明）。

### 应用门槛快速判断

| Overlay | 何时启用 | 何时**不**启用 |
|---|---|---|
| **L-public-api** | 模块自己 own wire / API surface 且有 ≥1 外部消费者；**或** monorepo-internal own-wire 且预期未来有外部消费者（声明 `external_clients: 0` 触发 LA.* 折叠为 lockstep-internal） | wire 委托给上游（responsibility_delegation 已声明） — 改用上游模块的 L-public-api |
| **L-data-store** | 模块持久化业务数据，并对外暴露 read/write API；模块负责一致性、恢复、迁移 | 仅缓存 / 仅持久化少量配置（< 100 KB）；状态存储委托给上游 |
| **L-ui-surface** | 用户直接交互的界面 / 表单 / 可视化 | 后台只暴露 API；CLI 工具（不构成"用户界面"语义） |
| **L-edge / L-firmware** | 跑在 MCU / SBC / 边缘节点的代码 | 在 OCI 容器里跑的服务（即使部署在边缘 SBC，也不是 firmware） |
| **O-cost-bearing** | 计算 / 存储 / 带宽 / license 直接产生外部账单或硬件资源敏感 | 内部基础设施（资源记入 repo 整体） |

### L-public-api · 对外稳定 API

> 仅当模块自己 own wire 时启用。wire 委托给上游 ⇒ 改在上游模块上叠这个 overlay。
> **v1.2 折叠规则**：声明 `external_clients: 0` ⇒ LA.1-LA.4 集体折叠为 "lockstep-internal: 0 external clients, see Q13.6b"。

| ID | 问题 | 类型 |
|---|---|---|
| LA.1 | 版本号策略（SemVer / CalVer / 内部代号 / `lockstep-internal`）。 | categorical |
| LA.2 | 兼容性矩阵：哪些 client 版本与哪些 server 版本可互操作？**`external_clients: 0` ⇒ N/A（folded）**。 | list |
| LA.3 | Deprecation 政策：声明 → 警告 → 删除的时间窗。**`external_clients: 0` ⇒ N/A（folded），等首个外部消费者出现再启动**。 | narrative |
| LA.4 | breaking change 的 migration tool / migration guide。**与 Q13.6b 合并：当模块叠 L-public-api 时，LA.4 = Q13.6b 的同义答**。 | link |

### L-data-store · 数据持久化型

> **v1.1 dedupe**：原 LD.1 / LD.3 与 G7 重复，已删；新增 writer model + schema migration。

| ID | 问题 | 类型 |
|---|---|---|
| LD.1 | **Writer model**：`single-writer` / `multi-writer-OCC` / `multi-writer-CRDT` / `quorum-write` / `single-writer + read-replicas`？ | categorical |
| LD.2 | 数据生命周期 + 保留期 + 删除流程（含合规要求）。 | narrative |
| LD.3 | **Schema / 数据迁移工具**：跨格式版本（proto / yaml / sqlite schema）的迁移路径？是否有自动 migration？回滚？**与 G13 Q13.6 互补：G13.6 关注"我作为下游怎么跟上游迁"，LD.3 关注"我作为存储自身怎么演化数据格式"**。 | narrative |
| LD.4 | 容量规划：当前数据规模？预期峰值？分区 / sharding 策略（如有）？ | quantitative |

### L-ui-surface · 用户界面

| ID | 问题 | 类型 |
|---|---|---|
| LU.1 | 可访问性（WCAG 等级、键盘可达、屏幕阅读器）。 | categorical |
| LU.2 | 国际化（i18n）：当前语言、加新语言流程。 | list |
| LU.3 | 设计系统 / token：依赖哪个？覆盖了哪些？ | list |
| LU.4 | 响应式断点：覆盖的屏幕尺寸 / 设备形态。 | list |

### L-edge / L-firmware · 边缘 / 固件

> v1.3 重大扩展：从 4 题扩到 10 题，覆盖 R3 critique 提出的"4 题严重不够"——加入 interrupt latency / control-loop budget / ISR re-entrancy / bootloader-app ABI / HW revision / calibration backup。LE.3 power 改为正确的轴（连续电流 + power-domain handover）。

| ID | 问题 | 类型 |
|---|---|---|
| LE.1 | 目标硬件 + 资源配置（MCU 型号 + RAM / Flash / CPU 频率 + 关键外设）。 | quantitative + list |
| LE.2 | OTA / DFU 升级流程 + 失败回滚机制 + A/B golden image vs single-buffer 取舍。**结合 Q10.1b 列出 update integrity**。 | narrative |
| LE.3 | **功耗 / 电流预算**（v1.3 改轴）：连续电流 (mA) 稳态 + 峰值 + 总线供电时长目标；power-domain 切换 (sleep modes / clock gating / 主从切换) 流程；UPS / 电池场景的退避策略。**`mW` 不是合适单位**（嵌入式更关心电流 + 时长）。 | quantitative + narrative |
| LE.4 | 硬件故障检测（看门狗 hw / sw、传感器漂移、ADC 自检、过流过温保护）。**已被 disable / 注释的保护必须显式列出 + 给恢复 ETA**。 | list |
| LE.5 | **中断延迟预算**（v1.3 NEW）：worst-case ISR latency + jitter + 测量方法（trace pin toggle / cycle counter / 等）。**HardRT-N2+ 必须给出量化数据**。 | quantitative |
| LE.6 | **实时控制环预算**（v1.3 NEW）：控制环频率 + 每周期 ISR budget + budget 分解（控制算法 / 信号处理 / 通信回包 / 监控等占比）+ 关键路径热点。 | quantitative + table |
| LE.7 | **ISR 嵌套 / 原子段纪律**（v1.3 NEW）：哪些 IRQ 允许嵌套？嵌套优先级矩阵；critical section 进入 / 退出约定；与 main loop 的共享数据保护（atomic / disable_irq / dual buffer）。 | narrative + (matrix table) |
| LE.8 | **Bootloader / app ABI**（v1.3 NEW）：vector table 边界、shared section 约定（boot info / param sector / DFU staging buffer）、ABI 版本号 + 不兼容时的 fail-safe 行为。**single-buffer DFU 必须列 brick 风险 + 缓解**。 | narrative |
| LE.9 | **HW 修订矩阵**（v1.3 NEW）：本固件支持哪些 board rev（V2.0 / V2.1 / ...）？rev 检测机制（GPIO ID / 1-wire / EEPROM）？跨 rev 兼容策略？ | list (table) |
| LE.10 | **校准 / 持久配置**（v1.3 NEW）：哪些参数存非易失存储（EEPROM 扇区 / Flash 配置区）？格式（binary blob / TLV / msgpack）？工厂默认值恢复流程？跨 FW 版本是否兼容？校准数据备份机制？**与 G7 Q7.2 的 `write-rare-flash` 配套**。 | list + narrative |

### O-cost-bearing · 成本承担

> **v1.1 NEW**：原 G13（universal baseline）demote 到 overlay。仅外部账单 / 物理资源敏感模块启用。

| ID | 问题 | 类型 |
|---|---|---|
| OC.1 | 计算资源成本：CPU 小时 / GPU 小时 / 内存 GB·小时（云）or 板载占用比（边缘）。 | quantitative |
| OC.2 | 存储 + 带宽成本（如适用）。 | quantitative |
| OC.3 | License / SDK / 第三方服务费用。 | quantitative or list |
| OC.4 | 成本敏感设计选择（如限流以节省、采样以省存储）。 | narrative |

---

## 6. Answer Matrix（答案矩阵）

文档末尾挂一个固定结构的 answer matrix，由 `ova check` 解析校验。

### 6.1 Markdown 表格格式（4 列 schema）

> **v1.1 改动**：v1 的 `落点 / 理由` 单列分裂成 `anchor` + `rationale` 两列；anchor 给 ✅ 行用，rationale 给 ⚠️/N/A 行用。

```markdown
## Answer matrix

> Schema: question-set-v1.1
> Module type: services / data-store
> Overlays applied: O-service, L-data-store
> SLO maturity: L0
> trust_class: internal-trusted

| Q | 答 | anchor | rationale |
|---|---|---|---|
| Q1.1 | ✅ | §0 一句话定位 | — |
| Q1.2 | ✅ | §1.3 不做什么 | — |
| Q3.4 | ✅ | §2 决策归属表 | — |
| Q5.1 | ✅ | §3.1 跨模块全景图（5 进程） | — |
| Q5.6 | ⚠️ TODO-accepted | — | 当前阶段无 graceful；写入稀疏，影响半径限于丢失最后一笔 in-flight set |
| Q8.4 | N/A (slo_maturity=L0) | — | SLO 未定义；待 M2 阶段升级到 L1 |
| Q10.1 | ✅ (folded) | — | trust_class = internal-trusted ⇒ posture = open-trusted-LAN，子项免展开 |
| Q13.6 | ⚠️ TODO-blocked | — | 阻塞于 foundation v1 pin bump；ETA = UPSTREAM-123 合入后 |
| LD.3 | ⚠️ TODO-blocked | — | v0/v1 textproto 迁移工具待实现；ETA = M2 |
```

**列约定：**
- ✅：anchor 必填（指向本文档的 section / 子节标题），rationale 留 `—`
- ⚠️ TODO-blocked：anchor 留 `—`，rationale 必填且包含 *阻塞条件 + ETA*
- ⚠️ TODO-accepted：anchor 留 `—`，rationale 必填且包含 *为何接受 + 重新评估的条件*
- ⚠️ TODO-deferred-until（v1.2 NEW）：anchor 留 `—`，rationale 必填且必须含明确触发条件（如 "until sample-client integrates" / "until arch/decisions/ rollout"）。区别于 blocked（有 ticket / ETA）和 accepted（永久接受当前空缺直到重评估窗）。
- ⚠️ TODO（裸）：lint **warn**，要求升级为 blocked / accepted / deferred-until
- N/A：anchor 留 `—`，rationale 必填（指出为什么不适用，e.g. `slo_maturity=L0` / `trust_class=internal-trusted` / `wire-schema=delegated`）
- ✅ (folded)：因 §3.0 声明块自动折叠的题；anchor 可留 `—`，rationale 写折叠原因（如 `trust_class=internal-trusted` / `external_clients=0` / `audit_posture=none`）
- ❌（lint failure）：未在 matrix 中出现 = doc 不合格

**v1.2 matrix 结构规则**：matrix 行数 > 40 时，**必须**按通用基线分子表，每个 G 类一份子表，overlay 单独成表：

```markdown
## Answer matrix

> Schema: ...

### Baseline G1-G8

| Q | 答 | anchor | rationale |
|---|---|---|---|
| Q1.1 | ✅ | ... | — |
...

### Baseline G9-G16

...

### Overlay O-service

...

### Overlay L-public-api

...
```

行数 ≤ 40 可以保留单表。lint warn 触发：行数 > 40 且未分组。

### 6.2 lint 校验规则

`ova check` 应该：
1. 解析 §3.0 module declaration block（YAML frontmatter 或 codeblock）
2. 解析末尾 `## Answer matrix` 表格 + 它前面的 `> Schema:` 头
3. 校验 schema 与 ova skill 期望的版本一致
4. 校验通用基线题 G1-G16 全部出现
5. 校验声明的层级 overlay 题（O-core / O-domain / O-service）全部出现
6. 校验 `module_type:` 触发的类型 overlay 题全部出现
7. 校验 ✅ 的 anchor 真实存在（CJK slug 用宽松匹配 + `§N.M` 符号引用兜底）
8. 校验 ⚠️ TODO-blocked 含 `eta` 或 `ETA`、`blocked` 关键字
9. 校验 ⚠️ TODO-accepted 含"接受 / acceptable / revisit / 重新评估"等关键字
10. 校验 ⚠️ TODO-deferred-until 含 `until`/`触发`/`trigger` 关键字 + 触发条件（v1.2 NEW）
11. 校验 N/A 含 `rationale`，且 rationale 中关键字与 §3.0 声明块对齐（e.g. 若 rationale 写 `trust_class=internal-trusted`，则该值在声明块里必须真存在）
12. 校验 `slo_maturity` 声明值与 G8 题的折叠状态一致；`L0-with-soft-notes` 时 Q8.6 必须有定性观察句子（v1.2 NEW）
13. 校验 `responsibility_delegation` 各 key 引用的 path 真实存在（git ls-files 校验）（v1.2 NEW）
14. 校验 `audit_posture: none` 时 Q10.3 是 `✅ (folded)`（v1.2 NEW）
15. 校验 `external_clients: 0` 且叠了 L-public-api 时 LA.1-LA.4 是 `✅ (folded)`（v1.2 NEW）
16. 校验 `arch_md_last_verified` 距今 ≤ 90 天，否则 warn（v1.2 NEW）
17. 校验 Q14.4a 表格每行有 `proposed_action` 列（v1.2 NEW）
18. 校验 matrix > 40 行时已按 G 类分子表（warn）（v1.2 NEW）

---

## 7. 与 SKILL.md 的整合（决议：路线甲，删 seven-sections）

**决议（v1.1 升级）**：路线甲 — 删 SKILL.md "Seven sections per module" 节，加 "Single-doc with answer matrix + delegation block" 节，引用本题目集 v1.1。理由：

- ova 早期用户基数小（一个匿名 pilot repo + ova 自己），迁移面有限
- 双轨制让 skill 自身复杂度上升
- "题目集 + 自由叙事 + 委托声明"是对的抽象，应该单点 commit

旧 mode 不保留，老 repo 升级时旧 4-file md 移到 `arch_legacy/`。

---

## 8. 验证路径（dogfood）

1. ✅ **R1: 手工写一份样本 doc** — 在匿名 pilot 的小型 configuration service 上完成；产出 README 草稿与 critique。本 v1.1 即基于 R1 critique 迭代。
2. ✅ **R2: 复杂度差异最大模块** — 在匿名 pilot 的 stateful control service 上完成，验证了 v1.1 的委托声明、SLO maturity tier、observability posture 在复杂控制流模块上的适用性。
3. ✅ **R3: 异类 overlay** — 在匿名 pilot 的 embedded-control module 上完成，验证 L-edge / LE 子集 + G2 Constraints 在 MCU 场景的合理性。
4. **改 SKILL.md + `ova check`**：把 seven-sections 替换成 v1.1 + matrix lint。
5. **批量重生成匿名 pilot corpus**：按 `index.yaml` 顺序重做代表性模块。
6. **dogfood ova 自己**：ova 仓本来也是 four-section 风格，重做。

---

## 9. 待讨论 / 已收口

**已收口（基于 R1）**
- ✅ 题目 ID 稳定：永远只追加，废弃用 deprecated 标记。
- ✅ Answer matrix 列 schema：4 列（Q | 答 | anchor | rationale）。
- ✅ TODO 子类型：blocked / accepted。
- ✅ Cost 题位置：demote 为 O-cost-bearing overlay。
- ✅ 委托声明 vs 重复 N/A：用 §3.0 声明块 + lint 折叠。

**仍待讨论**
- 量化答案口径（ms vs μs、MB vs MiB）：倾向**不强制**，但 lint 警告数字字面量没带单位。
- 跨模块题（端到端流跨 ≥3 个模块）：v1 / v1.1 不收，留给 v2。
- 多模块 ADR 该挂哪儿：跨模块决策建议挂 `arch/decisions/ADR-NNNN.md`，模块 doc 通过 Q3.3 链接引用。
- "thin-module mode"（matrix 隐式 / 只 lint 出现的题）：R1 critique 提议过；待 R2 验证薄壳是否还是普遍模式再决定。
- Quality goal 一致性反向校验（每个 design decision 引用其服务的 quality goal）：v1.1 不强制；v2 评估。

---

## 10. 题目数与覆盖

| 维度 | v1 | v1.1 | v1.2 | v1.3 | 备注 |
|---|---|---|---|---|---|
| 通用基线大类 | 17 | 16 | 16 | 16 | G13 Cost demote（v1.1） |
| 通用基线题 | ~60 | ~50 | ~52 | ~54 | v1.3 加 Q8.2-RT / Q10.1b / Q5.4 重新合并 |
| 层级 overlay 题 | 15 | 15 | 15 | 15 | 不变 |
| 类型 overlay 题 | 16 | 21 | 21 | **27** | v1.3 LE.* 从 4 扩到 10 |
| 单模块常态题数 | ~65-75 | ~55-65 | ~50-60 | ~50-60 | 折叠机制保持有效 |
| 单 FW 模块题数 | — | — | ~50 | **~60** | LE 扩展 + Q8.2-RT |
| 单模块上限（叠所有 overlay） | ~90 | ~85 | ~85 | ~95 | LE 扩 6 题 |
| §3.0 声明块字段 | — | 5 | 9 | 10 | v1.3 加 hardrt_maturity |

---

## 11. 待讨论 / 已收口（v1.2 更新）

**v1.2 已收口**
- ✅ 3-角度冗余（Q3.4 + Q6.5 + Q13.6 + LA.4 触及同一 wire migration 故事）：通过让 §3.0 `responsibility_delegation` 自动 lint 生成 Q3.4 委托行 + Q6.5 收窄为"当前状态"（Q13.6 管"演进/迁移路径"）+ LA.4 = Q13.6b 同义
- ✅ TODO-deferred-until 第 3 子类型加入
- ✅ Matrix > 40 行 G 分组规则
- ✅ §3.0 字段扩展（audit_posture / external_clients / arch_md_last_verified）
- ✅ Q5.3 / Q14.4 表格格式 promote 为规范
- ✅ Q5.4 split（service-host scheduler / transport scheduler）
- ✅ `module_type: volatile-state` 新增（覆盖 stateful-but-volatile control service）

**仍待讨论**
- 量化答案口径（ms vs μs、MB vs MiB）：倾向**不强制**，但 lint 警告数字字面量没带单位
- 跨模块题（端到端流跨 ≥3 个模块）：留给 v2
- 多模块 ADR 该挂哪儿：跨模块决策建议挂 `arch/decisions/ADR-NNNN.md`，模块 doc 通过 Q3.3 链接引用
- "thin-module mode"（matrix 隐式 / 只 lint 出现的题）：R1 critique 提议过；已通过 §3.0 折叠机制部分缓解
- Quality goal 一致性反向校验（每个 design decision 引用其服务的 quality goal）：v1.2 不强制；v2 评估
- Q14.4 enforcement loop：每条 drift 是否需要绑定 MR / Linear ticket（lint 暂未强制，建议先 warn 再决定）

---

## 12. v0 → v1 → v1.1 → v1.2 关键改动追溯

**v0 → v1**（已记入 v1 §10）：补全 Constraints / Decisions / Quality Goals & SLOs / Security / Operability / Cost / Risks / Glossary 8 大类 + 4 类型 overlay + answer matrix。

**v1 → v1.1**（基于 R1 dogfood）：

| # | 改动 | 来源 | 影响 |
|---|---|---|---|
| 1 | NEW §3.0 module declaration block（trust_class / responsibility_delegation / slo_maturity / module_type） | R1 critique #1 + #4 | thin shell 模块的"重复 N/A / TODO"被 lint 自动折叠 |
| 2 | NEW Q3.4 决策归属层 | R1 critique 关于 Q3.2 单/双向门假设 | 表达"决策由上游拥有"，不再硬塞模块层 |
| 3 | RENAME Q5.6 关闭路径（含 graceful 缺席分支） | R1 critique 关于 minimal host shutdown | 主动surface "不实现 graceful" 这个事实 |
| 4 | RESTRUCTURE G8 SLO maturity 分级 (L0-L3) | R1 critique #3（6 行 TODO 合并） | L0 模块从 6 题减为 1 行声明 |
| 5 | MERGE Q10.1+10.2+10.4 → Q10.1 Auth/Encryption Posture | R1 critique 关于 4 行重复"内部 trusted" | 内部模块从 4-5 题减为 1 行 |
| 6 | MERGE Q11.3-11.6 → Q11.3 Observability Stack | R1 critique 关于 4 行重复"无" | 同上 |
| 7 | DEMOTE G13 Cost → O-cost-bearing overlay | R1 critique #5（universal baseline 不合适） | 内部模块不再 N/A 4 行 |
| 8 | NEW Q13.6 Schema/wire migration tooling | R1 critique 关于 v0/v1 wire 迁移盲点 | 任何 pin 上游的模块都要明示迁移路径 |
| 9 | NEW Q14.4 Doc-vs-code drift | R1 critique 关于 v0/v1 vocabulary 混用 | 主动管理文档新鲜度 |
| 10 | DEDUPE L-data-store: 删 LD.1/LD.3，新 LD.1 writer model + LD.3 schema migration | R1 critique #2（LD.1-3 与 G7 重叠） | 类型 overlay 不再重复基线题 |
| 11 | NEW §5 应用门槛快速判断表 | R1 critique 关于 overlay 选择主观性 | 两个 ova-user 产出的 doc 现在更可比 |
| 12 | UPGRADE answer matrix: 4 列 schema + TODO-blocked/accepted 子类型 + folded 状态 | R1 critique 关于"落点/理由"列冲突 | lint 规则可执行性更强 |
| 13 | SOFTEN wording: Q1.3 / Q1.6 / Q1.4 / Q2.2 / Q2.4 / Q6.2 / Q6.5 / OS.2 / OS.4 / Q9.2 / Q12.3 / Q10.4 允许"指向上级" / "指向 transport"等弱化答 | R1 critique 多处"模块 vs repo"边界 | 不再要求模块对自己不拥有的事情写满文 |

---

**v1.1 → v1.2**（基于匿名 R2 stateful-control pilot 的 dogfood；具体模块名与规模数据不公开）：

| # | 改动 | 来源 | 影响 |
|---|---|---|---|
| 1 | §3.0 加 4 字段：`audit_posture` / `external_clients` / `arch_md_last_verified` / `module_type` 扩展 `volatile-state` | R2 critique 关于 §3.0 应继续吸纳重复关注 | 新增 5 条 lint 折叠规则；Q10.3 / LA.* / Q14.4 / Q7.2 都因此简化 |
| 2 | `responsibility_delegation` 允许 fan-out（`<key>-<id>`）+ 路径 lint 校验 | R2 模块消费多个不同上游 wire 的实际场景 | 多上游模块表达更自然 |
| 3 | Q3.4 重定义：仅答"拥有 / 监管"，"委托"由 §3.0 自动 lint 生成 | R2 critique 关于 Q3.4 与 §3.0 90% 重复 | 去 R1+R2 的 3-角度冗余之一 |
| 4 | Q6.5 收窄为"当前 wire 兼容状态"，演进 / 迁移路径走 Q13.6 | R2 critique 关于 wire 迁移在 4 处被回答 | 去重 |
| 5 | Q13.6 split → Q13.6a (downstream-pin) + Q13.6b (self-owned-evolution) | R2 critique 关于"模块同时 own + depend"用例 | 双向迁移策略各自有归属题 |
| 6 | Q14.4 split → Q14.4a (主动 drift, 必带 proposed_action) + Q14.4b (intentional deferral) | R2 critique 关于"stale by neglect" vs "stale by intentional deferral" | drift 表更可执行 |
| 7 | TODO-deferred-until 第 3 子类型 | R2 critique 关于 LA.* / Q3.3 不属于 blocked / accepted | 子类型完整覆盖 |
| 8 | Q8.2 加 `L0-with-soft-notes` 档 | R2 critique 关于 target device 上的定性延迟观察 | L0/L1 之间有了第三档 |
| 9 | Q11.3 加 5th 列 `structured-error-events` | R2 critique 关于 SRE 缺 events vs stderr | 可观测性矩阵更完整 |
| 10 | Q5.3 加 5 列表格规范 + Q5.4 split (service-host vs transport scheduler) | R2 critique 关于工作线程 + transport callback pool 的 2 轴问题 | 表达更精确 |
| 11 | Q7.2 加 `volatile-only` 一档；`module_type: volatile-state` 自动选 | R2 critique 关于 "stateful-but-volatile" 不属 data-store | 涵盖编排状态机 |
| 12 | L-public-api applicability 加 `external_clients: 0` 折叠 lockstep-internal | R2 critique 关于 monorepo-internal own-wire 模糊 | LA.* 在等首批外部消费者前不再产 4 行弱 TODO |
| 13 | Matrix > 40 行强制按 G 分组规则 + 8 条 lint 规则补全 | R2 critique 关于 80 行 matrix 难读 | 大模块 doc 仍可读 |

---

## 13. R1 + R2 dogfood 报告（已沉淀进 v1.2）

**R1**：匿名 pilot 的 thin service shell；产出叙事 README 与 critique，并驱动 v1.1 改动。
**R2**：匿名 pilot 的 stateful control service；产出更大规模的 README 与 critique，并驱动 v1.2 改动（含上 §12 表）。

**R2 关键观察**：v1.1 的核心新机制（§3.0 / SLO maturity / Q11.3 checklist）在 fat 模块上**全部成立**。但发现 v1.1 引入的新冗余：3-角度回答同一 wire migration 故事（Q3.4 / Q6.5 / Q13.6 / LA.4）。v1.2 通过让 §3.0 自动生成 Q3.4 委托行 + Q6.5/Q13.6/Q13.6b/LA.4 各自有清晰归属来解决。

**R2 比例结论**：R2 模块的实现表面积显著大于 R1，但文档长度没有线性增长。说明 v1.1 的折叠机制在复杂模块上确实压缩有效；原始规模数据保留在私有实验记录中。

**v1.2 → v1.3**（基于匿名 R3 embedded-control pilot；具体芯片、工具链、频率和协议细节不公开）：

| # | 改动 | 来源 | 影响 |
|---|---|---|---|
| 1 | NEW Q8.2-RT 平行 hard-RT 成熟度 ladder（HardRT-N0..N3）；§3.0 加 `hardrt_maturity` 字段 | R3 critique #1：SRE-style SLO 不是 hard-RT 抽象 | FW / 实时控制模块有了正确的成熟度框架 |
| 2 | NEW Q10.1b Code-update integrity posture（unsigned / crc-only / signature-required / secure-boot-chained / tee-enclave） | R3 critique #2：integrity-only update path 被 Q10.1 折叠掉了 | FW / OTA 模块的 update 攻击面不再被网络 posture 覆盖 |
| 3 | Q5.4 重新合并为单轴 categorical，**仅 services / domains 必答 Q5.4b 传输调度** | R3 critique #3：bare-metal MCU 双轴塌缩为"main loop + interrupt controller" | 服务侧切分保留；FW / core 不被强加错维度 |
| 4 | Q7.2 加 `write-rare-flash` 一档 | R3 critique #4：偶发配置写场景缺一档 | FW 校准 / 偶尔写 flash 的场景有了 first-class 答 |
| 5 | LE-edge overlay 从 4 题扩到 10 题（加 LE.5 中断延迟 / LE.6 控制环预算 / LE.7 ISR 嵌套 / LE.8 bootloader-app ABI / LE.9 HW 修订矩阵 / LE.10 校准/持久配置；LE.3 改轴为电流而非 mW） | R3 critique #5：LE 4 题严重不够，且 LE.3 power 单位错 | FW 模块 overlay 终于够用 |
| 6 | Q5.3 thread enumeration 表格扩展支持 bare-metal（main loop + ISRs 列向量号 / 优先级 / 触发源） | R3 实战需要 | FW 调度模型可表达 |
| 7 | LE.2 OTA 与 Q10.1b 联动；LE.10 与 Q7.2 `write-rare-flash` 联动 | 同 R3 critique 多处 | overlay 间不重复，但有交叉引用 |

---

## 13. R1 + R2 + R3 dogfood 报告（已沉淀进 v1.3）

**R1**：匿名 pilot 的 thin service shell；验证委托折叠与 baseline 密度。
**R2**：匿名 pilot 的 stateful control service；验证复杂运行时与 volatile-state 表达。
**R3**：匿名 pilot 的 embedded-control module；验证 hard-RT、code-update integrity 与 edge overlay。

**收敛信号**：改动数 13 → 13 → 7，递减约 50%。R3 改动**全部是新增 / 扩展**，没有撤销 v1.1 / v1.2 的任何决定。三轮 dogfood 覆盖三种结构上正交的模块类型（thin services / fat services / bare-metal firmware），每轮都验证了上一版的核心抽象。判定 **v1.3 已收敛**，可以进入下一阶段（改 SKILL.md + `ova check`）。

---

## 14. v1.3 addendum 2026-05-11（来自匿名 second pilot）

第二个匿名 pilot 暴露了一个 v1.3 没覆盖的场景：**legacy substrate 模块**。该模块仍活跃维护，但主要产品编排已经迁往接替模块；它既不是 sunset-dead，也不是 active-mainline，因此不适合塞进 `module_layer` 原有的 6 个值（core / domains / services / firmware / infra / tooling）。具体仓库名、目录名和规模数据不进入公开题目集。

| # | 改动 | 来源 | 影响 |
|---|---|---|---|
| 1 | NEW `module_layer: legacy` 值 + lint：G8.* / G14.1-3 折叠；G9.* 不折叠；§3.0 必须含 `migration_target:` | second pilot 的 legacy-substrate scope 决策 | "in-migration substrate" 不再被强塞到 `infra` 或 `core` |

**v1.3 addendum 不构成新版本号** —— 单一 backwards-compat enum value 扩展，配套 1 条 lint 规则。v1.4 留给下一轮 dogfood 触发的实质性 rubric 变化。

---

## 15. Process meta · Q&A workflow（来自匿名 second pilot Round 1-4 教训）

匿名 second pilot 暴露的另一个问题是 **doctrine bump 流程缺失**：

- v1.3 在第一个匿名 pilot 落地是"先 dogfood R1/R2/R3，再 land READMEs"——dogfood 阶段 ova-user agent 是 stand-in for owner，rubric vocabulary 在 agent ↔ agent 之间通用。
- second pilot 不走 dogfood，直接面对真人 owner。结果：agent 用 `module_type` / `trust_class` / `slo_maturity` 等 rubric 词汇追问 owner，owner 一句"我不知道 SLO 是什么"暴露了 rubric vocabulary 不是 ergonomics 一面，而是 ova 内部记账。

**修法**：SKILL.md `Always do during execution` 新增两条规则（`bootstrap & doctrine bump are Q&A workflows` + `Q&A uses the user's language, not the rubric's`）；新增 §G 分支专门 cover doctrine bump 场景；§Never do 三条新增禁止 (a) 越过 user alignment 跑 single-folder code survey、(b) 在 §3.0 未签前写 README body、(c) 让 user 用 rubric 词汇回答架构问题。

详见同 PR 的 SKILL.md 修改。

**未覆盖但已知 OK 的模块类型**：core/* 算法库、domains/* 编排层、UI 模块（可用合成的 `sample-client` 手工样本验证 LU.* overlay）。如未来有新模块类型 surface，加 v1.x 即可，不需要回归。

**下一步**（已不属本题目集 scope）：
1. 改 ova SKILL.md：删 seven-sections，加 single-doc + answer matrix 模式 + §3.0 声明块要求
2. 改 `ova check`：实现 §6.2 的 18 条 lint 规则
3. 批量重生成匿名 pilot corpus（按 index.yaml，每个模块 README + matrix）
4. dogfood ova 自身的 arch/
