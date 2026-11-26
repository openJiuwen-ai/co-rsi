---
id: F_20261125_1634_workswarm-resume
title: WorkSwarm 执行状态与归档恢复
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- plugins/rsi-lab
- src/corsi/run
- src/corsi/kernel
files:
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- plugins/rsi-lab/frontend/dist/app.js
- src/corsi/run/run_format.py
- src/corsi/run/experiment.py
- src/corsi/kernel/state/journal.py
designs: []
design_note: 用户在任务对话中确认五项实施范围。
updated: '2026-11-25'
---

# WorkSwarm 执行状态与归档恢复

列表、首页和详情从执行观测与正式归档共同确定状态。流水线完成收尾后才进入终态。Lab 把终态用量保存在自己的状态目录，比较视图共享这一数值。查询出错时沿用最近可信显示，并保留本次观测错误。详情摘要与状态契约见 [S_04](../specs/rsi-lab/S_04_run-control.md)。

Experiment v3 从 `loop`、`orchestrator.config` 和算子绑定读取各自参数。WorkSwarm 将留空的尝试次数交给选择的预设，把显式尝试次数写入 `loop`。配置错误定位到当前契约的字段。入口及装配见 [S_11](../specs/corsi/S_11_recipe-assembly.md)。

恢复在原运行锁内核对格式、配置、绑定、调用输入和正式引用。旧源码摘要只影响内存中的身份视图，原字节继续由 Archive 核验。已提交调用通过稳定键复用，仍由执行回执和产物校验决定在途调用能否继续。格式及边界见 [S_22](../specs/corsi/S_22_run-record-migration.md)。

## 行为证据

- WorkSwarm 请求路由的真实 Docker 验收覆盖外部容器接管、停止和保留外部卷，以及调度进程受控中断和恢复。模型替身记录显示已提交调用 A 执行一次，未完成调用 B 执行两次。冷启动 Gateway 通过 Docker 观测确认执行状态。
- CLI、配置及插件回归覆盖 v3 字段拒绝、预设尝试次数、正常退出与最终计量、真零与未知、归档观测失败及 Gateway 重启。恢复使用受管进程和替身，旧摘要测试以可读的当前格式记录构造旧字段，并核对原字节。

复检返修将首次已结束与用量定格绑定到同一次成功读取。列表和详情先确认正常退出，再读取正式结果和用量。首次读取或同步失败时可继续刷新，旧缓存中的未定格状态也遵循此条件。读取成功但没有 Token 数值时，显示已结束和 —。

## 与 upstream/develop 的联调

在 `9084a0fa` 上重放本提交。兼容入口仍可从 `corsi.kernel.assembly` 导入，运行格式与所有权检查由 `run_format` 负责。新建时准备结束后进入宿主执行环境，恢复时先进入冻结 Recipe 的执行环境，再协调已保存的执行。RSI Lab 详情保留轻量树投影，列表与详情共享框架和 Agent 用量的合并规则，Overview 同步失败时呈现错误并保留上次成功缓存。

定向回归覆盖 CLI、配置装配、准备恢复、执行所有权、Lab 列表与详情、CANN 树投影及 Broker 协议。原生方法用本地 HTTP 模型替身覆盖生成候选、最终评测、迁移评测与恢复，进程 Worker 用例显式选择 `execution: process`。

真实 Docker Broker 使用本机 `corsi-corsi:latest` 和通过 `host.docker.internal` 访问的模型替身，完成 GEPA 基线评测、演进、最终评测、原运行恢复和冻结资源迁移。断言覆盖计量完整、恢复无新增模型调用及 Broker 资源回收。
