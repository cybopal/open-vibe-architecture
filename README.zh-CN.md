# Open Vibe Architecture（OVA）

Open Vibe Architecture（OVA）是一套面向 Coding Agent 深度参与开发的代码
仓库的 architecture-as-markdown 框架和 Python CLI。人和 Agent 负责写架构，
`ova` 负责让架构的结构、引用、状态和声明覆盖度可以被机器校验。

语言：[English](README.md) | [简体中文](README.zh-CN.md)

![Open Vibe Architecture：人审阅清晰的模块化架构，Agent 根据架构实现代码](docs/assets/ova-architecture-flow.png)

## 为什么需要它

架构文档常见两种失败：重要问题直到故障发生才被想起；或者代码演进后，
文档内部已经互相矛盾。OVA 只解决能够确定性解决的部分，不让模型替项目
捏造架构事实。

它提供：

- `arch/` 下的 Markdown 事实源。每个正式模块是一份连续的 `README.md`，
  包含声明块、叙事正文和 answer matrix。
- Python CLI：校验模块拓扑、链接、锚点、状态引用和 rubric 覆盖度；原子
  修改状态；跨文件移动模块并重写引用。
- 一套覆盖身份、约束、决策、运行时、通信、状态、性能、失败、安全、
  运维、兼容、演进与风险的 question-set rubric。
- Claude Code skill 和 PostEdit hook，把上述流程放进 Agent 的日常编辑循环。

OVA 不生成架构叙事。每条架构结论仍必须由人或 Coding Agent 根据真实代码
和项目决策写出。

## 当前状态与证据边界

OVA 是 pre-1.0 experimental alpha。CLI 已可用，但更大的“提升 Agent
生产力”命题仍是开放问题。

当前已经实现且可直接验证：

- 结构校验和 rubric 校验，并输出机器可执行的修复提示；
- 原子 YAML 状态写入和只向前的 schema migration；
- module、feature、todo、milestone 记账；
- 移动模块时重写跨文档引用；
- 自动化测试套件，并用本仓库自己的 `arch/` dogfood。

当前限制：

- `ova audit` 目前只检测四份仓库级 foundation 文档的漂移，尚不能检测
  任意代码变化是否应该触发某个模块 README 更新。
- PostEdit hook 只会在编辑触及 `arch/` 时检查，无法证明纯代码修改没有
  造成架构失真。
- 目前没有受控实验能够证明注入 OVA 文档会提升 Coding Agent 的任务成功率
  或 token 效率；这是研究问题，不是发布承诺。
- PyPI 发布流程已经准备，但包尚未正式发布，因此目前不支持
  `pip install ova`。

pre-1.0 变更策略见 [arch/evolution.md](arch/evolution.md#versioning)。

## 五分钟体验

克隆并安装开发版本：

```bash
git clone https://github.com/cybopal/open-vibe-architecture.git
cd open-vibe-architecture/ova
uv venv .venv
uv pip install -e .[dev]
cd ..
ova/.venv/bin/ova --help
```

运行仓库内置的结构校验演示：

```bash
ova/.venv/bin/ova check --arch-root ova/examples/structural-check-demo/arch
```

第一次应当以状态码 `1` 退出，并报告 `widget/README.md` 指向
`contracts.md` 的断链。修好后重跑：

```bash
printf '# Contracts\n' > ova/examples/structural-check-demo/arch/contracts.md
ova/.venv/bin/ova check --arch-root ova/examples/structural-check-demo/arch
```

第二次检查应以状态码 `0` 退出。这个示例只用于展示确定性检查器，不是模块
写作模板。体验结束后，还原这个故意损坏的 fixture：

```bash
rm ova/examples/structural-check-demo/arch/contracts.md
```

## 在真实仓库中接入

已有代码仓应从
[open-vibe-architecture skill 的 bootstrap 工作流](.claude/skills/open-vibe-architecture/SKILL.md)
开始。最重要的第一步是模块划分：模块应该对应能力和日常 PR scope，不能
机械映射源码的 layer 目录。

整体流程：

1. 读取仓库定位、manifest、贡献规则、CI 和源码树。
2. 在 `arch/` 下创建五份根文档：`overview.md`、`tech_stack.md`、
   `coding_standards.md`、`evolution.md`、`governance.md`。
3. 先对齐 capability-shaped module 列表。
4. 每个模块编写一份 `arch/<module>/README.md`，包含 §3.0 声明块、连续
   叙事正文和 question-set-v1.3 answer matrix。
5. 运行 `ova sync`，再运行 `ova check --rubric`。

旧的四文件模块形态（`intent.md`、`structure.md`、`semantics.md`、
`physical.md`）已经废弃，新模块不要再使用。

## 仓库结构

```text
.claude/
  skills/open-vibe-architecture/    Agent 决策树
  hooks/arch-check.sh               PostEdit 校验 hook

.public-surface-policy.toml         私有标识哈希策略
tools/check_public_surface.py       公开快照策略检查器

arch/
  overview.md                       仓库架构入口
  question-set-v1.3.md              写作与评分 rubric
  index.yaml                        ova 管理的模块索引
  <module>/README.md                声明 + 叙事 + answer matrix

ova/
  src/ova/                          CLI 实现
  tests/                            自动化测试
  examples/structural-check-demo/   故意损坏、可直接运行的演示
  pyproject.toml                    包元数据
```

## 文档

- [架构总览](arch/overview.md)
- [Question set v1.3](arch/question-set-v1.3.md)
- [OVA CLI 架构](arch/ova/README.md)
- [Rubric grader 架构](arch/ova/rubric/README.md)
- [贡献指南](CONTRIBUTING.md)
- [安全策略](SECURITY.md)

## 许可证

[Apache License 2.0](LICENSE)。

## 历史

本仓库以前包含名为 `fractal` 的 Python 包和 MCP 驱动的架构工作流。该实现
已在 milestone 0 重建中退役，原因保留在
[arch/milestone0.md](arch/milestone0.md)。当前产品是 `arch/` 工作流和
`ova` CLI。
