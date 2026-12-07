# Co-RSI

[中文](README.zh.md) | [English](README.md)

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776AB.svg)](pyproject.toml)
[![openJiuwen](https://img.shields.io/badge/openJiuwen-JiuwenAgentOS-0F7B5C.svg)](https://www.openjiuwen.com/)

**Co-RSI（Collaborative Recursive Self-Improvement）** 是 openJiuwen 开源、面向 JiuwenAgentOS 与通用 AI 系统的协同递归自演进引擎。它面向工作产物（Artifact）、执行框架（Harness）与模型（Model）的持续演进与跨层协同，在统一的运行环境、评测标准与成本约束下改进 AI 系统，使其运行更快、成本更低、任务更准、经验更足，并支持对不同自演进算法进行公平比较。

[Co-RSI 引擎架构](#co-rsi-引擎架构) · [核心特性](#核心特性) · [安装](#安装) · [快速上手](#快速上手) · [WorkSwarm 界面](#workswarm-上手)

---

## Co-RSI 引擎架构

Co-RSI 面向工作产物（Artifact）、执行框架（Harness）与模型（Model）三类演进对象，遵循「可分可合」的设计理念：既支持按需单独优化某一类对象（如单独迭代代码、算子与文档，或定向调优提示词、技能与工作流），也支持在统一的版本谱系与评测基准下将多个层次衔接起来，通过交替冻结、轮流演进实现跨层协同。

围绕这一理念，Co-RSI 的顶层架构划分为**演进协作层、演进引擎层、公共能力层与平台适配层**四层职责。本仓库将这一设计落地为可运行的工程体系：由**可编程演进编排器（Orchestrator）**承接演进协作层，驱动 Auto-Evolve（产物）、Auto-Harness（框架）与 Continual Learning（模型）三类演进过程；由下沉的**受管公共底座**提供服务化公共能力；通过 `Target`、`Benchmark`、`Worker` 等标准契约完成平台适配。

![Co-RSI 协同自演进架构全景](docs/zh/images/architecture/architecture-overview.svg)

在工程实现上，架构图包含以下三个主要部分：

- **可编程编排器（Orchestrator）**：将搜索流程与具体阶段策略解耦。在单层级内，支持按任务需求裁剪步骤、加入连续编辑内循环、多分支并行与演化树搜索、多模块轮换与前置预筛；在跨层级演进中，支持交替冻结非目标层并切换修改边界，按固定周期、指标条件或动态路由衔接产物、框架与模型的演进过程。
- **受管公共底座（Substrate）**：采用「策略归算子、调度归内核、机制归底座」的分工，跨任务统一提供版本快照与完整谱系、轨迹与数据管理、文件差异越权校验、隔离容器运行与模型凭据网关、阶段级持久化恢复以及用量统计。
- **生态适配与声明式装配**：通过 `Target`、`Benchmark`、`Worker`（及面向模型演进的 `Trainer`）标准契约接入外部框架、评测基准与执行后端，并配合声明式配方（Recipe）、修改边界（Scope）与 6 类可插拔算子完成实验装配与复现。

[了解 Co-RSI 引擎架构](docs/zh/explanation/architecture.md)

---

## 核心特性

- **单点独立演进与跨层协同**：可单独优化代码、算子、文档等工作产物，或调优提示词、技能、工具与工作流等 Harness 资源，也可在统一版本谱系下交替演进多个层次。
- **可扩展算法库与公平对比**：内置 `GEPA`、`ACE`、`AHE`、`OPRO`、`RRSI` 等算法及多种通用编排器；替换编排或算子无需改动底座，便于在相同任务、数据切分与预算下对比算法效果。
- **隔离验证与成本拆分**：在无密钥沙箱与模型代理网关下运行候选，按修改边界（Scope）核验文件改动，结合 Train / Validation / Test 隔离评测与准入门禁降低评测泄漏和已有能力退化风险，并分开计量线上推理（Target）与演进过程（Worker）的 Token 开销。
- **阶段级断点续跑与轮间调整**：单轮内每个算子阶段完成后自动落盘 Checkpoint，中断后可通过 `--resume` 复用已完成结果继续执行；长周期运行中支持通过 `corsi hotfix` 调整下一轮算子、Worker 与资源上限。
- **WorkSwarm 可视化工作台（RSI Lab）**：提供桌面端插件，支持可视化配置修改边界与配方、实时追踪容器化进度、通过 `adopt` 无损接管后台任务，以及在核验初始快照、评测集、评分协议与模型一致的前提下开展基线与演进结果对比。

---

## 安装

推荐从源码安装，CLI 和 WorkSwarm 共用这份 Co-RSI 项目。

准备 Git、uv、Python 3.11–3.13 和运行中的 Docker（Windows 上使用 PowerShell）：

```sh
git clone --branch develop https://gitcode.com/openJiuwen/co-rsi.git co-rsi
cd co-rsi
uv sync --locked
```

环境检查与配置预览见[安装指南](docs/zh/how-to/install.md)。

---

## 快速上手

以下示例使用 SearchQA 问答任务演进 LiteAgent 的 Harness。你可以从 CLI 或 WorkSwarm 启动同一份配方，查看每轮候选改了什么、是否通过准入，以及最终选中版本的 Test 成绩。

| 操作方式 | 入口 |
| :--- | :--- |
| 在终端运行 | [CLI 上手](#cli-上手) |
| 在页面操作 | [WorkSwarm 上手](#workswarm-上手) |

### CLI 上手

**1. 配置模型。** 在仓库根目录创建 `.env`，填写容器可访问的模型服务地址和模型名（答题与修改可使用同一模型）：

```dotenv
OPENAI_BASE_URL=<model-service-url>
OPENAI_API_KEY=<api-key>
MODEL_NAME=<target-model>
WORKER_MODEL_NAME=<worker-model>
```

**2. 启动演进。** 从仓库根目录执行（支持 `--resume` 断点续跑）：

```sh
uv run corsi run --config builtin:searchqa/searchqa.yaml --output ./runs/searchqa-evolution --audit-final
```

**3. 跟踪进度。** 在终端查看准备、演进阶段和评测进度。运行结束后，打开 `runs/searchqa-evolution/README.md`，查看最终 Test 评分、选中版本和尝试结论；沿报告链接打开 `changes.md` 查看实际修改。

### WorkSwarm 上手

**1. 安装插件并连接项目。** [下载安装 WorkSwarm](https://www.openjiuwen.com/workswarm)，然后从 Co-RSI 仓库根目录执行：

```sh
uv run python plugins/rsi-lab/deploy.py
```

启动或重启 WorkSwarm，打开侧栏的 **Co-RSI**，填写本仓库根目录的绝对路径并点击「连接」。命名实例的安装位置见[插件安装说明](plugins/rsi-lab/README.md#安装和连接)。首次运行前，按[运行环境说明](docs/zh/how-to/run-in-workswarm.md#打开-co-rsi-并确认连接)准备镜像。

**2. 选择模板。** 在「新建实验」选择 **searchqa → Harness → LiteAgent**，任务模板选择 `examples/searchqa_harness/searchqa.yaml`，方法模板选择「沿用任务模板 / 手动配置」。核对表单中的 Train/Validation/Test 题量和「最大尝试」后再运行；如需与 CLI 示例使用相同题量，填写 `32/16/32`。

**3. 启动运行。** 在「API 与模型」填写并保存模型连接设置，将实验名设为 `searchqa-evolution`，并将「最大尝试」设为正整数（`0` 表示只评测初始版本）。勾选「确认调用真实模型」，点击「生成并运行」。

**4. 跟踪进度。** 在「实验记录」打开本次运行，查看状态、阶段和调用进度。运行结束后查看 **TEST**、选中版本和「尝试」。

---

## 运行结束后查看结果

CLI 从运行目录的 `README.md` 读取报告；WorkSwarm 从「实验记录」打开详情。先看最终 Test 评分，再查看选中版本和尝试结论，最后打开 `changes.md` 核对实际修改。

下面是一条结果记录的阅读示意：

| 报告内容 | 示例 | 含义 |
| :--- | :--- | :--- |
| 尝试 1 | 修改 `prompts/system.md`，候选被采用 | 本次修改通过了准入判断 |
| 选中版本 | 尝试 1 的候选 | 最终 Test 评测这个版本 |
| 最终 Test | 完成 32/32 题，Hard 50% | 32 题均完成评分，其中 16 题严格匹配 |
| 实际修改 | `changes.md` 中的文件差异 | 查看候选具体改了什么 |

若尝试结论为拒绝，沿「选中版本」确认本次最终采用的版本，再读取它的 Test 成绩。

![演进详情中的选中版本和 Test](docs/zh/images/workswarm/workswarm-result.png)

[完整 WorkSwarm 操作指南](docs/zh/how-to/run-in-workswarm.md)介绍进度跟踪、结果比较与恢复。

---

## 下一步

- [开发 Co-RSI](docs/zh/how-to/develop-corsi.md)：新增算法、Benchmark 和 Harness。
- [完整 SearchQA 实验](examples/searchqa_harness/README.md)：运行基线并比较演进结果。
- [使用自己的问答数据](docs/zh/tutorial/01-first-evolution.md#使用自己的问答数据)。
- [其他案例](examples/README.md)与[全部文档](docs/README.zh.md)。

## 相关链接

- [openJiuwen 官网](https://www.openjiuwen.com/)
- [WorkSwarm 官网与下载](https://www.openjiuwen.com/workswarm)
- openJiuwen 开源仓库：[GitCode](https://gitcode.com/openJiuwen) · [GitHub](https://github.com/openJiuwen-ai)
- Co-RSI 开源代码仓：[GitCode](https://gitcode.com/openJiuwen/co-rsi) · [GitHub](https://github.com/openJiuwen-ai/co-rsi)

## 许可证

Co-RSI 自有代码采用 [Apache License 2.0](LICENSE)。随仓分发的第三方材料及其许可见[第三方声明](Third_Party_Open_Source_Software_Notice.txt)。

本产品仅作为流程编排工具，不包含 AI 模型能力；用户在连接 AI 模型用于特定业务场景时，需自行承担欧盟 AI 法案等相关合规义务。
