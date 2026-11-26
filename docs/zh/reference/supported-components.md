# 正式支持清单

先选负责执行的 Harness，再选任务与评分协议，最后从官方案例或现有研究配置开始。通过 pip 安装 wheel 后，可以使用 CLI、已注册的 Harness 和 Benchmark 及其运行资源，并展开内置 SearchQA 示例及后端冒烟配置。完整案例、研究配置和 WorkSwarm 插件随源码提供。 [安装 CO-RSI](../how-to/install.md)

题库在准备阶段按固定来源和摘要校验，可联网取得或预先准备缓存。模型服务、额外环境和硬件按所选项准备。下面的发布验证说明实际执行过哪些操作。

## 可用的 Harness

Target 使用候选答题，Worker 分析反馈或编辑候选。先按所需角色选择 Harness，再准备运行环境和模型服务。

| Harness | 运行环境 | 模型服务与额外资源 |
| --- | --- | --- |
| MiniAgent（`miniagent`） | Linux 或 macOS，Python 3.11–3.13 | 通过 agent-core Model 使用 OpenAI 兼容服务。隔离评测另需 Docker 和 Broker。候选 Skill 使用 `skills/<name>/SKILL.md`，正文由模型按需读取。 |
| JiuwenSwarm（`jiuwenswarm`） | 后端为 Linux x86_64、Python 3.12。可用独立环境或专用容器。 | 需准备独立的 JiuwenSwarm 后端和对应模型服务。隔离评测使用 Docker 和 Broker。 |
| JiuwenSwarm 源码（`jiuwenswarm-source`） | 显式准备固定 Swarm 源码及依赖，Python 3.12/Linux x86_64。 | Target 专用；Broker 校验并只读挂载候选产物。已用真实运行时、本地模型替身验证源码 A/B/A。参见[源码准备](../how-to/install.md#jiuwenswarm-源码与-worker)。 |
| 官方 Codex（`codex`） | 使用 `corsi[codex]` 安装官方 Python SDK 与预编译运行时。固定内核 Target 与通用 Worker 使用 Linux Task 镜像。 | 需要 Broker 和支持流式 Responses API 的模型服务。候选可修改外围资源，包括 `AGENTS.md`、Skill 和本地插件。 |
| Codex 内核源码（`codex-source`） | 显式准备官方源码与 Rust 构建环境。Task 镜像与构建容器使用同一 Linux 架构。 | Broker 使用只读挂载的候选产物和流式 Responses 服务。[源码实验](../how-to/install.md#codex-内核源码实验) |
| DeepSeek Harness RC（`dsh`） | 官方 `0.2.2-rc.2`，`corsi[dsh]` 提供同版 SDK 和预编译运行时。 | 通用 Worker 与固定内核 Target 使用受管 Messages 网关。固定 Target 的候选包含 `AGENTS.md` 和本地 Cordis 插件。 |
| DSH 内核源码（`dsh-source`） | 显式准备同一 RC 的固定源码提交和独立 Node 构建容器。 | 评估指定事件分派文件的源码快照。Broker 只读挂载核验产物。[配置入口](../how-to/install.md#dsh-内核源码实验) |
| Pi Coding Agent（`pi`） | 官方 npm `@earendil-works/pi-coding-agent@1.6.0` 和固定 Node 运行时。 | 通用 Worker 与固定内核 Target 使用可信 Chat Completions 网关。固定 Target 从快照加载 `AGENTS.md` 和本地扩展。 |
| Pi 内核源码（`pi-source`） | 显式准备同一稳定版的固定源码提交和独立 Node 构建容器。 | 评估内核事件循环的源码快照和编译产物。[配置入口](../how-to/install.md#pi-内核源码实验) |
| Claude Code（`claude`） | `corsi[claude]` 固定官方 Agent SDK `0.2.189` 及其 CLI `2.1.332`。 | 通用 Worker 与固定内核 Target 使用 Broker 的 Anthropic Messages 路由。固定 Target 支持本地插件 Skill。闭源内核的源码准备在入口拒绝。[配置入口](../../../examples/hello_world/README.md#选择运行时) |

运行 `corsi agent check --help` 查看后端及检查选项。输出 `ready: true` 表示本地检查通过。JiuwenSwarm 使用独立环境时，先查 `corsi agent setup --help`，然后用 `corsi agent check --backend jiuwenswarm --environment DIR` 检查实际目录。四个官方后端的容器执行入口见 [Hello World 自检](../../../examples/hello_world/README.md)。

### 官方后端角色矩阵

| 后端 | 通用 Worker | 固定内核 Target | 内核源码 Target |
| --- | --- | --- | --- |
| Codex | `codex` | `codex` | `codex-source` |
| DeepSeek Harness RC | `dsh` | `dsh` | `dsh-source` |
| Pi Coding Agent | `pi` | `pi` | `pi-source` |
| Claude Code | `claude` | `claude` | 闭源，准备阶段拒绝 |
| JiuwenSwarm | `jiuwenswarm`（新配方默认 Broker；`execution: process` 保留原进程方式） | `jiuwenswarm` | `jiuwenswarm-source` |

插件及 Skill 属于固定内核 Target 的外围资源。源码 Target 仅在显式准备时获取上游源码与构建环境。已有运行沿用冻结的发行、快照和产物。已退役的 Codex Python Core 运行由创建它的 CO-RSI 版本处理。

## 可用的 Benchmark

Benchmark 决定题目来源、任务准备和评分方式。选择后核对题库或缓存及依赖。输出目录会保存抽样成员和来源，用于复核评分条件。

| Benchmark | 评测内容 | 数据与额外依赖 | 使用入口 |
| --- | --- | --- | --- |
| Hello World（`hello_world`） | 去除首尾空白后严格匹配。 | 内置一道 Test 题。 | [四个官方运行时自检](../../../examples/hello_world/README.md) |
| SearchQA（`searchqa`） | SkillOpt Hard/F1（`skillopt_hard_f1`）或文本 EM/F1（`text_em_f1`）。 | `skillopt2000` 或用户提供的 JSONL。 | `builtin:searchqa/searchqa.yaml` 或用户配置。 |
| AIME（`aime`） | 数学题，按整数答案评分。 | 固定 AIME 题池或对应缓存。 | [研究数据配置](../../../experiments/harness-method-comparison/miniagent-aime-component.yaml)或用户配置。 |
| HotpotQA（`hotpotqa`） | 带上下文的多跳问答，答案 EM/F1（`hotpot_answer_em_f1`）。 | 用户提供的 HotpotQA JSONL。 | 用户配置。 |
| MuSiQue（`musique`） | MuSiQue-Ans，答案别名最大 EM/F1（`musique_answer_em_f1`）。 | 用户提供的 MuSiQue-Ans JSONL。 | 用户配置。 |
| Natural Questions（`nq`）、TriviaQA（`triviaqa`） | MRQA v2 格式的上下文问答，文本 EM/F1（`text_em_f1`）。 | 用户提供的 MRQA JSONL。 | 用户配置。 |

可先用 `corsi agent plan --config builtin:searchqa/searchqa.yaml` 核对内置配置中的 Harness、数据来源和评分协议。其他配置可用相同命令展开。各 Benchmark 按声明格式准备并评分。输入字段和旧运行的迁移方式见[使用自己的问答数据](usage/cli.md#使用自己的问答数据)。

## 官方案例与集成

案例提供可直接使用的组合。先确认手头的输入和期望结果，再按对应指南准备运行条件。

| 案例或集成 | 可以完成什么 | 运行条件 | 使用指南 |
| --- | --- | --- | --- |
| SearchQA Harness | 评测初始 Harness，演进后在相同 Test 条件下比较表现。 | MiniAgent、答题与演进模型、固定题库和 Docker 沙箱。 | [SearchQA 案例](../../../examples/searchqa_harness/README.md) |
| 论文修订 | 按冻结证据修订论文，获取编译结果、模型评审与选中版本。 | LaTeX 初稿及证据目录、TeX 容器、编辑模型和模型裁判。 | [论文修订](../../../examples/paper_refinement/README.md) |
| CANNBench 算子 | 给已有 Ascend C 工程评分，或演进源码工程并跟踪性能。 | 可提交的算子工程或案例种子。正式测量需 CANNBench 验证数据、Ascend 验证机和受支持的编译环境。通过 SSH 送评需 `cannbench` extra。本地可用模拟评分端检查流程。 | [CANNBench 算子](../../../examples/cannbench_operator/README.md) |
| WorkSwarm RSI Lab | 从模板生成配置，在页面启动或恢复运行并查阅结果。 | 可运行的 WorkSwarm 宿主、已安装的 RSI Lab、可访问的源码项目根、Docker 和所选案例的模型配置。 | [安装与连接](../../../plugins/rsi-lab/README.md) · [运行和读取结果](../how-to/run-in-workswarm.md) |

独立研究的配置、对照条件和结果解释从 [研究实验](../../../experiments/README.md) 查看。

四份标准方法配置随 wheel 提供，可合并到完整 Recipe。选择 GEPA、ACE、AHE 或 OPRO 后，按任务设置编辑范围与评测环境。 [方法配置与旧片段迁移](../how-to/write-operator.md#内置方法与自定义绑定)

## 发布验证覆盖

下表区分了 Git 检出中的历史验收记录和当前可以复跑的测试入口。模型或评分替身用于验证运行与交接流程。

| 能力 | 验收环境与观察结果 | 历史验收记录 | 复跑入口 |
| --- | --- | --- | --- |
| 安装后加载或恢复 | macOS 仓外安装 wheel，另在 Linux amd64 容器核对数据和归档。11 月 19 日验收时，两份内置 SearchQA 配置均可展开；当前共用[一份正式配方](../../../examples/searchqa_harness/searchqa.yaml)，固定题集可准备，已提交的运行可恢复。 | [发行物验收](../../../.agents/agent-docs/features/F_20261119_1959_release-closure.md#验证) · [归档验收](../../../.agents/agent-docs/features/F_20261119_1028_release-run-layout.md#验证结果) | [仓外安装测试](../../../tests/integration/packaging/test_agent_package.py) |
| SearchQA 的 CLI 与页面运行 | MiniAgent 通过 CLI 和实际 WorkSwarm 页面启动小规模演进，模型使用本地 HTTP 测试服务。两条路径得到一致的切分、选中版本和最终成绩。 | [页面与 CLI 验收](../../../.agents/agent-docs/features/F_20261119_1028_release-run-layout.md#验证结果) | [WorkSwarm 验证入口](../../../plugins/rsi-lab/README.md#验证入口) |
| 安装及运行 JiuwenSwarm | Linux x86_64、Python 3.12 使用固定源码缓存安装并检查环境，7 项原生测试通过。 | [后端安装与原生验证](../../../.agents/agent-docs/features/F_20261119_1028_release-run-layout.md#验证结果) | [原生后端测试](../../../tests/integration/harness/test_jiuwenswarm_native.py) |
| 隔离运行 Codex | 固定内核 Worker/Target 与源码候选，已验证原生运行时和本地模型替身。 | [固定内核](../../../.agents/agent-docs/features/F_20261125_1040_official-codex-harness.md) · [源码候选](../../../.agents/agent-docs/features/F_20261125_1223_codex-native-source-target.md) | [原生用例](../../../tests/integration/sandbox/test_codex_sdk_broker.py) |
| 隔离运行 DSH RC | Linux arm64 使用实际 SDK 和 Docker，模型使用本地替身。覆盖 Worker、固定和源码 Target。 | [DSH 验收](../../../.agents/agent-docs/features/F_20261125_1329_official_dsh_harness.md) | [原生用例](../../../tests/integration/sandbox/test_dsh_sdk_broker.py) |
| 隔离运行 Pi | Linux arm64 原生 CLI 和 Docker，模型使用本地替身。amd64 复验覆盖首次安装、Broker 启动及 CLI 版本。 | [Pi 验收](../../../.agents/agent-docs/features/F_20261125_1356_official_pi_harness.md) · [首次安装返修](../../../.agents/agent-docs/bugfix/corsi/B_20261125_1406_node_source_publication_recovery.md) | [原生用例](../../../tests/integration/sandbox/test_pi_cli_broker.py) |
| 隔离运行 Claude Code | Linux arm64 实际 SDK/CLI 与 Docker，模型使用本地替身。覆盖 Worker、固定 Target、Skill 和仓外评测恢复。 | [Claude Code 验收](../../../.agents/agent-docs/features/F_20261125_1424_official_claude_harness.md) | [原生用例](../../../tests/integration/sandbox/test_claude_sdk_broker.py) |
| 编译与评审论文 | CLI 与实际 WorkSwarm 页面用真实 TeX 镜像完成修订及 Test，评审模型使用本地 HTTP 测试服务。两条路径的选中版本和 L1 评分一致。 | [论文与页面验收](../../../.agents/agent-docs/features/F_20261119_1028_release-run-layout.md#验证结果) | [论文运行条件](../../../examples/paper_refinement/README.md#44-运行) |
| 提交 CANNBench 工程 | 本地用模拟评分端和验证器替身检查独立送评，以及 MiniAgent 诊断、WorkSwarm 实施和恢复。正式性能测量仍需 Ascend 验证机。 | [独立送评验收](../../../.agents/agent-docs/features/F_20261119_1618_first-open-source-release-layout.md#验证) · [案例验收](../../../.agents/agent-docs/features/F_20261119_1028_release-run-layout.md#验证结果) | [双阶段流程测试](../../../tests/integration/pipelines/test_cannbench_product.py) |


通用单体产物方法 `library/recipes/artifact_single.yaml` 已接入 RSI Lab 论文与 CANN 场景，原有专用算子继续可选。`task_function_gate` 接收任务配置的 module/name 函数并要求返回 Decision；论文的任务函数提供原 L1/L2 准入规则，评审模型、维度、盲评协议继续由论文 Benchmark 提供。

狼人杀六人 Harness 群体优化案例使用通用 artifact_group：Jiuwen、Mini、Codex 各两席，候选集合共享4路 rollout，支持连续玩家会话、隔离的优化 Worker、中间产物及严格胜率晋升。已完成一轮42局实网实验，2个候选晋升；仍有少量Jiuwen故障及用量统计缺失，详见[案例](../../../examples/werewolf_arena/README.md)。

通用批量函数 Select（`batch_function_selector`）支持配置可信选择函数，内置四权重优先级例子；保留 Agent 选择策略。通用 `tree_exploration` 编排提供 Select → Rollout → Diagnose → Optimize → Filter → Gate 的多父本并行探索，默认四个实现 Agent。归档演化树同时支持旧单线流程。 已提交的树探索轮末可通过通用 checkpoint 入口创建分支，续接完整父本池、候选谱系和可复用的评分。选择单个候选时从首轮启动新搜索。CANNBench 已提供显式可选适配与 RSI Lab 方法入口，前端可分别配置探索和测评并行数。验证包含模块/API/表单行为测试及真实 IRN 一轮运行；Transpose 正式实验已完成至少两轮探索，完整十轮实验仍在进行。参见[并行优化与演化树](../how-to/tree-exploration.md)。

