---
id: F_20261124_2216_corsi-host-runtime
title: CO-RSI 宿主机入口与共享 Broker
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-24'
designs:
- D-20261124-2216-corsi-host-runtime
modules:
- src/corsi/run
- src/corsi/substrate/sandbox
- src/corsi/adapters/targets/harness
- src/corsi/adapters/benchmarks
- src/corsi/substrate/evaluation
- src/corsi/kernel
- src/corsi/substrate
files:
- src/corsi/run/broker_environment.py
- src/corsi/substrate/sandbox/local_broker.py
- src/corsi/cli.py
- src/corsi/doctor.py
- tests/run/test_broker_environment.py
- src/corsi/adapters/targets/harness/agent.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/adapters/benchmarks/reference_answer.py
- src/corsi/substrate/evaluation/evaluator.py
- tests/integration/sandbox/test_gateway_failure_policy.py
- pyproject.toml
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/recipe.py
- src/corsi/substrate/process/supervision.py
- src/corsi/substrate/sandbox/windows_credentials.py
- src/corsi/substrate/storage/_archive_storage.py
- tests/integration/cli/test_cli.py
- tests/kernel/test_recipe.py
- tests/integration/sandbox/test_experiment_broker.py
- tests/support/task_container.py
- tests/substrate/test_local_broker.py
updated: '2026-11-25'
---

# CO-RSI 宿主机入口与共享 Broker

宿主 CLI 根据派生 Recipe 中实际启用的 Target 选择 Broker。显式外部 Broker 配置沿用原协议。自动准备将源码镜像按输入摘要和平台缓存，从 wheel 安装时按发行版本和平台匹配镜像。Broker 以 Docker 镜像 ID 执行 Task，实验在 `reports/local-broker.json` 记录 Engine、源摘要、镜像 ID 和认证端点。

同一运行时目录里的准备进程使用文件锁。共享 Broker 使用固定的回环端口，恢复核验归档端点和模型策略。固定端口解决了 OrbStack 上 Docker 重启动态发布端口后，归档仍指向原端口的问题。已完成的基线继续使用归档结果。Broker 按 run/execution 归属回收 Task 和网关。

## 验证

- 在 macOS arm64 和 OrbStack Linux arm64 上，宿主 CLI 使用官方 SearchQA YAML、固定题集缓存及真实模型完成 32/32 题。失败计分为 0，Hard 71.88%，F1 87.74%。归档计量记录 32 次请求、61,810 Token。32 条 Task 记录均为零挂载、仅模型网络且已回收。模型价格缺失，报告金额未知。
- 真实 Docker 上，两个并发基线使用同一个模型替身并复用同一个 Broker。两份基线各完成 32 题，替身收到 64 次请求。再次恢复的新增请求为零，Archive SHA256 一致。源码变化后的新运行选用新镜像 ID。固定端口在 Broker 重启前后一致。
- 取消运行退出 130，共享 Broker 继续服务同期实验。同期实验退出 0，完成后 Docker 无 Task、Gateway 或内部网络残留。活动 Task 的 Docker 检查返回空挂载、内部网络、`CapDrop=ALL` 和 `no-new-privileges`。
- 本机 Broker 启用前后，doctor 的就绪项由 warn 转为 pass。重启后追加快照评估成功，重复执行同一评估 ID 未调用模型。更换同名模型的密钥被拒绝，新增请求为零。
- Codex 官方 SearchQA smoke 通过真实 Docker 使用 Responses SSE 模型替身完成 1/1 题。JiuwenSwarm 容器 Target 的内置配置可在缺少宿主管理环境时生成 Recipe，进程模式仍检查其自身运行环境。
- 仓外安装 wheel 后，内置 SearchQA 基线完成 32 题，自定义 YAML 完成 1 题。分别使用预加载镜像和本机只读 TLS registry 进行验收。拉取测试从缺少 registry 版本标签的 Engine 开始，按版本和平台取得镜像。每组共 33 次模型替身请求，两次运行复用 Broker，恢复新增请求为零且 Archive SHA256 一致。安装包回归另有 2 项通过。
- 限制 CLI 的 PATH 后，显式认证连接外部 Broker 仍完成 1/1 题。Compose 配置继续识别 broker 和 corsi 服务。
- 已有 SearchQA 归档可以在无 Docker 的 PATH 下读取。使用其副本尝试恢复，当前候选与变更前的 `f58ffd28` 均因七项冻结实现摘要不符退出，原 Archive SHA256 一致。
- 最终定向回归 148 项通过。独立检视指出的模型文件变量范围、归档 Broker 绑定、恢复策略、取消清理及冻结资源迁移问题已返修。独立复验的 JiuwenSwarm 契约测试为 24 项通过。

本地验收材料位于 `/private/tmp/corsi-host-real.X7mHvY`。真实模型评分来自首轮实现，后续修复通过模型替身和定向回归验证。

## 独立复核与返修

直接 Recipe 和已有归档的受管 Experiment 在冻结 Recipe 和实现身份通过校验后才准备 Broker。回归测试从 CLI 恢复入口模拟实现身份差异，断言返回身份冲突且 Broker 准备没有触发。受管 Experiment 测试使用独立的空模型环境文件，使缺失凭据场景不受开发机配置影响。

复核在 OrbStack Linux arm64 上从宿主执行官方 SearchQA YAML，使用模型替身完成 32/32 题，失败计分为 0。恢复新增请求为 0，Archive SHA256 一致。这次基线启动早于受管恢复顺序返修。证据位于 `/private/var/folders/74/zhn2mq2x1nlc_n94bj2fqg_40000gn/T/corsi-host-review-9_9dgvfa/evidence.json`。无 Docker 的 PATH 下成功运行帮助、人读预览、JSON 预览、MiniAgent 本地检查和旧归档读取。

最终代码在真实 Docker 上以自定义 YAML 完成一题 Test。恢复新增请求为 0，Archive SHA256 一致。手工追加 Validation 完成 16 题，重复使用原评估 ID 新增请求为 0。复核完成后按标签和挂载确认归属，移除本次复核独有的 Broker 和状态卷。证据位于 `/private/var/folders/74/zhn2mq2x1nlc_n94bj2fqg_40000gn/T/corsi-host-final-review-qd8t8wb_/evidence.json`。

定向行为测试一轮通过 49 项。校正新增用例对现有受管 CLI 错误出口的断言后，直接 Recipe 和受管 Experiment 的两项身份失配回归均通过。

## 每题预算裁决返修

自动 Broker 将宿主 `CORSI_BROKER_MAX_CALLS` 纳入共享服务策略，默认 11。宿主派发前核对每个 Task 的申请，Broker 创建时再次检查。MiniAgent 的补写最终答案受剩余逻辑步数限制。网关继续按实际物理请求重建用量。

真实 Docker 与本地模型替身使用自定义 SearchQA YAML。申请 12、服务限额 11 时退出码为 2，模型请求为零且未创建评估 Archive。将服务限额设为 12 后完成 1/1 题，恢复新增请求为零，Archive SHA256 一致。证据见 `/private/tmp/corsi-budget-review.bhUYdl/evidence.json`。

两个并发的官方 SearchQA 基线各完成 32/32，共用同一 Broker，模型替身共收到 64 个请求。完成态恢复直接复用归档。追加快照评估时，改用服务限额 12 会被归档的策略身份拒绝。证据见 `/private/tmp/corsi-budget-shared.tZ9BK1/evidence.json` 和同目录 `snapshot-drift.json`。

定向复验通过 85 项及 34 个子用例，仓外安装包测试通过 2 项。新 wheel 使用匹配版本和平台的预加载镜像，从仓外自定义 YAML 完成一题真实 Docker 评估。该次未重新拉取 TLS registry 镜像。三组本轮专用 Broker 及状态卷已按归属清理。证据见 `/private/tmp/corsi-budget-wheel.nQ9CIK/docker-wheel.json` 和 `/private/tmp/corsi-budget-review.bhUYdl/cleanup.json`。

## 外部 Broker 预算返修

支持认证就绪接口的外部 Broker 发布所选模型的调用限额，CLI 在派发前校验协议、能力及预算。该轮允许旧接口服务沿用 Task 创建检查。后续裁决要求缺少限额的旧服务先升级，见“单题逻辑步与外部 Broker 预检复验”。MiniAgent 的逻辑步校验与物理请求校验独立，JiuwenSwarm 保留其原生迭代参数与网关物理上限的独立配置。

在真实 Docker 上，以限额 12 启动 Broker。随后用显式端点连接，申请 13 返回退出码 2，显示申请值和允许值，模型替身无请求且没有评估归档。申请 12 完成 1/1 题并收到一次请求。验收后按绑定路径清理本次 Broker 和状态卷。证据见 `/private/tmp/corsi-budget-followup.DjUidK/docker-evidence.json`。独立定向复审通过 32 项和 2 个子用例。

## 本机 Broker 恢复身份复查

已记录本机 Broker 的归档在继续执行前拒绝显式 Broker 环境变量。同一 URL 无法确认归档中的 Engine、镜像和网关策略。新运行仍可使用显式外部 Broker。完成态基线恢复仍可重用已归档的结果。

新增回归用例先复现同地址覆盖绕过身份校验，返修后定向行为测试通过 81 项和 34 个子用例。独立复查确认本机覆盖在创建外部客户端前被拒绝，且无本机 Broker 记录时仍执行外部预算预检。

以当前源码和真实 Docker 复验宿主 CLI，同地址覆盖的快照评估退出 1，模型替身收到零次请求且 Archive SHA256 一致。恢复自动 Broker 路径后，同一评估请求成功追加一题。独立外部 Broker 入口使用同一服务时，申请 13 超过允许值 12，退出 2，未调用模型或创建评估 Archive。申请 12 成功执行一题，替身收到一次请求。本次专用 Broker 和状态卷已清理。验收记录位于 `/private/var/folders/74/zhn2mq2x1nlc_n94bj2fqg_40000gn/T/corsi-pinned-review-3_qwqa5y/evidence.json`。

前序源码（摘要 `c09ccbdc`）的真实 Docker 临界值复验把单题逻辑步和物理调用上限都设为 12。模型替身在前 11 次响应中各返回两项文件读取调用，第 12 次请求收到前面 22 项工具结果并返回最终答案。评估退出 0，实际模型请求共 12 次。记录位于 `/private/var/folders/74/zhn2mq2x1nlc_n94bj2fqg_40000gn/T/corsi-exact-budget-1yxrjbs7/evidence.json`。

## 遗留

跨 Harness 的逻辑步语义仍需设计裁决。Codex 公开 `max_calls` 供网关限制物理请求。JiuwenSwarm 将 `max_turns` 交给固定版本 Process CLI 和 `agent.max_iterations`，其原生事件与最终回答的计步关系尚缺真实验证。

JiuwenSwarm 官方 HotpotQA 基线完成数据准备。Linux amd64 镜像进入锁定依赖安装后长时间停滞，独立容器重试从 PyPI 下载多个 wheel 时重复超时。取消验收后宿主 CLI 返回 130，模型替身收到零次请求。JiuwenSwarm 仍缺真实 Task 终态，已准备的实验可从原目录恢复。真实 registry 拉取使用本机只读 TLS 服务，发布环境与私有 registry 认证仍待验收。

## 单题逻辑步与外部 Broker 预检复验

外部 Broker 必须在认证就绪接口公布模型限额及所需能力。缺少限额或所需能力时，CLI 提示升级并在派发前退出。MiniAgent 省略 `max_calls` 时使用 Broker 的物理服务上限。网关按物理尝试计量，对启用的 MiniAgent Task 保留超时记录并允许原生重试继续。既有目标的用量完整性规则继续生效。

本轮在真实 Docker 上从宿主 CLI 验证自动 Broker、外部 Broker 临界值及旧 Broker 预检。上限 12 时接受 12，申请 13 在归档前拒绝。旧服务退出码为 2，模型替身零请求。另一组使用外部 Broker、真实 Docker Task 和模型替身，两个独立题目分别取得超时、工具、最终回答三次物理尝试。两个最终回答均进入运行证据；超时尝试用量未知，正式报告仍为失败计分 2 题。这次失败计分发生在用户确认评分裁决前。证据见 `/private/tmp/corsi-review-runtime.BZ035n/timeout-evidence.json`。

本轮定向行为回归通过 130 项及 34 个子用例。官方 SearchQA baseline 使用 Docker 与模型替身完成 32/32 题，正式恢复入口退出 0，新增模型请求为零，Archive SHA256 一致。证据见 `/private/tmp/corsi-review-runtime.BZ035n/builtin-evidence.json`。

## 已恢复超时的评分

用户确认恢复成功的有效答案由 Benchmark 按既有规则评分。Target 根据可信网关审计确认用量缺口来自已恢复的超时，Evaluator 和答案评分器接受这项证据。账本保留实际尝试、已知 Token 和用量不完整标记，AgentGate 继续检查完整性。末次网关请求仍超时时保留执行错误。

使用匹配源码镜像、真实 Docker Task 和模型替身，从宿主 `corsi evaluate` 对原两题复验。两题分别执行 2 个逻辑步、3 次物理尝试，尝试顺序为超时、工具响应和最终回答。Benchmark 判定一对一错，正式报告正常完成 2/2，失败计分 0，Hard/F1 均为 50%。报告累计 6 次请求、24 个已知 Token，标记用量不完整。旧 Broker 预检退出 2，零模型请求。验收记录见 `/private/tmp/corsi-timeout-final.CBJYOH/timeout-evidence.json`。

演进配置允许候选修改 MiniAgent 逻辑步循环。当前 Broker 预检逻辑步申请值，网关执行物理请求上限。用户确认将可信层独立强制逻辑步上限留待单独改动。自动 Broker 的上游超时为 900 秒，官方 SearchQA baseline 的 Task 超时为 300 秒且每步只尝试一次模型请求。上述两题恢复验收使用配置了短上游超时的外部 Broker，自动 Broker 的超时恢复仍待验收。

定向行为测试通过 146 项，覆盖 Target、Evaluator、评分器、网关、Broker 预算预检及 CLI。独立复审确认两题的评分、审计和清理事实，以及终止超时仍走失败路径。

## 收尾复审

基线提交为 `f58ffd28`，Docker 源码摘要为 `a45608a649500789d3669840ce2bb2da006dd3deab91de09c1e28efca2b45960`。macOS arm64 宿主使用 OrbStack Linux arm64 和模型替身，通过 `uv run --no-sync --offline corsi evaluate` 运行官方 SearchQA baseline，正常完成 32/32。验收脚本首次恢复命令同时传入 `--config` 和 `--resume`，CLI 按互斥规则拒绝。改用单独的 `--resume` 后，在无 Docker 的 PATH 下复用完成态，退出 0，Archive SHA256 一致。证据见 `/private/tmp/corsi-closeout-builtin.vwGHZw/builtin-evidence.json`。

同一源码镜像通过外部 Broker 复验旧服务预检和两题超时恢复。两题分别完成 2 个逻辑步和 3 次物理尝试，正常评分为一对一错，各 Task 均已清理。复验脚本的实时采集未取得审计条目，随后从正式归档的可信网关记录核对两题的尝试顺序、分数和用量。证据见 `/private/tmp/corsi-closeout.SfgRi0/verified-evidence.json`。当前工作树定向行为回归通过 108 项及 34 个子用例，独立复审通过 59 项。真实模型和仓外 wheel 沿用前轮证据。

## 跨平台宿主运行时

CLI 在宿主准备实验、调度、评分和归档。共享 Broker 在 Linux Engine 上执行隔离 Task，并按执行身份回收 Task、网关和网络。任务文件通过原有协议投送，Broker 凭据以只读方式挂载，持久状态使用 Docker 命名卷。[受管执行规约](../specs/corsi/S_10_managed-execution.md)

### 实施

- 普通互斥使用 filelock 的原生描述符锁。原有锁文件路径和 POSIX flock 互操作保留，等待 Broker 准备时支持取消。已有 POSIX Supervisor 继续接收父进程已锁定的描述符，Windows 使用独立派发锁、Supervisor 执行锁和用于发现调度者退出的管道。
- Windows Supervisor 在 Job Object 内启动受管 Worker。结束证明要求终止 Job、两次观测 Job 为空以及等待直接子进程退出。权限问题或无法观测时保持执行状态不确定。
- Docker 继续使用 CLI 的有效 context 和 DOCKER_HOST。Broker 按 daemon 侧 socket 来源挂载并核对 Engine ID，恢复沿用原 Engine、镜像和模型策略。Windows 运行目录使用当前用户的 LOCALAPPDATA 或显式指定目录，校验 ACL、祖先替换权限和固定本地盘。Windows 归档文件使用刷盘后的原子发布，POSIX 保留目录 fsync。Windows 的目录元数据没有同等的非特权 fsync 保证。
- 独立审查覆盖执行所有权、子进程挂起窗口、ACL 继承及目录替换、Docker 挂载参数、诊断入口和竞争时创建共享父目录。按检视结果补齐外层生命周期 Job、Worker 启动自检凭据、ACL 祖先检查、CSV 参数和并发目录检查。

### 验证

基线为 a2fe55c3，候选为本次 worktree 差异。最终候选的源码构建指纹为 86e61fe57457d555afffdef1fbff997a，wheel SHA-256 为 e0c207903c5c1520736f5d80f3d30e500c19d973181a49d0a1cc4e05fea6fb72。环境为 macOS 27.2.1 arm64 / Python 3.13.18，OrbStack 提供 Linux arm64 Docker Engine。并发和内置完整题量验证使用前一候选 5069c7c55c5bf11ad9d3efd0fbb1b15c。最终候选修正连续会话模块导入顺序，补跑连续会话行为回归，并复验源码与仓外 wheel 一题的实际入口。

- 源码入口和干净仓外 wheel 入口分别执行当前 schema 3 的 SearchQA 配置。使用固定格式的一题题库和本地 HTTP 模型替身。自定义 YAML、实验输出和凭据目录包含空格或中文。真实 Docker 执行后两种安装方式均得到 Hard 1.0、1 题正确、6 Token。完成态恢复没有新增模型请求，预览、Harness 检查、读报告及完成态恢复在 PATH 中没有 Docker 的条件下通过。仓外 wheel 也以原样内置 SearchQA YAML 完成 32/32 个 Test 任务。使用固定格式的合成题库和本地流式模型替身，Hard 1.0，模型请求 32 次，恢复零新增请求。
- 持有准备锁时启动第二个 CLI 并取消。取消未创建 Broker 凭据，也没有发出模型请求。两个实验并发启动时产生相同 Broker 来源记录。两项任务进入请求阶段后，仅向一项发送 SIGINT，另一项评分完成，共享 Broker 继续运行。验证完成后无实验 Task、网关或网络残留。
- 真 Docker 进程隔离套件 3 项通过，独立核对 Task、网关和网络的回收。安装包回归 2 项通过。CLI、受管执行和 Broker 定向行为回归 68 项通过，连续会话行为回归 96 项通过。用真实 Docker 将已构建的 Broker 绑定到预期 ID 不一致的 socket 时，Broker 在监听前报错退出。Docker 端点模拟覆盖 Windows npipe、Desktop、Linux rootless 路径、远端拒绝与 Windows Engine 诊断。
- 首次尝试构建因运行沙箱禁止写入默认 Buildx 状态目录失败。改用一次性 BUILDX_CONFIG 后完成源码构建。当时另一个旧 Broker 集成套件失败，其中演进用例读取旧版 YAML，宿主替身的超时用例没有收到预期请求。使用当前 schema 的独立真实入口和容器内替身分别取得了上述证据。
- 执行中出现观测日志写入告警。正式归档完成，分数、Token 和恢复结果仍可读取。原生 Windows PowerShell 与 Docker Desktop、独立 Linux 宿主、真实模型、Windows 断电耐久和 Linux rootless Engine 实际运行未验证。实跑使用固定格式的合成题库。

复查时，从当前工作树重新计算的源码镜像指纹与最终候选一致。macOS 上重跑 CLI、受管执行和本机 Broker 测试 44 项，外部 Broker 契约及 Broker 行为测试 33 项，均通过。移除 Docker 所在目录后，源码预览和 MiniAgent 检查均通过，模型请求为零。复查未重新构建候选镜像或重跑 wheel 实验。

### 观测与 Broker 集成复查

在 macOS arm64 上使用 OrbStack Linux arm64 Engine 和本地模型替身。复查源码镜像指纹为 `817586d4f3ffe0c66363294712cc2575`。

一题真实 Docker 复现定位到基线和独立评估观测显式传入空 `attempt_id`。事件存储按字段约束拒绝了执行和判分的完成观测。修复后，无所属尝试的完成及复用观测省略该字段。有所属尝试的观测继续记录原标识，正式评估计划、用量与恢复身份沿用原合同。新增断言先失败，修复后通过。真实入口复跑得到 Hard 1.0、1 次请求、6 Token。执行与判分两条观测均落盘，基线和完成态恢复没有观测告警，恢复零新增请求。CLI 与观测相关行为回归 64 项通过。

Broker 测试改用 schema 3 的基线、演进及冻结迁移配置。宿主 Worker 走 loopback，容器模型网关走测试显式提供的宿主地址。在 macOS 环境用 `CORSI_TEST_MODEL_HOST=host.docker.internal` 和复查源码镜像运行 `tests/integration/sandbox/test_experiment_broker.py`，5 项通过。覆盖超时后的用量结算及迟到答案拒绝、GEPA 候选改善评分、完成态恢复零新增请求、冻结迁移及逐项资源回收。

此前的仓外 wheel 与并发取消证据仍对应前轮候选。原生 Windows、独立 Linux 宿主、rootless Engine 和真实模型仍缺少本轮实测。

### Recipe 编码与正式入口复查

当前基线为 `a2fe55c330d8994ac592a09b1f40fca1fd26e4a3`，复查后的源码镜像指纹为 `c8d8d847c95b02750724e4522c05a8af8cf71c46ecbbc2fa754d4213b47f7677`。

关闭 Python UTF-8 模式并将 locale 设为 C 后，旧 Recipe 读取方式在 UTF-8 中文注释处抛出 `UnicodeDecodeError`。现在由 YAML 解析器直接读取文件字节，配置解码独立于宿主默认编码。使用相同条件的回归已通过。Recipe、CLI、执行监督、本机 Broker 和报告读取测试共 83 项通过。

在 macOS arm64、OrbStack Linux arm64 Engine 上，使用缓存的钉住版本 SearchQA 题库与本地 HTTP 模型替身。从源码运行 `uv run corsi evaluate` 和从干净仓外 wheel 运行 `corsi evaluate` 均完成自定义 YAML 的一题 Test。配置、题库缓存、凭据和输出路径含空格及中文。仓外报告显示 1/1、Hard/F1 均为 100%、1 次请求和 6 Token。两种入口的完成态恢复均为零新增请求。以当前候选镜像重跑真实 Docker Broker 集成，5 项通过。

同一候选的仓外 wheel 也运行原样内置 `builtin:searchqa/baseline.yaml`。wheel SHA-256 为 `64d97b2d42af4f329729400769f5c44735417bd1c15c7a6407529385065221bb`。Test 完成 32/32，Hard/F1 均为 100%，累计 32 次请求及 192 Token。在 PATH 移除 Docker 后，同一安装的配置预览、MiniAgent 检查、报告读取及完成态恢复均成功，请求总数保持为 32。

原生 Windows PowerShell 与 Docker Desktop、独立 Linux 宿主、rootless Engine 和真实模型仍缺少可用验收环境。双实验并发及取消沿用前轮证据。

### POSIX Broker 凭据复查

在已确认设计范围内补齐本机 Broker 专属目录及凭据文件的权限检查。macOS 与 Linux 在使用已有 Broker 前检查属主、模式和链接类型，探测仍不创建准备锁。独立复查后，运行中 Broker 的凭据错误和网络就绪失败分别处理，未创建 Broker 的准备中目录仍可返回等待状态。

本轮候选源码指纹为 `d0ff7e45b9d8d670b266d4daadd93b99fe6ff9a89131b73651f91430bc4a8e16`。本地 Broker、环境与沙箱行为测试 39 项通过。负向回归覆盖诊断和固定身份恢复，拒绝开放权限的目录、认证文件、策略文件和凭据符号链接。诊断不创建锁，恢复在 Docker 启动前拒绝。

在 macOS arm64 + OrbStack Linux arm64 上，真实源码入口通过含中文和空格的自定义凭据目录运行 SearchQA 一题。将已有 Broker 的认证文件改为 0644 后，新实验在模型派发前拒绝。改回 0600 后，新实验成功。两次有效执行均完成 1/1、Hard 1.0，全部三次命令累计只有两次模型请求。同一候选从干净仓外 wheel 执行了同一权限场景，结果相同。两种入口均使用固定格式合成数据与本地模型替身。内置 32 题和并发取消证据仍对应前轮候选，原生 Windows、独立 Linux 宿主、rootless Engine 和真实模型仍未实测。

### 工作树独立复查与正式入口复验

复查覆盖基线 `a2fe55c330d8994ac592a09b1f40fca1fd26e4a3` 及工作树差异，包含未跟踪的凭据检查和测试文件。沿 CLI 核对宿主准备、锁与监督、Broker 装配、归档、用量和恢复。起始候选的定向行为测试 102 项通过。

只读诊断原先把断开的 `identity.key` 符号链接当成尚未准备。回归先复现该问题。修复后，探测在检查镜像前校验已有密钥，仅将缺失的密钥视为待准备。最终候选的本机 Broker 和环境测试 25 项通过，真实 `corsi doctor` 拒绝无效链接且未创建准备锁。

最终源码镜像指纹为 `53642fdec213ca264c1c9c22438e80ccadcd9b49260c3397fbcfeb7aa7c174b9`，wheel SHA-256 为 `6f2bea09b2eb83353f95d64cc7493cbe2d7389635c934e36b7da19bb2f0d110b`。在 macOS arm64、OrbStack Linux arm64 Engine、Python 3.13.18 上用已缓存的钉住版本 SearchQA 题库和本地 HTTP 模型替身复验。

- `uv run --no-sync corsi evaluate` 自动构建当前镜像并完成自定义 YAML 的 1/1 Test。干净仓外 wheel 通过 `corsi evaluate` 完成自定义 YAML 的 1/1 和原样内置 YAML 的 32/32 Test。三次运行的 Hard 和 F1 均为 100%，分别记录 1、1、32 次模型请求及 6、6、192 Token。配置、题库缓存、凭据目录和输出路径包含中文及空格。三次完成态恢复均零新增请求。仓外安装在没有 Docker CLI 的 PATH 中完成预览、后端检查、报告读取和完成态恢复。
- 两个实验同时到达模型端点并共享同一 Broker。向一个 CLI 发送 SIGINT 后以 130 退出，另一个以 0 退出且 Hard 为 100%。Broker 继续运行，本次 Task、网关和网络均已回收。另一次在等待准备锁时取消，未创建身份密钥，模型请求为零。
- 真实 Docker Broker 集成 5 项通过，覆盖超时后迟到用量与答案、演进及冻结迁移。按源码指纹计算标签并核对镜像标签后运行。此前两次使用了错误的手写标签，产生的 HTTP 503 未计入最终测试结果。试验创建的临时 Broker 和状态卷按身份核对后清理。

仍缺少原生 Windows PowerShell 与 Docker Desktop、独立 Linux 宿主、rootless Engine 及真实模型的现场验收。
