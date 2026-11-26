---
id: F_20261126_1638_miniagent-baseagent
title: MiniAgent 候选内核、Rail 与子 Agent 实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/agents/miniagent
- src/corsi/adapters/workers
- src/corsi/run
files:
- src/corsi/agents/miniagent/_execution.py
- src/corsi/agents/miniagent/_audit.py
- src/corsi/substrate/sandbox/miniagent_gateway.py
- src/corsi/agents/miniagent/sdk.py
- src/corsi/agents/miniagent/resources/runtime/agent.py
- src/corsi/agents/miniagent/resources/runtime/workspace.py
- src/corsi/agents/miniagent/resources/rails/skills.py
- src/corsi/agents/miniagent/resources/rails/subagents.py
- src/corsi/agents/miniagent/resources/tools/web.py
- library/operators/diagnose/cannbench.py
- library/operators/filter/resource_guard.py
designs:
- D-20261126-1638-miniagent-baseagent
---

# MiniAgent 候选内核、Rail 与子 Agent

本次在既有 v2 工作树上修改 SDK 入口、候选扩展与委派。公开 Target 仍从快照执行，Worker 仍以独立种子和 Scope 限定暂存区。当前资源和执行契约见 S_15。 [设计](../designs/active/D-20261126-1638-miniagent-baseagent/design.md) · [S_15](../specs/corsi/S_15_agent-components.md)

## 实施决策

- 宿主的 SDK 外壳按调用暂存完整候选并运行受管子进程。宿主和候选内核都使用真实 `BaseAgent`，模型与工具回合只在候选内核中推进。SDK `stream` 返回终态输出帧，保持一次任务一次执行。
- Rail 使用实际 SDK 的回调管理器、事件参数和工具消息。内核以受信的角色工具集合约束公布和执行。使用原有 agent-core `Model`、Responses 加密项回放及逐请求计量。
- 同步委派以父本轮公布的工具约束子 Agent，并保留父答复所需的一步。父子处于同一执行任务及网关下，使用独立消息与同一个轮次额度。轨迹以工具调用 ID 和委派 ID 关联，网关按任务独立计费。
- v3 使用新实现身份。已有 archive、配方和候选身份保持原值。旧格式需要迁移的资源给出路径和目标格式。进程测试固定进程 Worker，受限容器 Worker 用独立 Docker 用例验证。
- 发行文件保留 MiniAgent 的根来源声明。旧目录内的 `LICENSE`、`NOTICE`、`upstream.json` 已在 v2 工作树移除。根 Apache-2.0 文本与第三方声明随源码发布、wheel 和镜像分发。

## 来源与发行核对

基线的 `src/corsi/agents/miniagent/upstream.json` 固定上游 `4c7f6327fdec7ce09150a1b2958f8051a9653e4a` 和 19 个资源哈希。上游 tar 中空文件哈希直接匹配，其余 18 个文本以 CRLF 表示时匹配。当时目录内 NOTICE 另列出四个 profile 复制项。两份旧 Shell 资源与上游相同，`native_editor.py` 和 `model_proxy.py` 的历史差异是行折叠与括号等格式调整。 [固定上游](https://github.com/RUC-NLPIR/FlashRSI/tree/4c7f6327fdec7ce09150a1b2958f8051a9653e4a) · [Apache-2.0 §4](https://www.apache.org/licenses/LICENSE-2.0)

下表路径相对于 MiniAgent 目录。保留的 18 项在工作树、sdist、wheel、镜像构建树和镜像安装目录逐字节相同。退出的五项及旧 Skill 路径在五处均不存在。

| 历史路径 | 现行发行状态 | 与来源相关的残余 |
| --- | --- | --- |
| `resources/agent.yaml` | 原路径 | 沿用 Prompt 路径和配置结构 |
| `resources/components.yaml` | 原路径 | 资源分类和路径采用当前 Scope |
| `resources/prompts/extract.md` | 原路径 | 改写抽取说明，仍传入 focus 与原文 |
| `resources/prompts/system.md` | 原路径 | 改写系统说明 |
| `resources/runtime/agent.py` | 原路径 | v3 内核沿用 v2 工具回合及模型协议 |
| `resources/runtime/editor.py` | 原路径 | 受限编辑，仍有部分相同的文件写入及大小检查表达 |
| `resources/runtime/llm.py` | 原路径 | agent-core Model 传输与计量 |
| `resources/runtime/reader.py` | 原路径 | 保留抽取函数接口、部分导入和编排结构 |
| `resources/runtime/tools.py` | 原路径 | 改写服务调用与结果解析 |
| `resources/runtime/tool_result.py` | 原路径 | 保留结果类型名及字段用途 |
| `resources/runtime/trace.py` | 原路径 | 改写审计，增加父子关联 |
| `resources/runtime/web_config.py` | 退出 | 端点校验与配置由当前工具模块处理 |
| `resources/runtime/workspace.py` | 原路径 | 路径约束与资源装配保留，加载规则更新 |
| `resources/runtime/__init__.py` | 原路径 | 上游空文件已变为项目包说明 |
| `resources/skills/main.md` | 迁入 `resources/skills/main/SKILL.md` | 目录元数据及按需读取，已改写正文 |
| `resources/tools/read_skill.py` | 原路径 | 改由当前候选目录读取 |
| `resources/tools/shell.py` | 原路径 | 继续采用 CO-RSI 受管进程 |
| `resources/tool_descriptions/read_skill.json` | 原路径 | 保留工具参数名和 JSON Schema 结构 |
| `resources/tool_descriptions/shell.json` | 原路径 | 保留工具参数名和 JSON Schema 结构 |
| `profiles/benchmark_runtime/model_proxy.py` | 退出 | 模型访问由可信网关提供 |
| `profiles/benchmark_runtime/native_editor.py` | 退出 | 按本任务 Scope 装配当前编辑器 |
| `profiles/benchmark_runtime/shell.json` | 退出 | 由当前工具描述代替 |
| `profiles/benchmark_runtime/shell.py` | 退出 | 由当前受管 Shell 工具代替 |

固定的上游 tar 无 NOTICE 文件，旧子目录 NOTICE 是 CO-RSI 写的归属记录。现有文件虽均有字节变化，仍能追溯到同一历史资源，编辑器、正文抽取和工具定义尤其保留结构或表达。此次证据支持保留根声明，原目录重复的许可文本已由根许可覆盖。保留其他 FlashRSI 数据与算法引用，以及第三方声明。共享 `model_gateway.py` 继续随发行物供 Broker 等消费者使用，它和已退出的 `model_proxy.py` 分别核对。 [第三方声明](../../../Third_Party_Open_Source_Software_Notice.txt) · [镜像构建](../../../containers/agents/Dockerfile) · [包资源](../../../pyproject.toml)

## 验证


验证使用 Python 3.13.18、锁定的 `openjiuwen==0.1.20.post1` 和本地 HTTP 模型替身。Docker 使用 Linux Python 3.12.12。工作从 `cd637a26` 及未提交 v2 开始。验证期间共享分支进入版权头提交 `93131ec9`，影响正在运行的一个恢复测试，组件指纹检查拒绝替换。固定工作树重新执行后，目录 Skill 与 Rail 的变体均完成演进和恢复。

| 入口 | 实际结果 |
| --- | --- |
| `tests/agents/miniagent`、Target/Worker、配置与筛选回归 | 102 项通过、2 项 Windows 专用跳过。随后新增的子工具交集用例也已通过。覆盖 SDK 请求及终态输出、Responses 加密项、父子消息和用量、委派取消及审计。 |
| `test_native_methods.py::test_builtin_ahe_edits_two_resources_with_metered_tool_calls_and_resume` | 目录 Skill 与 Rail 变体均通过。修改进入快照，替身请求使用候选内容，恢复沿用已提交步骤，Rail 也完成资源迁移。 |
| `test_task_container.py` 与 `test_ahe_native_worker_edits_scoped_files_in_real_container` | 11 项通过。委派物理预算为 3 时得到 3 次请求和 18 tokens，上限为 2 时只有 2 次请求到达替身。可信网关回收、候选越权写入及超时均有独立测试。 |
| `test_yaml_resources.py` | 真实 Docker Target 加本地模型替身。五项资源加载和物理预算测试通过，多资源演进、恢复及迁移用例单独重跑通过。 |
| `test_agent_package.py` 与 `test_single_file_experiment.py` | 13 项通过。独立环境安装 wheel，在仓外运行、搬移并恢复。旧 Skill 路径迁移，公开 CLI 对旧 `middleware/**` 给出 Rail 诊断。 |

Docker 回归曾在 4 秒超时用例中发现宿主和候选进程重复初始化 SDK。将宿主传输放在 `managed.py`、SDK 外壳放在 `sdk.py`，Target 宿主只载入传输。候选运行时仍加载 agent-core 并执行相同循环。修复后，Docker 替身收到请求，宿主在截止时拒绝晚到答案，网关保留账单。

`uv build` 从 sdist 生成 wheel。镜像验证读取了 `/opt/corsi-build` 构建副本与 `/opt/corsi-env` 已安装包。镜像摘要为 `sha256:9fcbd7f0dd81e048eee309549b72e1dc35da250edbe9d2ffe6bc0f7b7cc7770b`。wheel 的 SHA-256 为 `29f30f0007da0a8a6470bf9449db5aa0792fb645f3d90eecfc45361e5bb35929`，sdist 为 `557aae106413c2639322031c93edf42792ff643aa6fa93f686f205c40f221fd7`。验证模型为本机测试服务，真实模型、Windows 与全仓回归尚未验证。独立审查状态由开发审查工作流记录。

用例入口见 [SDK、Rail 与委派](../../../tests/agents/miniagent/test_skill_request.py) · [Docker Target](../../../tests/integration/sandbox/test_task_container.py) · [Worker](../../../tests/integration/sandbox/test_experiment_broker.py) · [演进和恢复](../../../tests/integration/experiments/test_native_methods.py) · [仓外安装](../../../tests/integration/packaging/test_agent_package.py)。

### 2026-11-26 Rail 结束请求返修

修复前，公开 Target 运行中 `before_tool_call` 发出结束请求后仍写入文件。内核现于四个 SDK 事件返回后消费请求，并根据 S_15 处理终态。

在 `develop@93131ec9` 的返修工作树上，使用已安装的 `openjiuwen==0.1.20.post1` 和本地 HTTP 模型替身重验。模型前、模型后、工具前、工具后四种情形的模型请求数分别为 0、1、1、1，实际写入数为 0、0、0、1。已发生的请求各保留 6 tokens。正常的父两轮、子一轮委派也通过。共 5 项通过。 [用例](../../../tests/agents/miniagent/test_skill_request.py)

重建的 sdist 和 wheel 内，返修后的候选内核与根第三方声明均和工作树逐字节一致。上节 Docker 与仓外恢复结果对应其原候选。本轮用公开 Target 定向验证返修，并核对新发行包内容。

### 任务文件与网页证据工具

在开源规范整改工作树中，任务文件工具改由 TaskFiles 统一解析相对路径、检查 Scope 或既有文件白名单，再执行列举、限长读取、写入和删除。精确白名单只允许修改列出的已有文件。网页工具直接消费浏览服务的正文，使用候选的抽取提示词调用已计量的辅助模型，只向 Agent 返回证据文本。旧的 reader.py 及其原文与结果字典退出发行。Shell 和 Skill 保留受管进程与目录 Skill 实现，工具描述依照现行调用参数编写。

本轮定向验证包括文件增删读写、超限不覆盖、白名单、Rail 截止、目录 Skill 以及两种模型协议下的网页抽取和失败计量，共 9 项通过，1 项 Windows 专用检查跳过。另行通过实际候选进程运行 Shell 的用例。重建 sdist 与 wheel 后逐字节核对上述工具实现及两个 JSON 描述，二者均不包含旧 reader.py。上节 23 项来源表记录前一轮发行快照；本轮只复核工具范围，保留根来源声明。

### 开仓前配置收敛

正式配方直接引用目录 Skill、Rail 和 Markdown 子 Agent。删除公共实验装配中三处旧路径扫描、迁移器的 MiniAgent 专用路径重写、历史 profile 别名与冻结 AHE 编辑预算回填。候选按当前配置加载资源，预算来自 Worker 的当前配置。现有发布身份和 Scope 权限校验继续生效。配置、profile、冻结配方及公开 Target 的目录 Skill 和委派用例共 19 项通过。


### 开源整改四阶段实现

候选可选工具以同一模块中的 `SCHEMA` 和 `call` 发布。Scope 及配方移除 JSON 目录规则。CANNBench 生成器直接写合并后的模块。文件操作由宿主装配，Worker 以宿主检查的实际文件差异为写回条件。检查读取候选 AST，执行阶段才加载模块。

宿主 SDK 通过私有执行器运行候选，Target runner 直接传入已展开的快照。候选通过事件管道传输运行轨迹，宿主脱敏后保留已收到的有效事件。正式请求、用量和额度由同一个任务网关记录。父代、委派和网页抽取共用账单。Responses 继续使用 agent-core，保留将加密输出项映射回续答输入的适配。本机进程与宿主共享操作系统账户。

本轮继续保留根 FlashRSI MiniAgent 专项声明。上表记录历史发行检查，本轮变更涉及以下去向。

| 历史材料 | 本轮去向 |
| --- | --- |
| `agent.yaml`、`components.yaml` | 保留，工具声明改用模块 |
| `prompts/extract.md`、`prompts/system.md` | 保留现行文本和用途 |
| `runtime/agent.py`、`runtime/workspace.py` | 保留入口及当前装配，内核进一步收缩，工具以模块加载 |
| `runtime/editor.py` | 文件操作及既有权限判断迁入 `tools/files.py` |
| `runtime/llm.py` | 保留 agent-core Responses 续答适配，计量移到任务网关 |
| `runtime/reader.py`、`runtime/web_config.py` | 原路径退出，网页调用在 `tools/read_url.py` 和 `tools/web_search.py`，固定端点在网关 |
| `runtime/tools.py`、`runtime/tool_result.py` | 保留共享服务调用和工具结果类型 |
| `runtime/trace.py`、`runtime/__init__.py` | 保留路径，事件写入转交宿主 |
| `skills/main.md` | 保留新路径 `skills/main/SKILL.md` |
| `tools/read_skill.py`、`tools/shell.py` | 保留实现，合并各自的 schema |
| 两项 `tool_descriptions/*.json` | 原路径退出，内容分别归入 Skill 和 Shell 模块 |
| profile 的 `model_proxy.py`、`native_editor.py`、`shell.json`、`shell.py` | 四个旧路径继续退出 |

工具定义和文件操作仍可追溯至既有导入链。目录移动、版本号和内容字节变化不证明来源解除。算法及 SearchQA 归属维持各自原有声明。

#### 四阶段验收结果

代码起点为 `chore/opensource-compliance@93131ec9` 和用户指定的既有未提交工作树。验证使用该工作树的实施差异。本机及仓外环境使用 Python 3.13.18，Docker 镜像使用 Python 3.12.12，agent-core 依赖均为 `openjiuwen==0.1.20.post1`。模型由本地 HTTP 替身提供。

| 入口 | 实际证据 |
| --- | --- |
| `AgentTarget.execute` | 保存并选择候选快照。替身收到候选工具的 schema、Rail 调整后的提示词和子 Agent 的独立消息。额度 3 完成父两轮、子一轮，归档计 18 tokens。额度 2 时只有两次请求到达替身，归档保留 12 tokens 和网关拒绝，候选自报计量未进入账单。 |
| 本机 SDK、Worker 和演进恢复 | 定向回归 45 项通过，1 项 Windows 专用用例跳过。验证事件脱敏、取消留存、SDK 源目录副本、Worker 文件 Scope、内置 AHE 演进及恢复。 |
| MiniAgent 与共享模型网关 | 83 项通过。包括本机文档服务与辅助模型、Responses 加密项及工具调用 ID、超时后继续当前逻辑步、错误停止派发和共享 Codex Responses 路径。 |
| 真实 Docker Task 和 Worker | 9 项定向验收通过。验证实际容器网关物理额度、Chat Completions 与 Responses、网页辅助模型、Scope 写回、任务回收。追加 3 项核对取消事件与可信账单留存，拒收迟到模型答复。随后收窄共享 Responses 协议校验的适用范围，重验受影响的 Docker 网页及 Worker 路由，3 项通过。 |
| 仓外 wheel | 最终 wheel 在独立环境安装，5 项通过。核对公开 CLI 装配、仓外运行与恢复，以及 CANNBench 发行资源。CANNBench 生成器另以临时输入生成 5 个工具模块，静态读取并核对各模块内的 schema。 |

发行核对以基线 `upstream.json` 的 19 项资源及同版本 `NOTICE` 的 4 项 profile 材料为清单。23 项历史材料中，13 项保留路径，4 项迁移，6 项退出。25 个当前运行或打包文件在工作树、sdist、wheel、Docker 构建输入和镜像安装目录之间逐字节一致。根许可证和第三方声明也逐字节一致。

- sdist SHA-256 为 `50ba00430cbe45c7f70a6addaab23eb51271158c0bcc7bd02afbfedb3cf0e863`。
- wheel SHA-256 为 `69e23340ae806c61c3e6b28db7ca8848e29262e719baf0c4244d590325805ebb`。
- Docker 镜像标识为 `sha256:45933e38a80c9388d942b646e2a296100f2b3d2534aa74d19cdb039ec4147299`。

本机进程沿用宿主账户的权限。验证覆盖候选超时和取消时的事件前缀，以及公开运行恢复。真实供应商、Windows 和宿主进程被强制终止时的本地留存待验证。

[公开 Target 和 Responses 续答](../../../tests/agents/miniagent/test_skill_request.py) · [共享网关回归](../../../tests/integration/sandbox/test_gateway_failure_policy.py) · [真实 Docker](../../../tests/integration/sandbox/test_task_container.py) · [仓外运行与恢复](../../../tests/integration/packaging/test_agent_package.py)

### 网页工具的证据抽取提示词

抽取模板随 `tools/read_url.py` 维护。工具用 focus 和文档服务返回的正文构造辅助模型请求，沿用任务网关的额度和模型路由。候选只选择系统提示词，默认种子、纯文本 profile 和筛选器均无需加载独立的 extract.md。调整抽取策略时修改 tool 类资源。

### 启动时注册工具与 MiniAgent 资源来源

MiniAgent 在启动时建立一份工具注册表，模型声明与分派从同一份表读取。每次注册保存一份独立的 schema。定向回归覆盖同一个 Rail 复用并修改 schema 后，模型收到两个不同名称及各自的参数，调用也返回各自的结果。候选工具模块用 `TOOLS` 列表声明工具，并提供同名异步函数。CANNBench 的诊断工具生成器也使用这项契约。宿主准入从文件中解析声明。Filter 只能读取当前 Scope 可见的文件，完整快照准入再检查全部启用项。

`skills.py` 和 `subagents.py` 使用 agent-core 的 Rail 注册和 `init`。内置 Rail 在启动时加入目录 Skill 和已声明的子角色，文件操作使用现有宿主权限检查。候选 Rail 的扩展注册拒绝宿主保留名称。子角色从父模型本轮的工具表取所需工具，使用自己的系统消息和历史，和父角色共享逻辑轮次及网关额度。宿主在进程中断时补记缺失的委派终态。

网页调用保留了受管文档服务传输。`web_search` 返回链接，`web_fetch` 按 URL 返回正文或工具错误，截断标记计入 16000 字符上限。任务网关只有一条模型路径，父子 Agent 共用。旧网页调用、`focus` 参数和辅助模型配置退出。部署容器路径时使用同版本的 Broker 和 Task 镜像。

本轮重写系统提示词、目录 Skill、角色示例及工具说明。种子未定义内置角色，角色正文的变更发生在现有文档示例和运行测试定义。归并后的 Shell 使用 CO-RSI 受管进程，文件工具使用 `ScopeGuard`，网页工具使用服务代理。历史结果包装类型退出。对照历史清单中的 19 项导入与 4 份 profile 副本，并检查源码、构建输入、sdist 和 wheel 中的资源。根第三方声明移除 FlashRSI MiniAgent 专项，算法提示词和 SearchQA 的原有声明继续保留。前文各阶段验证记录对应各自的候选版本。

可复验入口包括 `AgentTarget.execute` 的目录 Skill、候选工具和委派，SDK 的取消及网页工具，正式 YAML 装配与恢复，以及仓外 wheel 的 CLI 和资源加载。现行契约见 [Agent 正式接入组件规约](../specs/corsi/S_15_agent-components.md)。
