# 配置与执行规则

本文件说明通过 CLI 运行实验所需的配置、权限和恢复规则。与同目录的运行检查表配合使用即可完成常规运行。

## 配置与准备

CORSI_ROOT 指目标仓库根目录，平台代码位于该目录。使用该项目已初始化的 Python 环境，并使平台的 `src` 与平台根目录进入 `PYTHONPATH`。当前 Python 范围为 >=3.11,<3.14；按所选后端安装依赖。

Experiment 将 benchmark、harness 和方法配置转换成数据计划、资源与 Recipe。Recipe 直接绑定组件；优先复用已有配置，具体字段以所选实现和 CLI `--help` 为准。

- Recipe 使用 `schema_version: 1`，包含 name、target、scope、operators、evaluation。Target、Benchmark、Worker 通过 `{module, name, config}` 引用；算子也可使用 `{use, config}`，每个绑定选择一种形式。
- 保留 select、rollout、diagnose、optimize、filter、gate 六阶段绑定。普通演进路径在 `max_attempts=0` 时仍执行 Gate baseline。
- 相对资源路径由组件按配置位置解析。准备流程先校验数据与组件，再检查环境并准备资源。数据下载和模型调用属于后续资源准备或执行阶段。
- Target 与 Worker 分别核对模型、输出上限、超时和计量配置。凭据由实现支持的环境变量传入，记录凭据变量名。

## 权限与输入

Scope 控制候选文件的可见性和可修改范围：NoAccess 不提供内容，Readonly 可读，Editable 可读可改。重叠规则按 NoAccess > Readonly > Editable 处理，未匹配路径不可见且不可修改。新增、删除与重命名也需授权；进程与容器隔离由执行后端提供。

答案、隐藏测试与私有判分文件留在评分侧。实验配置只声明组件支持的输入；缺输入、缺凭据和组件配置错误分别处理，按组件声明定位输入并修复当前后端配置。

## 并发、取消与恢复

并发配置位于 `loop.concurrency`：`max_operator_calls` 限制同时推进的算子调用，`max_active_workers` 限制活跃执行 worker，均为正整数。提高上限只是允许更多工作重叠，实际并发取决于编排是否派发独立调用。父执行等待子评估时可让出执行名额，活跃 worker 数按调度记录统计。

恢复沿用原目录、冻结配置、实现身份、资源、累计用量和原截止时间。框架依据已提交的调用结果及执行记录继续工作。

- 取消后停止新派发，并等待框架确认受管执行结束。出现 `ExecutionUncertain` 或归属不明的残留时保留目录和证据，解决执行归属与结束状态后再继续。
- 旧结束记录缺证明时由框架复查实际状态。身份冲突、清理未知或复查失败时报告原因，由框架完成身份与结束状态检查。
- 改变实现、行为配置、数据或价格策略时使用新目录。恢复保留原时限与预算，未完成调用按重试条件处理。
- 容器模式需要相应 Broker、镜像和网关许可。镜像与网关的主动探测按运行检查表执行。

## 结果与过程记录

`archive.jsonl` 引用正式调用、评估、用量与运行期记录；`observability/events-*.jsonl` 保存过程事件。调用与执行标识用于关联两类信息。过程事件用于解释进度，正式结果用于判断完成情况和恢复。

只读解释优先使用 CLI report 或已有 Experiment 报告。正式结果与过程记录的完整性分别核对；`run:finished` 表示已有终态，仍需读取 reason、评估覆盖率及用量完整性。

## 需要追溯实现时

常规操作按本 Skill 执行。出现配置拒绝、恢复身份冲突或报告字段差异时，再定位目标仓库中的相关代码。

| 问题 | 平台内源码入口 |
| --- | --- |
| CLI 参数、退出码、doctor | `src/corsi/cli.py`、`src/corsi/doctor.py` |
| Experiment 准备、运行与恢复 | `src/corsi/scenarios/experiment_run.py` |
| 配置、执行与调用恢复 | `src/corsi/kernel/recipe.py`、`runtime.py`、`execution.py` |
| 统一事件和持久化 | `src/corsi/substrate/run_events.py`、`src/corsi/kernel/journal.py` |

源码与本文不一致时报告具体字段和行为，先解决影响当前操作的差异。
