---
title: 持久化执行与中断恢复方案
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
type: D
id: D-20261105-kernel-runtime
modules:
- kernel-runtime
files:
- src/corsi/kernel/runtime.py
- src/corsi/kernel/state/journal.py
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/substrate/storage/archive.py
- src/corsi/substrate/storage/_archive_storage.py
sources:
- id: D-20261105-1420-kernel-runtime
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: b5656130da1a127946cab89ede24215be3d11a0c
- id: D-20261117-1138-durable-concurrency-events
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: b2e61b31f675b6ccf87614cacd438e17c11658fc
- id: F_20261117_1149_durable-concurrency-events
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: b1f86f08703dadde6aed4741e7f362019c2403de
- id: B_20261123_1733_coding-standards-runtime-semantics
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 80e7aa7504d34a0b29517521ee765821de5984cb
---


# 持久化执行与中断恢复方案

内核为每个逻辑调用保存输入、实际执行和提交结果，使编排在中断后能够继续同一次尝试。底座管理资源、隔离、计量与证据。

[快照提交](../../specs/S-02-snapshot-management.md) · [已提交事实](../../specs/S-04-version-records.md#73-完整调用终态) · [并发后处理与恢复](../../specs/S-07-kernel-runtime.md#72-停止与恢复)

## 代码入口

以下从仓库根目录定位本模块的主要实现：

```text
.
├── src/corsi/kernel/runtime.py
├── src/corsi/kernel/state/journal.py
├── src/corsi/kernel/execution/supervisor.py
├── src/corsi/kernel/evaluation/managed.py
├── src/corsi/substrate/storage/archive.py
└── src/corsi/substrate/storage/_archive_storage.py
```

## 受管调用与候选提交

以默认演进的 Optimize 为例。编排以尝试、阶段和阶段内位置建立稳定调用 key，受管运行时绑定输入并登记执行。调度器管理并发槽，正式执行受截止时间和预算限制。逻辑调用可对应多次物理执行，每次执行各有身份和结束证据。并发组按原输入位置消费结果，完成顺序可以不同。max_operator_calls 限制逻辑调用，max_active_workers 限制实际执行。Rollout 的算子执行结束后，框架评估可以独立获得实际执行额度，逻辑调用继续保留，直到后处理和提交都结束。 [内核](../../../../src/corsi/kernel/runtime.py) · [调度器](../../../../src/corsi/kernel/scheduling.py) · [编排运行时](../../../../src/corsi/orchestration/runtime.py)

底座从父快照构造可见视图，为编辑器提供临时工作区。Scope 统一解释可见、可写和排除路径。执行结束后重算实际 Diff，验证增删改，再将合法改动和父本隐藏文件组合成完整候选。快照保存、阶段提交和晋升是独立边界。用实际 Diff 作提交依据可约束通过不同工具产生的写入。 [快照](../../specs/S-02-snapshot-management.md) · [Scope](../../specs/S-03-surface-permissions.md)

### 异步调度

`Coordinator` 统一调度同步批次和异步句柄。同步批次按输入顺序收集结果，异步等待按调度器确认的完成顺序选取句柄。两种入口共用执行前的停止检查和监督器。

候选评测将 episode 批次交给调度器。父评测等待子批次时让出调用槽位，episode 逐项经过容量和执行约束。受管回调同步等待子调用时也会让出所占的槽位，子调用结束后重新取得容量。编排器取得已完成的句柄后决定是否提交后继步骤。监督器先观察到取消时，仍在结束证明和原执行身份核对通过后读取 Worker 已写入的回执，沿原记录结算用量。调度器将已请求取消的句柄收为取消终态。

### Optimize 历史反馈

Optimize 复用 HistoryService，通过受管 Python 进程的查询桥接访问已提交的候选摘要和公开 Train 反馈。调用开始时以逻辑调用 key 保存归档序号。每次查询都先核对证据用途，再投影允许的字段。候选的编辑基线和搜索状态不影响既有 Train 反馈的查询权限。

`NativeOptimize` 将同一查询端口交给受管 AgentClient。LiteAgent 容器 Worker 在编辑时使用平台工具按需查询。Broker 通过本次编辑执行的请求和响应文件转递消息，原受管算子进程继续调用 HistoryService。算子查询和 Worker 查询消耗同一预算。

## 隔离、资源与计量

Scope 贯穿视图和提交。进程档使用受管进程和限定载荷，容器档由可信 Broker 管理容器、网络与模型网关。隔离条件不足时按配置报错。执行器先确认实际执行结束，调用方保存应留的产物，再回收临时工作区。 [沙箱](../D-20261114-sandbox/design.md) · [受管执行](../../specs/S-10-managed-execution.md)

请求上限控制单次模型调用，运行硬预算控制后续派发，方法可以另有评测次数阈值。已放行的请求仍须收尾，保存已知用量、部分响应和失败证据；缺计量时保留未知标记。取消、预算耗尽和截止时间保留各自的终止原因。 [计量](../../specs/S-06-call-metering.md)

## 执行事实、事件与运行日志

| 记录 | 来源与消费者 |
| --- | --- |
| 输入身份、执行开始和结束、产物引用、阶段和尝试终态 | 内核与正式归档保存，恢复和候选谱系从这里重建。 |
| 调度、子进程、容器与模型事件 | 底座校验来源并关联调用及执行身份，进度可以解释等待、运行和收尾。 |
| 诊断日志、stdout、stderr 与 SDK 轨迹 | 日志层按调用范围归集与脱敏，供诊断和展示。 |

主进程把正式事实写入 archive.jsonl，Journal 保存冻结输入、状态和待核对产物。Worker 上报的过程事件携带 run、call 与 execution 身份，执行器按授权核对，并在结束时尝试收集剩余事件。观测流可分段保存，日志发布失败时恢复仍依据正式执行和提交记录。 [归档](../../../../src/corsi/substrate/storage/archive.py) · [版本记录](../../specs/S-04-version-records.md) · [日志](../../specs/S-14-runtime-logging.md)

## 中断恢复与记录迁移

一道题的 execute 已提交、grade 尚未完成时，评估器读取已保存输出并继续判分。若进程随后中断，恢复先取得运行所有权、核对冻结配置与旧执行结束证据，再检查阶段结果。已提交且身份匹配的调用复用；产物存在、提交缺失时按受管协议核验；旧执行未结束或状态不确定时阻止重复派发。可重复的请求仍可能物理重试，例如远端已处理但回执丢失。下游 Gate 从原报告继续，只有正式接受事件才使候选进入可选集合。 [恢复](../../specs/S-07-kernel-runtime.md) · [评估](../D-20261105-evaluation/design.md)

跨阶段证据从成功提交的生产调用读取。恢复先按照原调用键解析具名产物并核对摘要，再交给消费者。这样一次 ACE 反思已提交而 tally 尚未开始时，可以从原反思继续。方法规定谁需要证据，底座保存可核对的生产身份和内容。 [受管产物与可见性](../../specs/S-10-managed-execution.md) · [方法证据交接](../D-20261116-orchestration/design.md)

旧运行继续受原实现身份和已提交事实约束。当前打开入口核对格式标记及 Recipe 身份；不支持的结构直接拒绝，不在恢复时自动迁移旧记录。配置别名由装配解释，已冻结运行的兼容由迁移与恢复协议决定。 [记录迁移](../../specs/S-22-run-record-migration.md) · [装配](../D-20261105-recipe-assembly/design.md)

验收应核对评分失败后 Target 的实际执行次数、终态提交前后的调用身份，以及越权 Diff 和旧执行未确认结束时框架如何保护状态。


## 行为契约与经验

- [演进运行与恢复规约](../../specs/S-07-kernel-runtime.md)

## 来源与署名

以下为迁移前的文档标识与原署名。源文件正文可在 Git 基线 `4eff5b388bec85faad22ac7a0c592ba98893db25` 追溯；也可用 `git show <sources.git_blob>` 读取对应原文；本页描述当前机制，历史验收不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `D-20261105-1420-kernel-runtime` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `D-20261117-1138-durable-concurrency-events` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `F_20261117_1149_durable-concurrency-events` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `B_20261123_1733_coding-standards-runtime-semantics` | zhangzhongteng | zhangzhongteng1@huawei.com |
