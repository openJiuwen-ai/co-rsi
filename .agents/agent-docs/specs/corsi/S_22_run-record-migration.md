---
id: S_22_run-record-migration
title: 运行记录格式与恢复入口
type: S
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/run
- src/corsi/kernel
files:
- src/corsi/run/run_format.py
- src/corsi/kernel/assembly.py
- src/corsi/kernel/state/journal.py
updated: '2026-11-25'
---

# 运行记录格式与恢复入口

运行入口在持有 `run.lock` 时发布 `run-format.json`。标记记录 `schema_version: 1`、`record_format: recipe-v1-orchestrator` 和独立的 `framework_version`。恢复校验标记与 Recipe 身份，错误给出字段、期望值和实际值。无标记运行按当前 Recipe 身份结构校验。身份发布前中断时，调用方可提供原 Recipe 继续准备。

当前归档使用 Optimize 和 Filter 阶段以及 `orchestrator.operators`。已有当前格式记录中的源码摘要只在读取视图中省略，原记录字节和产物引用保持有效。恢复核对冻结绑定、输入、运行模式和归档引用。

运行在同一个目录内持有单一调度锁。已提交阶段由调用键和阶段输入确定，可直接返回已保存结果。在途执行的回执与所有权见 [S_10](S_10_managed-execution.md)，快照与产物完整性见 [S_02](S_02_snapshot-management.md) 和 [S_04](S_04_version-records.md)。
