# Question Set v1 · 架构文档验收题目集

> Status: Draft 2 — 已对标主流框架补全空白，v0 见 `question-set-v0.md`
> Purpose: 把 ova 产出标准从 "seven sections per module" template 改成 "题目集 acceptance test"
> Scope: 单仓单模块层面；跨仓 / 跨域协调题在 v2 扩展

---

## 1. 设计原则

1. **题目是 acceptance test，不是 template field**——doc 形式自由，但每题必须有落点。
2. **"不适用 / 暂未定 / 等 MVP-N"也是答**——必须显式 N/A 或 TODO + 理由，空白 = fail。
3. **题目分层**：通用基线（每模块必答） + 层级 overlay（core / domains / services 各加几题） + 模块类型 overlay（公共 API / 数据存储 / UI 等可选叠加）。
4. **答案类型**：定性（categorical）/ 定量（quantitative）/ 叙事（narrative）/ 清单（list）/ 决策（decision-with-rationale）/ 关系图（diagram）。skill lint 按类型校验。
5. **题目稳定 > 题目全**：v1 控制在 ~60 题以内；只追加不重排，废弃用 deprecated 标记。

---

## 2. 与主流框架的对应关系

题目集不是从零发明，而是从工业实践萃取的最小公倍集。每类题目会标注它来自哪些框架，方便交叉验证完整性。

| 框架 | 重点 | 影响题目分类 |
|---|---|---|
| **arc42** (12 sections) | 通用模板 | G1 Identity / G2 Constraints / G3 Decisions / G6 Quality / G11 Risks / G12 Glossary |
| **AWS Well-Architected** (6 pillars) | 云架构评审 | G7 Reliability / G8 Performance / G9 Security / G10 Operability / G13 Cost |
| **ISO/IEC 25010** (8 quality chars) | 质量模型 | G6 Quality goals / G8 Performance / G9 Security / G14 Compatibility |
| **Kruchten 4+1** (5 views) | 多视角 | G4 Structure / G5 Runtime / G10 Deployment |
| **Mark Richards** (3 char categories) | 操作 / 结构 / 横切 | G6 Quality goals 拆分维度 |
| **SRE** (SLI / SLO / error budget) | 可靠性度量 | G6 Quality goals 量化 |
| **Microservices resilience patterns** | 失败模式 | G7 Failure & Resilience |

---

## 3. 通用基线题（universal baseline · 每模块必答）

### G1 · Identity, Scope & Stakeholders（身份、边界、利益相关方）

> 来源：arc42 §1 + §3，4+1 logical view

| ID | 问题 | 类型 |
|---|---|---|
| Q1.1 | 这个模块解决什么问题？一句话定位是什么？ | narrative |
| Q1.2 | **不做**什么？哪些相邻能力被显式排除在外？非目标指向哪里？ | list |
| Q1.3 | 主要利益相关方有谁（用户 / 调用方 / 运维 / 合规 / 计费）？他们各自最在乎什么？ | list |
| Q1.4 | 它 own 哪些 IDL / proto / 公共类型？ | list |
| Q1.5 | 它 consume 哪些外部 IDL / proto？依赖哪些上游模块？ | list |
| Q1.6 | 谁是 owner team / on-call？升级路径？ | categorical |

### G2 · Constraints（硬约束）

> 来源：arc42 §2

| ID | 问题 | 类型 |
|---|---|---|
| Q2.1 | 技术约束：必须用 / 不能用的语言、运行时、框架（如 C++20、Bazel、no STL exceptions）？ | list |
| Q2.2 | 组织约束：必须遵守的代码规范、CR 流程、CI gate？ | list |
| Q2.3 | 法规 / 合规约束（GDPR / 等保 / 出口管制 / 数据本地化）？ | list |
| Q2.4 | 时间 / 预算 / 人力约束（影响架构选择的资源约束）？ | narrative |

### G3 · Decisions / ADRs（架构决策）

> 来源：arc42 §4 + §9，ADR 文化

| ID | 问题 | 类型 |
|---|---|---|
| Q3.1 | 关键决策：每个有影响力的设计选择是什么？为什么这样选？被淘汰的备选项是什么？ | decision-with-rationale |
| Q3.2 | 决策的可逆性：哪些是**单向门**（不可逆，要慎重）？哪些是**双向门**（试错友好）？ | categorical |
| Q3.3 | 这些决策对应的 ADR / 设计文档 / MR 链接？ | list |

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
| Q5.3 | 每个进程**几个线程 / async task**？分别管什么？ | quantitative + list |
| Q5.4 | 调度模型：OS thread / async runtime（tokio / smol / 自研） / actor / event loop？ | categorical |
| Q5.5 | 启动顺序：进程间依赖 + 进程内 init 阶段。 | narrative |
| Q5.6 | 关闭顺序：graceful shutdown vs hard kill 的边界、超时、未完成任务的归宿。 | narrative |

### G6 · Communication（跨进程 + 进程内通信）

> 来源：arc42 §6，microservices service mesh

| ID | 问题 | 类型 |
|---|---|---|
| Q6.1 | 跨进程 transport：zenoh / gRPC / shm / unix socket / pipe？每条边一行（caller, callee, transport, encoding, RPC pattern, 主题/服务名）。 | list (table) |
| Q6.2 | 进程内通信：channel（mpsc / spmc / broadcast）/ lock + shared mem / actor mailbox / 直接调用？ | categorical |
| Q6.3 | 队列容量 + 满时策略（block / drop-oldest / drop-newest / panic）？ | quantitative + categorical |
| Q6.4 | 背压机制：上游怎么感知下游慢了？ | narrative |
| Q6.5 | 序列化版本兼容：proto / flatbuffers 字段加减规范？ | narrative |

### G7 · State & Persistence（状态与持久化）

| ID | 问题 | 类型 |
|---|---|---|
| Q7.1 | 哪些组件是 stateful 的？状态在内存 / 磁盘 / 远端哪一处？ | list |
| Q7.2 | 持久化策略：write-through / write-back / checkpoint / 不持久？ | categorical |
| Q7.3 | 重启后状态如何恢复？是否会丢数据？丢什么不丢什么（RPO / RTO）？ | narrative + quantitative |
| Q7.4 | 多写者一致性：OCC / 锁 / 主从 / 单写者？ | categorical |
| Q7.5 | 备份 / 恢复：是否有？周期？演练频率？ | categorical |

### G8 · Quality Goals & SLOs（质量目标 + 服务等级）

> 来源：arc42 §1 quality goals + §10，ISO 25010，SRE

| ID | 问题 | 类型 |
|---|---|---|
| Q8.1 | **Top 3 质量优先级排序**（如 latency > correctness > maintainability）。一致性约束：模块的所有设计选择要回扣到这个排序。 | list (ranked) |
| Q8.2 | SLI（measurable indicators）：延迟 / 错误率 / 吞吐 / 饱和度 / 可用性，分别怎么测？ | list |
| Q8.3 | SLO（reliability targets）：例 "p99 延迟 < 50ms over 7d 滚动窗口"。 | quantitative |
| Q8.4 | Error budget 策略：消耗 50% / 75% / 100% 时各做什么？ | narrative |
| Q8.5 | 端到端**延迟**目标：p50 / p99 / max。在哪条路径上量？ | quantitative |
| Q8.6 | 吞吐目标：消息/秒、帧/秒、QPS。 | quantitative |
| Q8.7 | **资源预算**：进程 RSS / 关键缓冲区上限 / CPU 稳态 % / 峰值 %。 | quantitative |
| Q8.8 | 关键路径（hot path）是哪条？测量在哪个测试 / 监控里？ | narrative |

### G9 · Failure & Resilience（失败模型 + 弹性）

> 来源：AWS Reliability pillar，microservices resilience patterns，SRE

| ID | 问题 | 类型 |
|---|---|---|
| Q9.1 | 失败半径：本模块某进程 crash 影响哪些上下游？是否构成 SPOF？ | narrative |
| Q9.2 | restart 策略：自动 / 看门狗 / supervisord / 手动？指数退避？最大重试？ | categorical + quantitative |
| Q9.3 | 弹性模式覆盖：retry（with backoff）/ circuit breaker / bulkhead / rate limit / timeout / fallback / DLQ。每条勾选用了哪些。 | list (checklist) |
| Q9.4 | 异常向上 propagate 的边界：哪些错误就地处理，哪些向调用方汇报，哪些向运维汇报（alert）？ | narrative |
| Q9.5 | 雪崩防护：是否有压测验证临界点？跌倒后能否自我恢复？ | narrative |
| Q9.6 | 灾难恢复：跨可用区 / 跨机房 / 跨区域是否需要？RPO / RTO 目标？ | quantitative |

### G10 · Security & Privacy（安全 + 隐私）

> 来源：AWS Security pillar，arc42 §8 crosscutting，Mark Richards cross-cutting

| ID | 问题 | 类型 |
|---|---|---|
| Q10.1 | AuthN（who are you）：本模块如何鉴权？token / mTLS / capability / 不鉴权（trusted boundary）？ | categorical |
| Q10.2 | AuthZ（what can you do）：访问控制策略？谁能调本模块的什么 surface？ | narrative |
| Q10.3 | 数据分级：处理的数据敏感级别（公开 / 内部 / 机密 / PII）？ | categorical |
| Q10.4 | 加密：at-rest（磁盘）+ in-transit（网络） 是否加密？密钥管理在哪里？ | categorical |
| Q10.5 | 审计 log：哪些事件必留审计（mutate operations / auth events）？保留期？ | list |
| Q10.6 | 已识别威胁 + 缓解策略（STRIDE / 攻击面分析）。如果是内部模块且没做：N/A + 理由。 | narrative |

### G11 · Configuration & Observability（配置面 + 可观测）

> 来源：arc42 §8，AWS Operational Excellence，microservices observability

| ID | 问题 | 类型 |
|---|---|---|
| Q11.1 | 配置来源：YAML / parameter_runtime / env / cmdline。优先级。 | categorical + narrative |
| Q11.2 | 启动时定 vs 运行时可改：哪些字段可热更新？通知机制？ | list |
| Q11.3 | log：哪些事件被记？level 矩阵。结构化字段（trace_id / request_id 等）。 | list |
| Q11.4 | metric：counter / gauge / histogram。命名规范（如 Prometheus 三段命名）。 | list |
| Q11.5 | trace：哪些 span 被打？parent / child 关系。关键 trace key。 | list |
| Q11.6 | 健康检查 / liveness / readiness 端点。alert 规则。 | categorical + list |

### G12 · Operability（可运维性）

> 来源：AWS Operational Excellence，SRE，arc42 §7 Deployment View

| ID | 问题 | 类型 |
|---|---|---|
| Q12.1 | 部署单元：1 binary 1 process？容器？多进程协同？ | categorical |
| Q12.2 | 部署拓扑：单机 / 多机 / 跨机房？副本数？亲和性约束？ | narrative + diagram |
| Q12.3 | 发布策略：blue/green / canary / rolling / recreate？回滚机制？ | categorical |
| Q12.4 | runbook / on-call playbook：常见故障模式 + 排查步骤。链接（即便指向 TODO）。 | narrative or link |
| Q12.5 | 升级流程：兼容性窗口、跨版本数据迁移、强制停机点。 | narrative |

### G13 · Cost（成本）

> 来源：AWS Cost Optimization pillar；嵌入式 / 边缘场景仍然适用（CPU / 内存 / 功耗 / 存储）

| ID | 问题 | 类型 |
|---|---|---|
| Q13.1 | 计算资源成本：CPU 小时 / GPU 小时 / 内存 GB·小时（云）or 板载占用比（边缘）。 | quantitative |
| Q13.2 | 存储 + 带宽成本（如适用）。 | quantitative |
| Q13.3 | License / SDK / 第三方服务费用（如适用）。 | quantitative or list |
| Q13.4 | 成本敏感设计选择（如限流以节省、采样以省存储）。 | narrative |

> **可选维度**：内部基础设施模块通常 N/A 主要项，给一句"不适用：内部组件，成本归仓库整体而非本模块"即可。

### G14 · Build, Test, Deploy & Compatibility（构建、测试、部署、兼容）

> 来源：ISO 25010 Compatibility / Maintainability / Portability，AWS Operational Excellence

| ID | 问题 | 类型 |
|---|---|---|
| Q14.1 | 构建命令：本模块单独构建怎么跑？ | list |
| Q14.2 | 测试矩阵：单元 / 集成 / smoke / e2e 各跑哪些 target？CI 必跑哪条？覆盖率目标？ | list + quantitative |
| Q14.3 | 部署 artifact 形态：binary / shared lib / container / firmware blob？签名 / 校验？ | categorical |
| Q14.4 | API 版本兼容策略：proto field 加减、breaking change 流程、deprecation 周期。 | narrative |
| Q14.5 | 跨平台 portability：Linux x86_64 / arm64 / Apple silicon / Windows / 嵌入式？哪些 target 支持？ | list |

### G15 · Evolution & Roadmap（演进路线）

> 来源：arc42 §11 部分

| ID | 问题 | 类型 |
|---|---|---|
| Q15.1 | MVP 阶段（M0 / M1 / ...）每段交付什么？当前在哪一阶段？ | list |
| Q15.2 | 短期（1 quarter）+ 中期（1 year）+ 远期（>1 year）的演进方向。 | narrative |
| Q15.3 | 已知 tech debt 清单 + 退役方向。 | list |

### G16 · Risks & Open Issues（风险）

> 来源：arc42 §11

| ID | 问题 | 类型 |
|---|---|---|
| Q16.1 | 已知技术风险（架构层面，不是 bug 层面）：每条 risk 有：描述 + 影响 + 缓解 / 回避方案 + owner + due date。 | list |
| Q16.2 | 开放问题（unresolved）：当前没决定的事，等什么条件才能决？阻塞谁？ | list |

### G17 · Glossary（术语表）

> 来源：arc42 §12

| ID | 问题 | 类型 |
|---|---|---|
| Q17.1 | 模块引入的领域 / 技术术语（如 "interaction_id" "turn" "session" "feature set"），定义 + 与其他模块同名概念的辨析。 | list (term → definition) |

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
| OS.2 | 信号处理 + main loop：SIGINT / SIGTERM 怎样退出？lifecycle node 在哪一阶段就绪？ | narrative |
| OS.3 | 健康检查端点：HTTP / zenoh action / parameter exposing 哪种？ | categorical |
| OS.4 | 是否注册到 lifecycle 节点 / discovery？ | categorical |
| OS.5 | 部署单元：1 binary 1 process？还是多进程协同？ | categorical |

---

## 5. 模块类型 Overlay 题（按需叠加，可选）

只有当模块**确实是这个类型**才叠加。例如内部 lib 不需要 L-public-api。

### L-public-api · 对外稳定 API

| ID | 问题 | 类型 |
|---|---|---|
| LA.1 | 版本号策略（SemVer / CalVer / 内部代号）。 | categorical |
| LA.2 | 兼容性矩阵：哪些 client 版本与哪些 server 版本可互操作？ | list |
| LA.3 | Deprecation 政策：声明 → 警告 → 删除的时间窗。 | narrative |
| LA.4 | breaking change 的 migration tool / migration guide。 | link |

### L-data-store · 数据持久化型

| ID | 问题 | 类型 |
|---|---|---|
| LD.1 | 一致性模型（strong / eventual / causal / RYW）。 | categorical |
| LD.2 | 复制 / 副本数 / 写入 quorum。 | quantitative |
| LD.3 | 备份频率 + 恢复演练频率 + 恢复时间。 | quantitative |
| LD.4 | 数据生命周期 + 保留期 + 删除流程（含合规要求）。 | narrative |

### L-ui-surface · 用户界面

| ID | 问题 | 类型 |
|---|---|---|
| LU.1 | 可访问性（WCAG 等级、键盘可达、屏幕阅读器）。 | categorical |
| LU.2 | 国际化（i18n）：当前语言、加新语言流程。 | list |
| LU.3 | 设计系统 / token：依赖哪个？覆盖了哪些？ | list |
| LU.4 | 响应式断点：覆盖的屏幕尺寸 / 设备形态。 | list |

### L-edge / L-firmware · 边缘 / 固件

| ID | 问题 | 类型 |
|---|---|---|
| LE.1 | 目标硬件 + 资源配置（RAM / Flash / CPU 频率）。 | quantitative |
| LE.2 | OTA 升级流程 + 失败回滚机制。 | narrative |
| LE.3 | 功耗预算（mW 稳态 / 峰值）。 | quantitative |
| LE.4 | 硬件故障检测（看门狗、传感器漂移、自检）。 | list |

---

## 6. Answer Matrix（答案矩阵）

文档末尾挂一个固定结构的 answer matrix，由 `ova check` 解析校验。

### 6.1 markdown 表格格式（推荐）

```markdown
## Answer matrix

> Schema: question-set-v1
> Module type: service · core / domain / service / firmware (one of)
> Module overlays: O-service, L-public-api

| Q | 答 | 落点 / 理由 |
|---|---|---|
| Q1.1 | ✅ | §0 一句话定位 |
| Q1.2 | ✅ | §1.3 不做什么 |
| Q5.1 | ✅ | §3.1 跨模块全景图（5 进程） |
| Q5.4 | ✅ | §3 调度（async tokio + 1 OS supervisor thread） |
| Q8.3 | ⚠️ TODO | M2 阶段补 SLO，当前只有 SLI |
| Q8.7 | ✅ | §6.3 资源预算 |
| Q10.6 | N/A | 内部 trusted-boundary 模块，威胁建模见根级 governance.md |
| Q13.1 | N/A | 边缘嵌入式模块，板载资源占比见 §7 |
| OC.4 | ✅ | §4.5 deterministic 输出（仅 SIMD 路径有微差） |
| LA.2 | ⚠️ TODO | 等 v1.0 GA 后建立兼容矩阵 |
```

- ✅：题目被回答，**落点必须指向具体 section anchor**
- ⚠️ TODO：题目暂未答，**必须给出 ETA / 阻塞原因**
- N/A：题目不适用，**必须给出理由**
- ❌（lint failure）：未在 matrix 中出现 = doc 不合格

### 6.2 lint 校验规则

`ova check` 应该：
1. 解析末尾 `## Answer matrix` 表格 + 它前面的 `> Schema:` 头
2. 校验 schema 与 ova skill 期望的版本一致
3. 校验通用基线题 G1-G17 全部出现
4. 校验声明的层级 overlay 题（O-core / O-domain / O-service）全部出现
5. 校验声明的类型 overlay 题（L-public-api 等）全部出现
6. 校验 ✅ 的落点 anchor 真实存在于本文（用 markdown anchor slug 规则）
7. 校验 ⚠️ TODO 有非空 ETA / reason
8. 校验 N/A 有非空 reason

---

## 7. 与 SKILL.md 的整合（仍待定 PR 路线）

**路线甲 · 替换 seven-sections**（推荐）
- 删 SKILL.md "Seven sections per module" 节
- 加 "Single-doc with answer matrix" 节，引用本题目集
- 风险：破坏 ova 现有用户的 doc 结构。但早期用户基数小、该结构刚落地，迁移面有限。

**路线乙 · 并存模式**
- 保留 seven-sections 作为 `--mode classic`
- 加 `--mode narrative-with-matrix` 作为新默认
- 老 repo 升级走 mode 切换

倾向**甲**：双轨制让 skill 自身复杂度上升，而"题目集 + 自由叙事"是更对的抽象，应该单点 commit。

---

## 8. 验证路径（dogfood）

1. **手工写一份样本 doc**：用题目集写合成的 `sample-robot/services/configuration`（小型服务模块，两个协作角色），确认题目集真的能驱动出一份高质量叙事 doc。
2. **改 SKILL.md**：把 seven-sections 替换成本题目集 + matrix lint。
3. **改 ova `check` 子命令**：解析 answer matrix。
4. **批量重生成匿名 pilot corpus**：按 `sample-robot/arch/index.yaml` 顺序逐个重做代表性模块。
5. **dogfood ova 自己**：ova 仓本来也是 four-section 风格，重做。

---

## 9. 待讨论

- **题目 ID 稳定性**：永远只追加，废弃用 deprecated 标记。已在 §1 原则中定。
- **量化答案口径统一**：延迟单位（ms vs μs）、内存单位（MB vs MiB）—— 倾向**不强制**，但 lint 警告数字字面量没带单位。
- **跨模块题**（端到端流跨 ≥3 个模块）：v1 不收，先在专题文档（如 `sample-client/interaction_flow.md`）单独写。v2 评估是否要单独的"flow doc 题目集"。
- **answer matrix 是 markdown 表还是 yaml frontmatter**：当前选 markdown 表（§6.1），原因：人读 + 机器读都行，且与正文 anchor 联动直观。yaml frontmatter 留给 v2 lint 加严时考虑。
- **多模块 ADR 该挂哪儿**：跨模块决策（如 v0 simple/composite 改 v1 Any-based）建议挂在 repo 级 `arch/decisions/ADR-NNNN.md`，模块 doc 通过链接引用。v1 题目集允许 Q3.3 是链接。
- **质量优先级排序的强度**：Q8.1 要求 Top 3 排序，但项目早期可能模糊。允许"暂未排序"+ ETA，但禁止永远不排——Q8.1 不排序的模块只能在 N/A 中给"原型阶段，目标客户未定"这类极少数理由。

---

## 10. v0 → v1 改动总结

新增大类（v0 没有的）：
- G2 Constraints（arc42）
- G3 Decisions / ADRs（arc42 + ADR culture）
- G8 Quality Goals & SLOs（arc42 + ISO 25010 + SRE，把 v0 的 G6 Performance 升级为完整的质量 + SLO 框架）
- G10 Security & Privacy（AWS + Mark Richards 横切）
- G12 Operability（AWS + arc42 §7）
- G13 Cost（AWS）
- G16 Risks & Open Issues（arc42 §11）
- G17 Glossary（arc42 §12）

加强已有大类：
- G7 Failure & Resilience：补 circuit breaker / bulkhead / DLQ / chaos / DR 维度
- G14 Build/Test/Compatibility：补 API 版本兼容、portability
- G15 Evolution：与 G16 拆开

新增 overlay 维度：
- L-public-api / L-data-store / L-ui-surface / L-edge—firmware 四个**模块类型** overlay（按需启用）

题目总数：
- 通用基线：v0 ~40 → v1 ~60
- 层级 overlay：v0 15 → v1 15（不变）
- 类型 overlay：v0 0 → v1 16（按需用）
- 总量上限：单个模块若叠加全部 overlay ≈ 90 题，常态 ≈ 65-75 题
