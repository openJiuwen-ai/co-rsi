---
id: F_20261114_1737_usage-budgets
title: 用量来源与预算降级实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-14'
updated: '2026-11-16'
designs:
- D-20261105-1420-call-metering
modules:
- src/corsi/kernel
- src/corsi/substrate
- src/corsi/adapters
files:
- src/corsi/doctor.py
- src/corsi/substrate/reporting.py
- tests/doctor/test_probes.py
- tests/integration/runtime/test_evaluation_outcomes.py
- tests/integration/experiments/test_experiment_output.py
- src/corsi/kernel/assembly.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/kernel/execution/worker_model.py
- src/corsi/substrate/metering/llm_meter.py
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/metering/agent_core_meter.py
- src/corsi/substrate/metering/external_agent_meter.py
- src/corsi/adapters/targets/harness/legacy.py
- tests/substrate/test_metering_contract.py
---

# 用量来源与预算降级实施

本特性固定组件的用量来源，并让预算只依据已持久化的可见事实停止后续工作；缺用量保留未知，缺必要价格时停用费用限额并报告原因。实现对应 S_06、S_11 及 S_15。本文从原第二批合并记录拆出，并唯一保留跨主题联合回归的批次数字。

## 1 范围与依据

方案依据：[D D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md)。当前契约：[S_06](../specs/corsi/S_06_call-metering.md)、[S_11](../specs/corsi/S_11_recipe-assembly.md)、[S_15](../specs/corsi/S_15_agent-components.md)。

用户要求依据设计实施用量与预算，并检视代码和同步文档。工作区为 corsi-batch2-design，开发基线为 `12cdf868`；保留原有文档及主工作区第一批未提交实现，没有跨工作区搬移代码。阶段派发规则见[阶段时限实施](F_20261114_1737_stage-timeouts-retries.md)；可信网关审计的采集与资源清理见[Broker 沙箱实施](F_20261114_1737_broker-sandbox.md)。

## 2 实际行为与开发决策

组件引用固定 gateway/external/none。模型客户端与 SnapshotHarness 声明 external，已核实的确定性判分和不提供模型用量的 Target 声明 none；未声明第三方组件默认 none。none 不把输出当账单，也不绕过其他调用已耗尽的预算。Target 与判分边界分别保存用量，无效输出、失败或 token_usage=None 仍保留可见消耗或 unknown。

缺 usage 只产生计量 WARN，Target 的 requires_usage 是独立输出契约。完整费用参与预算，不完整小计只用于展示。装配检查所需价格并持久化 recipe:cost-policy；费用不可用时报告配置限额、有效限额及忽略原因，即使未配置 token_limit 也允许启动。恢复使用捕获价格与原降级策略，不因外部价格补齐静默启用费用上限。

### 2.1 取舍与未采用方案

采用显式观测来源，拒绝根据一次响应是否含 usage 自动切换计量语义，避免运行身份随输出变化。缺用量保留未知，拒绝估算或填零；缺价格时明确停用费用上限，避免不完整小计造成虚假的金额保证。预算只使用 settled 事实，不预留在途额度，因此接受结算后可能超额的边界。

## 3 检视与修复

按 jw-review 核对调用来源、正式保存、恢复去重、输出失败和预算停止的因果顺序。没有运行格式化或静态检查；修复后重跑受影响行为。

| 问题 | 修复与复查 |
| --- | --- |
| Target 缺 usage 被无条件判失败 | 按 requires_usage 独立判断，增加 true/false 对照 |
| token_usage 或 usage 为 None | 保留 unknown，避免汇总崩溃；覆盖计量边界 |
| 新边界记录改变旧测试全局计数 | 区分 worker/target/grading 与 unmetered，保留预算及恢复断言 |
| 离线模型夹具未声明来源 | 显式声明 external，验证失败请求与重试仍计量 |

## 4 验证与联合回归记录

验证环境为 macOS arm64、Python 3.13，所有模型请求使用本地假服务，没有真实模型调用或用户实验。从 CO-RSI/v1_mvp 使用已初始化的 Python 执行 pytest，设置 PYTHONPATH=src:.；本地 HTTP 测试需排除代理变量。计量入口为 tests/substrate/test_metering_contract.py、test_llm_meter.py、test_external_agent_meter.py、test_evaluator.py，以及 tests/integration/test_evaluation_recovery.py、test_basic_operator_pipeline.py、test_native_agent_recipe.py。

下表保留原合并记录的实际批次结果。各批次跨越阶段、计量和沙箱，存在重复用例，不代表单一特性的独立测试数，也不能相加为总数。Docker 观察对象与证据限制由[沙箱验证章节](F_20261114_1737_broker-sandbox.md)维护。

| 批次 | 结果与处理 |
| --- | --- |
| 首增量联合回归 | 107 passed，107.82 秒 |
| 较大范围回归 | 610 passed、15 failed，360.30 秒；本机 SOCKS 代理使本地 HTTP 夹具在请求前失败，另有未声明计量来源及旧全局计数断言 |
| 容器与外部编辑相关 | 30 passed |
| MiniAgent、网关、原生适配器 | 20 passed、8 subtests |
| 跨层沙箱清理与执行器 | 25 passed |
| 失败组重验 | 49 passed、1 failed，168.14 秒；剩余断言未区分未计量判分，补充明确的 8 次判分断言 |
| 最终原生 Agent、计量、容器参数组 | 20 passed，47.69 秒 |
| 最新沙箱清理门禁、执行器、内核与评测恢复组 | 56 passed，76.95 秒 |

只对测试进程移除代理变量，没有修改用户代理配置。已发现的失败均经修复后复查通过；没有重新运行一次包含全部批次的总套件。拆分文档只重组已有证据，没有产生新的代码验证结论。

## 5 兼容与遗留

旧 Recipe 缺 metering 或新增组件默认字段时仍报告身份冲突，不自动迁移或重写原始事实；继续旧运行需使用匹配旧实现，新语义需新建 run。预算不预留在途额度，已经放行的调用可造成超额。

2026-11-16 合并时已将 doctor 的缺模型价格行为对齐为 WARN；公共装配保存费用降级策略，公共报告恢复该策略，不再漏报配置限额与有效限额。合并验证见下一节。计量设计已进入 active/in-development，保留原作者及真实评审状态。

## 6 主检出合并与交接审查

2026-11-16，将分支 `corsi-batch2-design` 的 `362246db` 合入主检出 `da2cc9b2`。保留双方 Runtime、输入资源声明及第二批阶段、计量、沙箱语义；文档冲突逐项合并，索引重新生成。源码以本次合并提交为候选，未重新运行 MiniAgent 或真实模型实验。

审查沿 Recipe 配置、装配、阶段派发、用量保存、报告读取和进程/Broker 清理链路进行，首先修复三项交接遗漏：doctor 对缺模型价格错误阻断；MiniAgent Broker 模式仍要求调度端提供网关密钥和本地 Docker CLI；只读报告未恢复已持久化的费用降级策略。Broker 模式的模型引用仍须存在，process 模式的凭据检查保持。价格文件损坏与缺模型报价分开处理，前者仍失败。

旧评估恢复测试改按 S_11/S_12 的强制预检契约断言：无凭据可读取报告；进入 resume_run 会拒绝；补齐原凭据后复用评估结果，不新增模型请求或用量。实验入口测试将三次确定性判分记为 unmetered，同时确认三次模型调用提供已知用量。

定向回归另发现 Agentic 嵌套执行仍写旧版空文件登记。外层 Runtime 读取进程身份时因此失败，无法发布 finished.json。修复改用现有 admission/register 协议，在外层范围接纳期间登记嵌套进程组身份，再运行 CLI。正常完成和外层超时都通过真实进程测试检查清理；存活断言使用 ProcessProbe，避免 macOS 上读取不存在的 /proc 而产生假通过。

本次合并的定向验证在 macOS arm64、Python 3.13 执行，使用本地 HTTP 替身和真实受管子进程。仅为测试命令移除代理环境变量；未运行格式化、静态检查或完整测试套件。

| 合并验证范围 | 实际结果与处理 |
| --- | --- |
| 调用链首轮（Runtime、评估恢复、Native Agent、Recipe、Experiment、计量与 Agentic） | 126 passed、4 failed、6 subtests passed；发现强制预检旧断言、判分计量旧断言及两项嵌套进程登记失败 |
| 修复后的 Agentic 全文件及 Experiment 启动/审计/报告/恢复用例 | 29 passed，36.50 秒；真实检查正常退出与外层超时后的子进程存活状态 |
| 修复后的冻结评估恢复用例 | 1 passed，13.17 秒；缺凭据拒绝恢复，补齐后不增加请求或用量 |
| 最终 doctor、执行器、进程范围、阶段时限、计量契约及 Broker/process/payload/MiniAgent 沙箱用例 | 93 passed，57.03 秒；含缺价格降级、报告恢复限额及 Broker 调度端凭据检查 |
| 文档与 Compose | 受管文档元数据、实际文件与相对链接检查通过；索引已重新生成；Compose sandbox profile 配置校验通过 |

测试批次存在重叠，不累加为独立用例总数。首轮失败已由对应修复后的定向用例复查，未重新运行全部首轮文件。

合并审查不替代独立人工安全评审。既有真实 Docker 证据只按原版本及环境保留，本次验证不扩展为 Windows/Linux 主机、完整发布镜像或实际模型服务的验收。
