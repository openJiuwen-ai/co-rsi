---
id: B_20261119_1607_codex-responses-review
title: Codex 搜索权限与网关失败策略修复
type: B
author: gxh_1995
author_email: aldPqlD8pFlEMl6X.gxh_1995@noreply.gitcode.com
date: '2026-11-19'
updated: '2026-11-24'
modules:
- src/corsi/agents/codex
- src/corsi/adapters
- src/corsi/substrate/sandbox
files:
- src/corsi/substrate/sandbox/responses_gateway.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/agents/codex/runner.py
- src/corsi/agents/codex/container_entry.py
- src/corsi/agents/codex/__init__.py
- tests/agents/codex/test_codex_harness.py
- tests/adapters/broker/test_experiment_broker.py
- tests/integration/sandbox/test_gateway_failure_policy.py
designs:
- D-20261119-1107-codex-python-harness
---

# Codex 搜索权限与网关失败策略修复

当前失败策略：同一任务任一请求产生审计错误，即停止该任务网关；后续原生重试在本地拒绝，不再调用供应商。矛盾终态保留明确诊断，合法用量保留，未知用量不计为零。Broker 继续按审计错误判失败。当前契约见 S_15；下文按日期保留修复依据与验证范围，2026-11-24 的统一策略替代此前暂时性异常仍可重试的行为。

本文合并原 `B_20261124_0932_broker-recovered-http-error` 的复现、后端对照与策略决策，沿用原编号及作者。两类故障不同，但最终由同一 Responses 网关失败策略收口；不另建独立设计。

## 2026-11-19：现象与影响

来源为 MR !3 的两条检视意见，用户授权修复并回归。检视基线 `44921d2`，本次证据对应该提交上的本地修复工作区。

修复前以原始候选、真实 Codex 子进程、真实 HTTP 网关和本地模拟供应商复现：供应商请求含 `web_search` 且 `external_web_access=true`；上游返回不可重试的 `invalid_prompt` 后，客户端又请求一次并取得第二个响应。正式 Broker 仍会依据首次审计错误判任务失败，但产生多余调用和费用。该复现证明请求声明越过 supplied-context 的工具边界，不证明之前真实供应商已经执行搜索或已有结果受到污染。

## 关联设计与当前契约

沿用 [Codex 接入设计](../../designs/archive/D-20261119-1107-codex-python-harness/design.md)，本次是明确缺陷修复，不另起方向设计。当前约束同步到 [S_15 Codex 小节](../../specs/corsi/S_15_agent-components.md#codex-python-target-与-harness-登记扩展)。原始冒烟事实保留在 [F_20261119_1130_codex-python-harness](../../features/F_20261119_1130_codex-python-harness.md)，不以本次离线结果替代其服务器历史证据。

## 根因与修复决策

1. 固定运行入口没有覆盖上游默认搜索模式，Responses 网关工具白名单又无条件允许搜索。新增实验选项 `agent.target.allow_web_search`，严格布尔、缺省 false，SearchQA 样例显式 false。公共 Target → Broker payload → Task runner 传递权限；Broker 从固定任务配置给网关注入同一策略。关闭时 runner 强制禁用声明，网关拒绝两个搜索类型后才可能发起供应商请求。显式 true 允许候选自身决定是否启用搜索。
2. 网关将 failed/incomplete 终态改成无 `type` 的错误 JSON，已开启的 HTTP 200 SSE 客户端忽略它，误判断流并重试。现在保留终态事件、失败原因及错误码，审计仍为失败；合法 usage 保留，未知 usage 不虚构。共享 Chat Completions handler 无须修改。
3. 客户端要求新 Broker 能力 `responses_tool_policy`，避免新控制端连接旧 Broker 时搜索约束静默丢失。旧配置省略新字段仍可读取，行为安全收敛为关闭搜索；部署须重建 Codex 镜像并重建 Broker 容器。

拒绝的方案：只改候选 config.toml 会被后续演进覆盖；全局删除搜索能力会妨碍其他实验显式启用；统一禁用客户端重试会改变上游恢复语义。本次不修改 vendored Python core、种子文件或其来源哈希。

## 回归证据与适用范围

环境为本地 macOS、项目 `.venv`（Python 3.13）；供应商均为本地 HTTP fixture，不调用真实 API。

- `tests/test_codex_harness.py` 与 `tests/test_experiment_broker.py` 初次运行 39 通过、3 失败；失败由新增测试把模拟 Docker inspect 结构中的 `Config.Env` 误写为 `Env` 导致，修正测试定位后两文件 45 通过。
- 随后新增旧 Broker 能力回归，单独运行 1 通过。覆盖任务尚未启动即报错，已创建资源完成清理。
- 兼容回归命令：`.venv/bin/python -m pytest -q tests/test_model_gateway.py tests/test_model_gateway_prompt_audit.py tests/test_jiuwenswarm_gateway_stream.py tests/test_jiuwenswarm_broker.py tests/test_native_baseline.py tests/test_harness_agent_target.py tests/test_experiment_composition.py tests/test_experiment_config.py`：157 通过。
- 合计 203 个不同测试用例通过，无跳过；未执行格式化或静态检查。

关键行为证据：

- SearchQA 公共实验配置生成 AgentTarget，执行两个快照；测试候选刻意设置 `web_search=live`，真实子进程经过 Responses 网关后供应商请求仍不含两个搜索类型。该测试以本地桥替代 Docker 调度；Broker payload 与网关注入另有契约测试。
- 两个搜索类型在无授权时均在供应商调用前被拒绝，供应商请求数为零；显式授权后声明可达供应商。原生核心显式启用搜索也得到正向验证。
- `invalid_prompt` 和 `insufficient_quota` 经真实客户端、网关和模拟供应商后各只有一次请求；错误与原始事件保留，未返回成功答案。
- failed/incomplete 经真实 HTTP SSE 后事件逐字段保留，incomplete 的 `max_output_tokens` 原因保留。失败含合法 usage 时仍记失败且保存计量。原有截流、缺失 usage、预算以及正常工具往返测试通过。

## 防错模式与资料同步

工具权限必须属于候选外的实验策略，同时在可信模型出口强制执行；不能把上游默认工具集合当作 benchmark 默认权限。流已经开始后，HTTP 传输状态和模型任务状态必须分开，保留客户端用于重试分类的终态。规则同步到 S_15；用户配置及镜像更新说明同步到项目 README。

## 2026-11-19 验证边界与后续

本次未部署服务器、未重跑真实模型或正式实验矩阵，未改变历史结果。真实部署须同步重建控制端/Task/Broker；之前观察到的 observation sink 告警不在本次修复范围。代码、协议或配置传递再次变化时需重跑以上对应测试。

## 2026-11-23 补充：矛盾完成事件导致误报和重复请求

本节续写同一 Responses 终态处理缺陷；上节的未部署说明限定于 2026-11-19 的验证。当次工作区基线为 `c39a792`，正式矩阵冻结在 `d18ac71`，不修改既有候选核心、题目或历史归档。源作者及原设计关联保持不变。

### 现象、证据与根因

`codex-matrix-20261122-01` 的 SearchQA 两组基线及四种演进方法，最终测试均有同一题 `414b1faf561e44e291e1cba1d53d4e0e` 执行失败，其余 299/300 题正常评分。16K 基线完整补测仍复现。正式失败轨迹显示每题六次物理请求：上游给出拒答类文本和合法用量，事件类型为 `response.completed`，网关却将其作为不完整结果拒绝，核心仅见流提前关闭并重试。拒答原因没有服务端明确错误码，不推断为内容过滤。

独立协议诊断进一步观测到 `response.completed` 的响应体为 `status: incomplete`，`error` 和 `incomplete_details` 均为空。源记录没有保存 `response_status`，且旧网关将状态矛盾与缺失 usage 合并为一条错误；HTTP SSE 已开始后，通用错误 JSON 又没有核心识别的终态类型，造成重复请求。不是模型服务整体不可用，也不是已证明缺失用量。

### 修复决定与边界

- 仅修改 `adapters/responses_gateway.py`：审计补存响应状态与原始错误细节；矛盾完成事件生成明确的网关 `response.failed / upstream_protocol_error`，保留合法供应商用量并停止该题网关。
- 核心可能因未知错误码进行一次本地重连；网关返回携带同一诊断的 HTTP 400，在派发供应商之前结束重试。每题仍只有一次实际模型请求。未修改 vendored 核心、共享 Chat Completions handler、候选文件和评分规则。
- 不采用把 `incomplete` 强改为 `completed`、虚构 `invalid_prompt` / 内容过滤原因、仅因存在文本就记成功等做法。有效的原生 failed/incomplete 事件继续原样转发，此阶段暂未改变暂时性传输异常的恢复逻辑；2026-11-24 已按下节统一为失败即停止。

### 回归与真实复测

项目既有 `.venv`，无格式化或静态检查：

- 先新增三个真实子进程 + 本地 HTTP fixture 回归，覆盖 `incomplete`、`failed`、缺失状态；旧实现三例全部失败，甚至会继续请求并取得第二次回答。
- 修复后 `tests/test_codex_harness.py tests/test_experiment_broker.py`：52 通过；覆盖明确错误、一次供应商请求、状态与用量留存、正常工具往返和原生失败终态兼容。
- `tests/test_model_gateway.py tests/test_model_gateway_prompt_audit.py tests/test_jiuwenswarm_gateway_stream.py`：44 通过。合计 96 个用例通过。
- 服务器生成独立镜像 `corsi-codex:responses-fix-20261123`，镜像 ID `sha256:ca2d43b52646795268876efa6353cf938607e6c883b5eb2bb4051d8965bc93ca`。以矩阵镜像为基底，仅覆盖源码及安装目录中的 Responses 网关；正式矩阵仍使用原镜像。
- 在该隔离容器内，使用原 SearchQA 16K 基线资源、原失败题面、同一真实模型与额度，走真实 Codex 子进程 → 修复网关 → 供应商 HTTP SSE。失败题仍返回 `completed/incomplete` 矛盾，但仅一次物理请求，错误明确为 `upstream_protocol_error`，保留 14 个供应商报告 Token；没有成功答案。
- 独立正常题要求返回 `READY`，一次请求正常回答，状态 completed，用量 9144 Token。两例均通过错误处理验收；这不等于原失败题评分通过，也不是新的正式矩阵成绩。

真实证据在服务器 `/home/xhgong/project/CO-RSI-codex-matrix-20261122/batch/control/responses-fix-20261123-01/result.json`，含网关模块 SHA256、时间戳、每例物理请求数及状态。本地副本位于被忽略的 `CO-RSI/v1_mvp/local_runs/codex-matrix-20261122-01/control/responses-fix-20261123-01/`。独立原始协议诊断为相邻 `provider-probe-20261123-01.json`，其请求是题面与参数重建，不能声称逐字节复现原会话。

### 当前未解决范围

供应商对该题的实际响应仍是不完整状态，需服务提供方纠正协议或说明拒答结果；本修复不能使其成为正确答案。六组 SearchQA 原始失败保持不变，不覆盖历史成绩、不重复整套付费补测。另行恢复的八个迁移只依赖已正常完成演进的选定版本，源测试异常仍在其 provenance 中保留；这项队列修正不属于模型协议修复。新镜像尚未替换正式实验使用的 Broker/Task，避免混入不同实现身份；修改版已完成独立真实调用验证，后续正式使用须以新运行身份部署。

## 2026-11-24：HTTP 502 复现与统一失败策略

### 事实来源与根因

正式矩阵冻结版本 `d18ac71` 的 `triviaqa-ahe-transfer` 中，任务 `cfd706e9ff5244478a0320d68d50a75c` 的 `run/agent-outputs/2186576afbbd4c65b33dcbb7dcbaee72.json` 显示：首次请求 53.86 秒后收到 HTTP 502，重试 1.70 秒后成功，Codex 输出 `Worcester Cathedral` 并正常结束，Broker 却返回空答案和 `TrustedModelGateway: Model HTTP 502`。记录位于服务器 `/home/xhgong/project/CO-RSI-codex-matrix-20261122/batch/runs/` 下。未保存足以确定上游 502 根因的服务端证据。

这是网关允许恢复、Broker 收尾仍判失败的不一致，与上节的矛盾终态故障不同。`broker_target.py:162` 收集全部请求的历史 error 和 violations，第 166 行在错误列表非空时返回空答案。此次保持 Broker 收尾逻辑不变，通过网关提前停止消除无效重试。

离线复现基线为 `c39a79207092b29896e003307426ebc4bd9699c2` 加当时工作区修复。最初的 `test_codex_broker_recovery.py` 从 `CodexAdapter.run_task(container_image=...)` 进入真实 Broker 收尾；只替换模型服务和 Docker 传输，解包真实 payload，启动真实 Codex 子进程并经过真实 ResponsesGateway。模型按顺序准备 502 和合法 SSE：

| 当时场景 | 实际模型请求 | 原生输出 | Broker 输出 |
| --- | --- | --- | --- |
| 首次成功 | 200 | Worcester Cathedral | Worcester Cathedral |
| 502 后成功 | 502 → 200 | Worcester Cathedral | 空答案、Model HTTP 502 |

测试确认两次请求正文相同、原生正常完成、两条真实网关记录、无违规；用量为已知 23 Token、两次请求、一次未知用量。使用 `--runxfail` 得到 1 passed、1 failed，失败精确为 `RecoveredAnswerDiscarded`；与 Codex/Broker 既有回归联合执行为 53 passed、1 xfailed（18.06 秒）。该阶段只复现，精确异常使用 strict xfail，不能把它当修复通过；最终实现已删除 xfail。

### MiniAgent 对照与策略选择

最初的 `test_miniagent_broker_recovery.py` 使用真实 MiniAgent 子进程、本地 Chat Completions 模型及 Docker 传输替身。模型在首次 502 后已准备好返回成功答案，验证结果如下：

| 首次 502 场景 | 实际模型请求数 | Agent 收到的状态 | 原生结果 | 最终结果 |
| --- | --- | --- | --- | --- |
| 直连，两次尝试 | 2 | 502 → 200 | 答案 42、无执行错误 | 保留 42，用量不完整 |
| Broker，默认一次尝试 | 1 | 502 | llm_error、占位 `(no answer produced)` | 失败、空答案 |
| Broker，两次尝试 | 1 | 502 → 本地 403 | llm_error、占位 `(no answer produced)` | 失败、空答案 |

三条首次成功对照均保留答案 42。`llm_max_retries=2` 表示最多两次尝试，默认一次。可信 Chat Completions 网关在 `profiles/flashrsi_searchqa/model_gateway.py` 收到非 200 时设置 `audit['stopped']=True`；下一次请求被 `Gateway.invoke` 拦截，handler 返回 403，因此不会进入“第二次成功回答后被清空”的状态。首轮 4 passed、2 failed 是测试把失败占位误期望为空；修正断言后 6 passed（7.52 秒），未修改 MiniAgent 生产代码。

用户明确选择与 MiniAgent/JiuwenSwarm 保持一致，采用“同一任务任一请求审计失败，停止后续派发”，不采用 Broker 接受恢复答案的方案。计量完整性仍是独立要求：首个失败请求缺少用量时，不能假定后续答案成功就满足 S_15 的 `requires_usage`，也不能宣称正式成绩必然增加。

### 最终实现与当前测试入口

`ResponsesGateway._invoke` 在统一 `finally` 收尾中持锁检查 `record.error`，非空则设置 `audit.stopped=True` 后保存；共享请求锁覆盖整个 invoke，后续请求在派发前被拒绝。覆盖非 200 HTTP、传输/解析异常、failed/incomplete、缺失或无效 usage。普通失败重连在本地返回 403；矛盾完成事件继续返回明确诊断及本地 400。原始 failed/incomplete 事件和合法用量保留。未修改 Broker、原生核心、MiniAgent/JiuwenSwarm 网关或独立 `evaluation.recovery`。

原三份新增测试已合并为 `tests/test_gateway_failure_policy.py`，共用 Broker 传输替身，保留独立后端断言及全部 20 个参数化场景：Codex 成功/502 两例、MiniAgent 三条路径的成功/502 六例、HTTP/终态/解析/用量十例、连接超时/失败两例。每例仍核对实际请求数、审计或原生/Broker 结果；失败策略测试检查停止状态落盘及再次派发被拒绝。原文件名仅用于定位历史证据，当前运行入口如下。

生产修复前，Codex 两例和失败策略十二例为 13 failed、1 passed，失败证实各路径没有停止；修复后原组织方式下完整回归为 **123 passed（31.95 秒）**，无跳过、无 xfail。在 `c2761ac` 基础上仅合并文档、测试文件并提取共用传输替身后，按以下命令复验为 **123 passed（31.92 秒）**，无跳过、无 xfail；生产代码未变。

```sh
source .venv/bin/activate
PYTHONPATH=src:. python -m pytest -q --tb=short \
  tests/test_gateway_failure_policy.py tests/test_codex_harness.py \
  tests/test_experiment_broker.py tests/test_model_gateway.py \
  tests/test_model_gateway_prompt_audit.py tests/test_jiuwenswarm_gateway_stream.py \
  tests/test_jiuwenswarm_broker.py
```

命令在 `CO-RSI/v1_mvp` 运行。覆盖两种协议网关、Broker 装配、真实 Codex/MiniAgent 子进程、正常多轮工具往返、失败后阻止派发、终态及用量保留。模型为本地 mock，Docker 调度为传输替身；JiuwenSwarm 仅覆盖其网关与 Broker 契约，未运行外部原生后端。此次统一策略未部署服务器、未补跑正式矩阵，不改变历史成绩；上节独立真实模型验收只证明当时的矛盾终态修复。当前契约已同步到 S_15，未运行格式化或静态检查。

## 2026-11-24：迁移到 develop 基线

按用户要求，将 `657e52c` 的单个网关修复提交 rebase 到 `develop@5badd47`。新基线已把项目移至仓库根目录，并将 Responses 传输迁为异步 OpenAI SDK；保留新基线的无 SDK 重试、期限、取消与审计结算逻辑，将矛盾终态诊断及失败停止规则迁入 `src/corsi/substrate/sandbox/responses_gateway.py`。Broker 收尾位于 `src/corsi/adapters/targets/harness/broker.py`，本次仍未修改。

合并测试入口迁至 `tests/integration/sandbox/test_gateway_failure_policy.py`，使用新 Broker 模块和 `tests.support.codex_provider`；两项连接故障改在锁定 SDK 使用的 `httpx2` 传输边界注入，验证 SDK 包装后的 `APITimeoutError` / `APIConnectionError` 及仅一次实际传输尝试。其余断言保留，三项矛盾终态原生回归迁至 `tests/agents/codex/test_codex_harness.py`。前文旧目录和 123 项结果属于原基线，不能代替新基线复验。

新基线在仓库根执行 `uv sync --locked --extra codex` 建立独立 `.venv`，再执行：

```sh
source .venv/bin/activate
python -m pytest -q --tb=short \
  tests/integration/sandbox/test_gateway_failure_policy.py \
  tests/agents/codex/test_codex_harness.py tests/adapters/broker/ \
  tests/substrate/sandbox/test_model_gateway.py \
  tests/substrate/sandbox/test_model_gateway_prompt_audit.py \
  tests/substrate/sandbox/test_jiuwenswarm_gateway_stream.py \
  tests/substrate/sandbox/test_responses_gateway.py \
  tests/integration/sandbox/test_experiment_broker.py
```

新基线首轮 120 passed、2 failed、5 skipped；两项失败来自测试仍拦截旧 `httpx` 库，未触达 SDK 的 `httpx2` 传输。修正注入边界后两例单独通过，完整复验 **122 passed、5 skipped（21.50 秒）**，无失败或 xfail。5 项跳过均因未配置已准备好的 `CORSI_TASK_IMAGE`，属于真实 Docker 集成测试；没有将跳过计为通过。验证包含新 SDK 的超时、取消、重定向限制、失败停止、协议诊断和原生进程/Broker 收尾，不代表服务器运行镜像已重新构建或正式实验已重跑。

2026-11-24 再次对齐 `develop@a4ebb60`：解决 S_15 与生成索引的文档整理冲突，沿用上游分段结构及设计归档链接，保留本修复的失败停止契约。网关实现与两份测试文件相对 `4aae5a2` 内容未变；按上列命令复验 **122 passed、5 skipped（21.51 秒）**，跳过原因仍为缺少 Docker 测试镜像。

## 2026-11-24 16:36（Asia/Singapore）：保留外层输出额度恢复分类

PR P2 意见核实成立，复现基线为 `8ba2c9e`。上游 `response.completed` 搭配 `status: incomplete` 且明确报告 `incomplete_details.reason: max_output_tokens` 时，`_protocol_failure` 把审计 `finish_reason` 覆盖为 `upstream_protocol_error`。`adapters/targets/harness/agent.py::classify_failure` 只从最后一条可信 `model_usage.finish_reason` 判断输出上限，因此误归类为 `execution`，`AgentTarget` 不再提供可恢复失败，外层 Evaluator 无法按已有 recovery 配置另起执行。

修复只调整网关：保留上游非空字符串原因作为 `finish_reason`，缺少有效原因时保留协议错误回退值。协议诊断仍在审计 error、下游 `response.failed` 和本地重连 HTTP 400 中，原网关仍停止；不修改分类器、Broker 结算或 Evaluator 的恢复策略。

在现有合并测试文件增加四项参数化回归，从真实 `Evaluator → AgentTarget → CodexAdapter → Broker` 进入，每次独立执行经本地 Docker 传输替身建立新的 Responses 网关并启动真实 Codex 子进程；上游用本地 SSE fixture，评分器只核对成功答案。核对实际分类、请求额度、执行 ID、各网关调用数、审计状态、原始原因及失败用量：

- 明确 `max_output_tokens` 且允许恢复：首次为 `output_limit`，旧网关停止并拒绝重连；第二次执行 ID 不同，输出额度 16 → 32，每次网关各一次上游调用，第二次回答 42。
- 未报告原因：保持 `execution`，不擅自增加额度或重跑。
- 已达 `max_retry_tokens`：保持 `output_limit`，不另起执行。
- recovery 重试次数为零：保持 `output_limit`，不另起执行。

生产修复前执行 `python -m pytest -q --tb=short tests/integration/sandbox/test_gateway_failure_policy.py -k contradictory`，得到 **3 failed、1 passed**，三项失败均精确为 `execution != output_limit`；修复后 **4 passed（4.00 秒）**。测试同时覆盖真实分类与调度，没有通过伪造可重试异常或手动调用第二次执行替代恢复决策。此验证不包含真实 Docker 生命周期、外部模型或服务器镜像部署。

联合回归沿用上一节测试入口，另加 `tests/kernel/evaluation/test_evaluation_recovery.py`、`tests/integration/recovery/test_evaluation_recovery.py`、`tests/adapters/targets/harness/test_execution_outcome.py`，结果 **137 passed、5 skipped（39.05 秒）**，无失败或 xfail；5 项跳过仍为未配置 Docker 测试镜像。
