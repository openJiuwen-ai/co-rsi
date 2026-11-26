---
id: D-20261105-1721-unified-cli
title: 统一命令行与显式评估设计
slug: unified-cli
status: superseded
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-05'
updated: '2026-11-23'
approved-date: '2026-11-05'
domain: tooling
modules:
- src/corsi/run
tags:
- cli
- evaluation
- reporting
scope: 既有 init/run/eval/report 四命令及本次 doctor 扩展、强制预检、显式评估隔离、只读报告和中断交接
related:
- D-20261105-1541-recipe-assembly
- D-20261114-1123-corsi-doctor
- D-20261105-1420-kernel-runtime
- D-20261105-1420-evaluation-engine
- D-20261109-1053-corsi-readable-experiments
type: D
files: []
archived-date: '2026-11-23'
---

# 统一命令行与显式评估设计

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- CLI 动作、显式评估与报告读取。[CLI、Compose、Doctor 与使用 Skill](../../active/D-20261105-1541-recipe-assembly/design.md#clicomposedoctor-与使用-skill)
- 显式评估用途。[任务准备与三分评估](../../proposals/D-20261105-1420-evaluation-engine/design.md#任务准备与三分评估)
- 报告读取与终态。[一次发布怎样确定完成](../../active/D-20261109-1053-corsi-readable-experiments/design.md#一次发布怎样确定完成)

本设计保留既有 init/run/eval/report 四命令职责及工程边界，并补充本次 doctor 扩展。行为契约由 [S_12](../../../specs/corsi/S_12_unified-cli.md) 维护；本文说明组件分工、持久化交接与验证设计，实际开发结果由 feature 记录。

## 1. 背景、目标与范围

当前已有 Recipe 解析和公共装配，但可运行的命令仍为 AlgoTune 专用入口。统一入口需要支持准备、恢复、显式评估和查看结果，同时保持 Recipe 为业务配置来源。

既有 `corsi init/run/eval/report` 四命令和等价模块入口的语义不变；本次新增 doctor 入口。算子注册发现、配置覆盖语言和 Markdown／CSV 导出由后续能力设计处理。旧场景入口保持兼容。

2026-11-14 增补 doctor 命令及 init/run/prepare 的强制 preflight 接线。检查体系由 [D-20261114-1123-corsi-doctor](../D-20261114-1123-corsi-doctor/design.md) 维护，本设计仅规定命令路由、输出和启动交接，不复制检查项目或进程终止算法。

## 2. 约束与确认依据

既有 init/run/eval/report 四命令的确认记录覆盖原职责及工程建议，包括显式评估 ID、手动 Gate 隔离、报告只读、退出码和取消交接。配置、预算和截止时间沿用已确认的 Recipe 与持久化运行规格，doctor 为本次扩展，其待决接口项见 §4.1。

本地调研参考 RSIHub d655429 的 init/run/eval 路由和归档报告，以及 FlashRSI 9e9e6b2 的 argparse、配置加载与命令函数分工。复用职责划分；具体实现采用本项目既有持久化与执行机制。

## 3. 总体方案与取舍

CLI 解析操作参数并调用公共服务。装配负责运行所有权和组件生命周期；显式评估由 Kernel 记录请求身份并调用评估引擎；报告从只读归档视图派生，不进入装配路径。

```mermaid
flowchart LR
    CLI[cli.main] --> A[公共装配 create/resume]
    A --> K[Kernel run / evaluate]
    K --> E[Evaluator 与受管执行器]
    CLI --> R[只读报告]
    R --> V[归档只读视图]
    E --> F[正式事实与产物]
    V --> F
```

既有 init/run/eval/report 四命令与本次 doctor 扩展统一采用标准库 argparse，不引入新的命令框架。保留 Recipe 单一业务配置来源，因此不采用 FlashRSI 的任意点路径覆盖。报告独立读取，而不复用可能补写记录的 Journal.get 或 resume_run。

## 4. 详细设计

### 4.1 命令、错误与输出

`cli.main(argv)` 返回整数退出码，包入口和 console script 共同调用。本节拥有命令退出码的目标映射，现行契约及后续同步归 S_12；Recipe 拥有配置错误分类，doctor 拥有检查状态，二者不重复定义退出码。

| 结果 | 命令退出码 |
| --- | --- |
| 明确完成；doctor 无失败且无 warn，或非 strict 下只有 warn | 0 |
| 运行/环境失败、必需检查 blocked、清理失败或终止未确认；doctor strict 下存在任意 warn | 1 |
| 参数或配置错误；与环境错误并存时配置错误优先 | 2 |
| 请求取消并确认受管执行停止 | 130 |

取消先停止新增工作并收尾；不能确认停止时按运行失败处理。无论配置错误优先还是发生取消，都须列出清理残留和未执行检查，不用退出码掩盖未确认状态。

操作调用期间普通输出导向 stderr，最终结果输出 stdout。文本和 JSON 使用同一结果对象。诊断对当前环境中的凭据值进行遮盖，不打印 Recipe 原文或客户端参数。report 不加载运行组件。

新增目标入口 `corsi doctor [--active] [--deep] [--probe-model] [--components] [--strict] [--format text|json]`。默认静态/环境检查只读，不创建业务目录、不下载、不调用模型、不主动创建进程；active 执行最小范围自检，components 执行最小范围自检、Recipe 组件校验和非侵入式适用环境检查；deep 才创建/删除测试容器，probe-model 才在费用提示后发一次最小模型请求。components 显式调用 Recipe 组件校验，属于第三方代码执行边界，不能称为默认只读操作。

doctor 接受互斥的 `--recipe PATH` 与 `--experiment PATH`；缺少配置时只给主机诊断，不声称特定配置可运行。本轮不新增独立 validate 子命令，使用 Skill 的 validate 动作通过 `doctor --components` 配合对应输入完成，复用 Recipe 同一核心。适用环境只使用 doctor 设计 §5.2 的默认只读检查项，不为这些检查启动外部命令行、拉取镜像或调用模型，不进入资源准备；未显式给出 deep/probe-model 时，对应主动探测保持 skip/warn。

doctor 默认 text，`--format json` 输出 JSON，两种格式使用同一结果对象；仅 JSON 模式要求 stdout 为单个可解析 JSON。诊断、进度、组件输出和模型费用提示走脱敏 stderr，凭据只展示变量是否存在。状态和检查 ID 引用 doctor 设计，退出码使用本节唯一映射。

### 4.2 公共装配与取消

create_run/resume_run 接受可选取消回调，并将其传递给准备阶段和 Kernel。准备调用沿用固定执行 ID、deadline 与恢复次数；收到取消后不开始新调用。已经完成的调用结果优先落盘，随后停止推进。

PreparedRun 增加显式 evaluate 方法，检查句柄生命周期后调用 Kernel 的持锁评估路径。CLI 操作在已有运行锁内执行，不额外创建调度循环。

init/run/prepare 的启动顺序统一为“数据 → 最小范围自检 → 组件 → 完整环境 → 资源准备”。最小范围自检是组件阶段前置条件，不另计阶段；数据校验通过后、组件校验前执行与 `doctor --active` 相同的短命子进程自检，完整环境检查在组件校验后执行。两部分共同构成启动 preflight，全部检查通过前不创建业务目录，包括 Experiment 外层目录。一条顶层命令只执行一次 preflight；experiment run 在自动 prepare 前执行，内部 prepare/init 不重复自检和组件导入，分别作为顶层入口的 experiment prepare/run 和 init/run 各执行一次。每次启动重新执行，不复用历史 doctor 结果，第一批不提供 `--skip-preflight`；恢复按保存输入和原身份检查，不重新准备已有正式资源。

最小范围自检必须证明可观察、可终止、可回收及清理完成；仅查询后端存在不能满足前置条件。进程范围与取消清理统一引用 [D-20261105-1420-kernel-runtime](../../active/D-20261105-1420-kernel-runtime/design.md) 和 [S_10](../../../specs/corsi/S_10_managed-execution.md)，不以 CLI 收到结果等同于进程已结束。

### 4.3 评估身份与用途

Kernel 在正式启动评估前保存由 evaluation_id、snapshot_id、split 构成的请求事实，配置身份由装配核对。持久化键对 ID 哈希，避免用户 ID 进入路径或内部阶段命名空间。内核已有评估计划及终态同样参与冲突检查。

EvaluationRecorder 在终态索引 metadata 中写入 invocation=manual。缺省值表示既有内核行为，旧记录保持可读。父本评分与优化历史排除 manual 记录；归档和报告保留全部事实。复用同一 ID 时恢复原输出和报告，不覆盖，不拼接其他评估结果。

Sealed 沿用最终版本限制。手动评估在首次演进之前也可执行 Train／Gate，截止时间来自 Recipe 身份；再次调用已完成评估直接返回原报告，预算耗尽不改变已完成结果。

### 4.4 报告读取与一致性

底座提供归档只读打开方式，复用现有记录、引用和产物校验。只读构造不创建目录，读取不执行 fsync 或修复，所有写入方法拒绝。允许读取有效前缀时，保存尾部偏移作为明确提醒；完整记录的语义错误不能当作暂未写完。

报告以一次加载的归档序列为边界，读取对应的已提交运行产物。根快照、运行终态、尝试和评估来自该序列，未提交产物不被补写或采纳。用量从正式 usage_recorded 事实汇总，避免从冻结的运行结束摘要漏掉后续手动评估开销。

## 5. 影响面与兼容

增加 CLI 与报告模块，扩展公共装配取消和评估入口，扩展归档只读模式及评估用途元数据。原有调用缺省行为不变；旧记录缺少 invocation 时仍作为原内核事实解释。现有场景入口继续工作。

doctor 增加新的命令能力，但保留既有 report 的只读和显式评估语义。启动入口新增强制预检会让部分环境错误更早返回；错误必须携带可行动原因。已将“既有 init/run/eval/report 四命令 + 本次 doctor 扩展”、默认 text/显式 JSON、退出码映射及上述 preflight 顺序同步至 [S_12](../../../specs/corsi/S_12_unified-cli.md)，本次修订 D，并将相关 Spec 同步为目标契约（待实现），仍待评审/实施，也不在 CLI 重定义 S_10 的结束保证。

## 6. 验证设计与通过条件

验证真实 console script 和模块入口，确认解析错误、非空目录、并发占用、准备恢复、完成运行幂等返回及固定截止时间。使用确定性模型和真实子进程，不依赖在线服务。

显式评估验证三种划分、未结束运行 Sealed 拒绝、同 ID 恢复、冲突、不同 ID 分别保存、计量累积及手动 Gate 不影响父本评分。报告在缺失可导入组件时仍可读取，读取前后核对文件内容和目录项不变，并测试尾部部分写入和中间损坏。

中断验证通过真实 SIGINT，检查退出码、子进程停止证据及已提交结果保留。完整回归覆盖原 Recipe、内核恢复、记录与基础算子行为。

新增验收从真实命令入口进行：默认 doctor 无业务写入和主动进程；active/deep/probe-model 各自只触发授权探测；text 默认可读且字段与 JSON 一致，JSON stdout 可解析，两种格式均无凭据；init/run/prepare 在配置及环境错误时不创建目录；doctor 成功后环境变化仍在启动时重新失败；记录数据、最小范围自检、组件、完整环境的调用顺序，断言组件前实际创建并回收自检进程，不能只查后端。组合配置错误、环境错误、strict、取消和清理残留，核对 0/1/2/130 与完整诊断。检查器细项沿 doctor 的 DOC-V01–DOC-V08，不另维护第二套验收清单。

## 7. 风险与限制

报告呈现某次读取时的已提交前缀，不能保证包含读取结束后新增的记录。可恢复状态以正式事实为准。受管执行的停止能力沿用当前 POSIX 实现；本轮平台验证限本机 macOS。

## 8. 评审与交接

2026-11-05，用户先确认职责划分，再确认工程细节。本文记录该已确认方案并进入开发；审批来源为当前会话，不推定额外评审身份。实现交给 jw-dev，完成后按 jw-review 核对契约、真实调用链和行为证据。

2026-11-14，用户对话确认第一批文档归属；本稿的设计补充为：本设计增量补 doctor 和强制 preflight 路由，保留原作者、active/in-development 状态和四命令既有行为。不新增批准记录；新增接口仍为设计目标，具体配置输入及 validate 入口已由随后对话确认，见 §4.1。

### 2026-11-14 接口确认

用户确认 doctor 使用互斥的 --recipe/--experiment，validate 动作由 doctor --components 承担，不新增独立 validate 命令。S_12 与 S_20 保存目标契约，本记录不表示命令已经实现。

2026-11-14，后续已将相关 Spec 同步为目标契约（待实现），仍待评审/实施；本次同步不表示批准。
