---
id: S-38-swebench
type: S
title: SWE-bench 评估与双轨迹规约
author: longyongliu
author_email: longyongliu@huawei.com
modules:
- benchmark-integration
- harness-integration
files:
- adapters/benchmarks/swebench/data.py
- adapters/benchmarks/swebench/benchmark.py
- src/corsi/contracts/benchmark.py
- src/corsi/run/experiment_run.py
- src/corsi/adapters/shared/broker_task.py
---

# SWE-bench 评估与双轨迹规约

## 任务与评分

原生进程被 SIGKILL 且缺少终止回执时，重试要求进程及作用域已结束、Task 容器已删除、可信网关账单完整且无违规。已结算请求计入原执行。

原生进程报告超时并以 124 退出时，若进程及作用域均已结束、Task 容器已删除，且可信网关确认无请求和违规，可按原评估预算重试。

Experiment 通过 `benchmark.use: swebench` 绑定官方评分器。`benchmark.config.source: swebench_lite_v1` 按固定数据修订和配方中的实例名单准备切分。`local_manifest` 接受绝对路径或相对于配置文件的路径，规划和准备均核对清单的 SHA-256。Benchmark 将题面和实例身份作为公开输入，通过 `Task.execution_input.workspace` 交付基础提交和工作区工件回执，并持有参考补丁与官方测试字段。准备结果固定 `workspace.kind: git` 和 `result.kind: git_patch`。研究配方通过配置文件路径选择。

准备基础提交时，Git 拉取超时与其他可恢复网络错误共用最多三次尝试。耗尽尝试后报告提交和失败原因，且不发布工作区索引。

配方装配核对所选 Harness 的工作区入口。Broker 从可信存储核对工作区工件并只读挂载，Task 底座校验基础提交和初始状态，为本次执行准备私有可写副本。Harness 在指定目录按后端工具策略运行。JiuwenSwarm 的配置、日志和会话文件写入 checkout 旁的私有运行目录。Task 底座用独立 Git index 导出相对于冻结基础提交的补丁。Target 在结构化执行结果中关联实例身份并发布 `result_artifacts.git_patch`。Benchmark 按名称读取并核对补丁摘要，按官方评分入口要求解析 UTF-8 文本，再核对当前实例和官方报告。成功解析正式报告后记录 `resolved`，并单独使用可信网关账单计算 `tokens`。空补丁和未解决报告仍可产生零分。无法核验的报告按评分错误处理。

任务内容身份沿用同一基础提交和工件的历史表示，保证已有双轨迹证据可按原身份配对。显式工作区任务使用具备 `task_workspace_v1` 的 Broker 及当前工作区入口镜像。新 Recipe 在规范化时记录任务协议。旧 Kernel 归档沿用冻结的 Benchmark 和 Target 绑定及匹配的 Task 镜像。旧归档若在 Benchmark 准备前中断，首次准备仍生成旧版任务。旧记录由传输兼容层读取 `swebench_workspace`，并可用已保存的 `model_patch` 完成旧版评分。

双轨迹及先导报告从已评分执行轨迹读取停止原因，兼容通用 `workspace_stop` 和历史 `swebench_stop`。 [工作区停止事件](S-31-broker-lifecycle.md#git-工作区能力)

官方评分不调用模型。报告单独说明确定性评分的未计量记录，保留原始账本，并继续提示实际模型用量缺失和价格未知。

官方 Python 评分器请求 GitHub 固定提交的依赖文件时，优先读取可信工作区存储中已存在的 checkout。复用要求回执和归档摘要通过校验，归档 HEAD 与请求的完整提交一致，且目标为普通文件。依赖文件直接从归档读取。缺少可用 checkout 或文件时沿用网络请求及其重试规则。评分仍使用相同的冻结数据行、补丁和官方评分器版本。

官方 Python 评分器获取固定依赖时，单请求连接上限为 10 秒，读取上限为 30 秒。连接、代理、读取超时、HTTP 408、429、5xx、指定的 TLS 提前结束和依赖文件查找错误可在预算内重试。重试要求堆栈位于依赖准备阶段且本次尚未生成实例执行日志，保留已完成的 Target 补丁。评分器非零退出时记录退出码和异常类型。平台或模型错误仅在可信审计和清理证据满足相应条件时重试。非交互回合中断需要原生拒绝及回合失败事件、已完成结算的最后模型请求，以及原生进程、作用域和 Task 容器的清理证据。

JiuwenSwarm 的 SWE-bench Task 在 Broker 确认超时、容器以 137 退出且清理完成，同时所有 Chat 请求均以 `stop` 或 `tool_calls` 正常结束、用量完整且无网关违规时，可以在剩余恢复预算内重新执行同一题和候选。超时执行保留已结算的用量和失败记录，不进入官方评分。

正式配方共用同一组 24 道 Test 题及评估设置。组件组与 JiuwenSwarm 冻结基线比较，源码 AHE 组与共用源码环境、布局和初始资源的源码冻结基线比较。基线通过 `evaluate` 记录 `frozen-test`，演进通过 `run --audit-final` 对最终选中的候选记录 `test-audit`。正式成绩使用完整的官方 `resolved` 结果计算。正式配方的单次评估总时限为 16 小时，24 题各执行并评分一次的配置上限为 14 小时。评估与演进的截止时间继续约束重试。已提交报告保留原评估 ID 和结果。恢复复用已提交事实。已提交选版后再次选版须使用新运行。

正式 `test-audit` 已提交不完整报告时，可在同一运行对已选版本发起带 `recover_from` 的新审计。新审计延用冻结条件，复用已官方评分的逐题事实，仅对其余题再次发起执行。验分按审计的完整题集逐项核对来源与补评的执行和评分产物，并要求覆盖全部 24 题。

组件组默认串行编排的 Train 因设施失败停在未完成 Rollout 时，可显式接续该轮 Train。内核核对旧执行已结束，保留旧报告和用量，在同一运行按原计划补评未评分题。双轨迹组件接续沿用原 Recipe 绑定的 DSH 参考，完整 Train 反馈形成后继续该轮 Diagnose。

源码 AHE 在最终选版尚未提交时，可显式接续同一运行内某个保留版本已提交但不完整的正式 Validation。接续使用相同快照和冻结的 12 道 Validation，沿用正式评分与运行条件，保留原报告、评分及用量，只派发缺少官方评分的题。AHE 用完整的可比结果按原规则选版，随后对选中的版本发起 24 道 Test 的官方审计。

## 双轨迹证据

DSH Test 冻结基线沿用正式双轨迹配方的 DSH Target 配置和提示词，单独在父实验的 24 道 Test 题上生成官方成绩。

两个正式源码 AHE 配方启用独立 Validation 选版。双轨迹 AHE 的逐题诊断优先选择 DSH 通过且 JiuwenSwarm 未通过的题，并在题数允许时保留一个 JiuwenSwarm 通过样本。配对轨迹将空补丁、工具调用结果和官方评分作为独立字段记录，裁剪时优先保留动作和原始索引，并在空间允许时保留调用 ID。

DSH 子评估只执行父实验的 Train 题，并以子评估自己的 Test 切分保存成对参考。双轨迹 Diagnose 按题目、内容身份和重复编号配对已评分结果，从对应的成功执行和评分中提取补丁身份及原始工具事件索引。冻结 DSH 事件时为明确的测试调用及对应结果保留空间。DSH Bash 将工具回执与 Shell 退出状态分开记录。明确的非零退出和中止标记为失败。管道和复合命令的零退出码只记录 Shell 状态，测试结果留空。冻结已有归档时重新核对引用和产物摘要。比较报告使用已提交 Recipe 中的参考身份与逐题证据核对 DSH 子归档。仅有外部历史引用时，报告保留冻结身份，DSH 归档和含 DSH 的用量留空。Validation 用于比较与准入，父实验 Test 用于最终审计。

双轨迹配方通过 `trace_reference.target` 选择 DSH 镜像，并引用 `ANTHROPIC_BASE_URL` 和 `ANTHROPIC_API_KEY`。Messages 网关保留供应商路径前缀，并向其 `/v1/messages` 路由发起请求。

未指定外部连接时，DSH 子评估使用本机 Broker 的通用准备流程，预检核对 Messages 网关配置和调用上限。指定外部连接时通过健康接口验证认证、能力和上限。预检无需调用上游模型。使用历史参考归档时无需连接 DSH Broker。

源码 AHE 对照组可只使用 JiuwenSwarm 的 Train 证据。诊断按已评分重复记录官方使用的 `model_patch` 摘要、是否为空及有界摘录。正式编辑阶段在含诊断封装的 60,000 字符预算内接收逐题分数、补丁摘要与摘录、保留原始索引的短动作序列及调试报告。双轨迹组逐题提供各侧的分数、补丁摘要和动作索引。完整诊断证据保存在 `ahe-evidence`，逐题调试仍使用原有输入。

候选 manifest 必须逐一覆盖实际修改路径，校验在派发候选评估前完成。源码 Filter 发现指定的共享提示构造函数改动时，对候选派发一道与父本同条件的受管 Train 探测。可信网关将临时工作区身份从首条系统消息中归一化后记录摘要。探测的条件不一致、评估不完整或缺少可核对摘要时，分别报告原因并停止筛选。摘要相同则拒绝候选。

## 来源与署名

承接旧仓的 `D-20261128-0915-swebench-paired-harness`、`D-20261128-1152-swebench-trace-comparison-method`、`D-20261130-1611-swebench-source-evolution`、`F_20261128_0918_swebench_scoring_contract`、`F_20261128_1221_swebench_trace_comparison_method`、`F_20261130_1706_swebench-source-traces`、`B_20261128_1855_swebench-response-stream-recovery`、`B_20261201_1924_swebench-scorer-dependency-fetch`、`B_20261201_2034_swebench-dsh-messages-recovery` 与 `B_20261202_1350_swebench-noninteractive-round-recovery`。原作者均为 longyongliu（longyongliu@huawei.com）。
