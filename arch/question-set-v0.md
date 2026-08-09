# Question Set v0 · 架构文档验收题目集

> Status: Draft — 用于讨论 ova skill 改造方向
> Purpose: 把 ova 的产出标准从"七节式 template"改成"题目集 acceptance test"
> Scope: 单仓单模块层面；跨仓 / 跨域协调题在后续版本扩展

---

## 1. 背景与动机

当前 ova SKILL.md 强制 *seven sections per module*（intent / structure / semantics / runtime / physical / evolution / governance），导致：

- 一个有内在逻辑联系的模块被切成 4-7 份 md，**读者无法连贯阅读**
- "section 写到这里就够了"很难判断——填够字段就交差，**没有内容深度门**
- 同一信息在多个 section 重复（结构话题在 structure.md 也在 physical.md 也在 runtime.md），**冗余 + 漂移**

**主张**：架构文档的合格标准不是"按 template 填够字段"，而是"能否答得了一组关键问题"。doc 的载体形式（一份 README / 一份 README + 几个 spec / 七联）应由内容自然决定，**不由 skill 模板强制**。

`sample-client/arch/` 是合成反例：每个 area 一份叙事 README，按"设计公理 → 外部边界 → 内部结构 → 运行时拓扑 → 契约 → 典型流程 → MVP 演进"组织；只有真正独立的 spec（如 UI 的三份子规格）才拆文件。读起来连贯，且这些 README 已经天然回答了下面绝大多数题目。

---

## 2. 题目集设计原则

1. **题目是 acceptance test，不是 template field**——doc 形式自由，但每题都必须有落点。
2. **"不适用 / 暂未定 / 等 MVP-N"也是答**——但必须 *显式* 写在文档里，空白等于不合格。
3. **题目分层**：通用基线（每模块必答） + 层级 overlay（core / domains / services 各加几题）。
4. **答案类型不一致**：定性（categorical）/ 定量（quantitative）/ 叙事（narrative）/ 清单（list）四种，skill lint 要按类型校验。
5. **题目稳定 > 题目全**：v0 控制在 ~50 题以内；可拓展但不要碎片化。

---

## 3. 通用基线题目（universal baseline）

九大类，每模块必答。

### G1 · Identity & Scope（身份与边界）

| ID | 问题 | 类型 |
|---|---|---|
| Q1.1 | 这个模块解决什么问题？一句话定位是什么？ | narrative |
| Q1.2 | **不做**什么？哪些相邻能力被显式排除在外？非目标指向哪里？ | list |
| Q1.3 | 它 own 哪些 IDL / proto / 公共类型？ | list |
| Q1.4 | 它 consume 哪些外部 IDL / proto？依赖哪些上游模块？ | list |
| Q1.5 | 谁是 owner team / on-call？ | categorical |

### G2 · Structure（静态分解）

| ID | 问题 | 类型 |
|---|---|---|
| Q2.1 | 由哪些子模块 / 文件 / 包组成？层级 ≤ 3 的拓扑图（mermaid / ascii）。 | narrative + diagram |
| Q2.2 | 在 `core/` `domains/` `services/` 哪一层？为什么是这一层？ | categorical + narrative |
| Q2.3 | Bazel / Cargo / Python target 名 + 落盘路径表。 | list (table) |
| Q2.4 | 平台 select() 矩阵（如有）：哪些代码只在某平台启用？ | list |

### G3 · Runtime Topology（运行时拓扑：进程 + 线程 + 调度）

| ID | 问题 | 类型 |
|---|---|---|
| Q3.1 | **几个进程**？每个进程的角色名 + 是否独立 binary？ | quantitative + list |
| Q3.2 | 为什么这样拆 / 不拆进程？拆的成本与收益是什么？ | narrative |
| Q3.3 | 每个进程**几个线程 / async task**？分别管什么？ | quantitative + list |
| Q3.4 | 调度模型：OS thread / async runtime（tokio / smol / 自研） / actor / event loop？ | categorical |
| Q3.5 | 启动顺序：进程间 + 进程内 init 阶段的依赖。 | narrative |
| Q3.6 | 关闭顺序：graceful shutdown vs hard kill 的边界。 | narrative |

### G4 · Communication（跨进程 + 进程内通信）

| ID | 问题 | 类型 |
|---|---|---|
| Q4.1 | 跨进程 transport：zenoh / gRPC / shm / unix socket / pipe？每条边一行。 | list (table) |
| Q4.2 | RPC 模式：unary / server-streaming / bidi / pub-sub / fire-and-forget？ | categorical per edge |
| Q4.3 | 序列化：protobuf / flatbuffers / nanopb / 裸字节？ | categorical per edge |
| Q4.4 | 进程内通信：channel（mpsc / spmc / broadcast）/ lock + shared mem / actor mailbox / 直接调用？ | categorical |
| Q4.5 | 队列容量 + 满时策略（block / drop-oldest / drop-newest / panic）？ | quantitative + categorical |
| Q4.6 | 背压机制：上游怎么感知下游慢了？ | narrative |

### G5 · State & Persistence（状态与持久化）

| ID | 问题 | 类型 |
|---|---|---|
| Q5.1 | 哪些组件是 stateful 的？状态在内存 / 磁盘 / 远端哪一处？ | list |
| Q5.2 | 持久化策略：write-through / write-back / checkpoint / 不持久？ | categorical |
| Q5.3 | 重启后状态如何恢复？是否会丢数据？丢什么不丢什么？ | narrative |
| Q5.4 | 多写者一致性：OCC / 锁 / 主从 / 单写者？ | categorical |

### G6 · Performance Budget（性能预算）

| ID | 问题 | 类型 |
|---|---|---|
| Q6.1 | 端到端**延迟**目标：p50 / p99 / max。在哪条路径上量？ | quantitative |
| Q6.2 | 吞吐目标：消息/秒、帧/秒、QPS。 | quantitative |
| Q6.3 | **内存上限**：进程 RSS / 关键缓冲区。超了怎样？ | quantitative + categorical |
| Q6.4 | CPU 预算：稳态 % / 峰值 %。 | quantitative |
| Q6.5 | 关键路径（hot path）是哪条？测量在哪个测试 / 监控里？ | narrative |

### G7 · Failure Model（失败模型与恢复）

| ID | 问题 | 类型 |
|---|---|---|
| Q7.1 | 失败半径：本模块某进程 crash 影响哪些上下游？ | narrative |
| Q7.2 | restart 策略：自动 / 看门狗 / supervisord / 手动？指数退避？最大重试？ | categorical + quantitative |
| Q7.3 | 雪崩防护：retry / backoff / circuit breaker / rate limit？ | categorical |
| Q7.4 | 异常向上 propagate 的边界：哪些错误就地处理，哪些向调用方汇报，哪些向运维汇报？ | narrative |

### G8 · Configuration & Observability（配置面 + 可观测）

| ID | 问题 | 类型 |
|---|---|---|
| Q8.1 | 配置来源：YAML / parameter_runtime / env / cmdline。优先级。 | categorical + narrative |
| Q8.2 | 启动时定 vs 运行时可改：哪些字段可热更新？通知机制是什么？ | list |
| Q8.3 | log：哪些事件被记？level 矩阵。 | list |
| Q8.4 | metric：counter / gauge / histogram。命名规范。 | list |
| Q8.5 | trace：哪些 span 被打？关键 trace key。 | list |
| Q8.6 | 健康检查 / 报警端点（如有）。 | categorical |

### G9 · Build, Test & Evolution（构建、测试、演进）

| ID | 问题 | 类型 |
|---|---|---|
| Q9.1 | 构建命令：本模块单独构建怎么跑？ | list |
| Q9.2 | 测试矩阵：单元 / 集成 / smoke / e2e 各跑哪些 target？CI 必跑哪条？ | list |
| Q9.3 | 部署 artifact 形态：binary / shared lib / container / firmware blob？ | categorical |
| Q9.4 | MVP 阶段（M0 / M1 / ...）每段交付什么？当前在哪一阶段？ | list |
| Q9.5 | 已知 tech debt / 退役方向（legacy_python 之类）？ | list |
| Q9.6 | breaking change 的兼容策略：版本字段 / proto 兼容 / 迁移工具？ | narrative |

---

## 4. 层级 Overlay 题目

按模块所属层级，在通用题目之上叠加：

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

## 5. 答案矩阵格式

文档末尾挂一个固定结构的 answer matrix（自动生成 / 自动校验）：

```markdown
## Answer matrix

| Q | 答 | 落点 |
|---|---|---|
| Q1.1 | ✅ | §0 一句话定位 |
| Q1.2 | ✅ | §1 设计公理 + §1.3 |
| Q3.1 | ✅ | §3.1 跨模块全景图（5 进程） |
| Q3.4 | ✅ | §3 调度（async tokio + 1 OS supervisor thread） |
| Q6.1 | ⚠️ TODO | M2 阶段补 |
| Q6.3 | N/A | 进程级目标，本模块不暴露 RSS 上限 |
| OD.4 | ✅ | §6.2 sync_coordinator 单写并发=1 |
```

- ✅：题目被回答，**落点必须指向具体 section**（用 anchor）
- ⚠️ TODO：题目暂未答，**必须给出 ETA / 阻塞原因**
- N/A：题目不适用，**必须给出理由**
- ❌（lint failure）：未在 matrix 中出现 = doc 不合格

skill 改造后，`ova check` 应该：
1. 解析 doc 末尾的 answer matrix
2. 校验每个 Q 都有一行
3. 校验 ✅ 的落点 anchor 真实存在
4. 校验题目 ID 与本文一致（防止题目集 drift）

---

## 6. 与 SKILL.md 的整合（待定）

两个 PR 路线：

**路线甲 · 替换 seven-sections**
- 删 SKILL.md "Seven sections per module" 节
- 加 "Single-doc with answer matrix" 节，引用本题目集
- 风险：破坏 ova 现有用户的 doc 结构（但 ova 还很新，PR #16 才合一周）

**路线乙 · 并存模式**
- 保留 seven-sections 作为 `--mode classic`
- 加 `--mode narrative-with-matrix` 作为新默认
- 老 repo 升级走 mode 切换

我倾向**路线甲**，理由：
- ova 早期用户基数小（一个匿名 pilot repo + ova 自己），迁移面有限
- 双轨制会让 skill 自己变重
- "题目集 + 自由叙事"是更对的抽象，应该单点 commit

---

## 7. 验证路径

dogfood 顺序：

1. 用本题目集**手工**写一份合成的 `sample-robot/services/configuration` README，确认题目集真的能驱动出一份高质量叙事 doc。
2. 改 SKILL.md 把 seven-sections 替换成本题目集 + matrix lint。
3. 改 ova 的 `ova check` 解析 answer matrix。
4. 在匿名 pilot corpus 中按 `sample-robot/arch/index.yaml` 批量重生成一组代表性模块。
5. 在 ova 自己的 arch/ 上 dogfood（ova 仓本来也是 four-section 风格，正好可以重做）。

---

## 8. 待讨论 / 未定

- **题目 ID 稳定性**：如果未来加题，是否允许 ID 重排？建议永远只追加，不重排，废弃用 deprecated 标记。
- **题目集版本化**：v0 / v1 在 frontmatter 里写明，doc 末尾 matrix 也要带 schema_version。
- **跨模块题**（数据流跨 ≥3 个模块的端到端：哪个 spec doc 该 own 这条流？）—— v0 不收，先看 v0 落地后是否需要。
- **量化答案的口径统一**：延迟单位（ms vs μs）、内存单位（MB vs MiB）需不需要 skill 强制？
- **answer matrix 是 markdown 表还是 yaml frontmatter**？前者人读友好，后者机器读友好。当前倾向 markdown 表 + 用 ova 工具校验。
