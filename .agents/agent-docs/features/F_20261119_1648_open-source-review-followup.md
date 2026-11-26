---
id: F_20261119_1648_open-source-review-followup
title: CO-RSI 开源布局审查整改
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-19'
designs: []
design_note: 用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。
modules:
- src/corsi/kernel
- src/corsi/migration
- src/corsi/substrate/telemetry
- docs
files:
- src/corsi/compatibility.py
- src/corsi/kernel/assembly.py
- src/corsi/migration/library_layout.py
- library/operators/optimize/agentic_mutator.py
- docs/ARCHITECTURE.md
- docs/images/architecture/runtime-architecture.svg
- docs/install.md
- docs/usage/cli.md
- docs/development/operator.md
- docs/concepts/design.md
---

# CO-RSI 开源布局审查整改

本轮以 `60ff12cc` 及其工作树为基线，保留 Git 根位置，在 `CO-RSI/v1_mvp/` 交付架构、代码和文档整改。

## 实施

- 退役术语迁移涉及的源码摘要、Agentic 摘要和 RRSI 身份映射。保留旧配置字段、模块名和报告读取。独立的六阶段格式转换保留既有规则，缺少匹配实现身份的旧归档会拒绝续跑。当前契约见 [S_22](../specs/corsi/S_22_run-record-migration.md)。
- 日志、脱敏和观测流移入 `substrate/telemetry/`。CLI、内核、Worker、报告和受管事件消费者同步迁移。环境预检继续由 `doctor.py` 提供。职责见 [S_14](../specs/corsi/S_14_runtime-logging.md)。
- 新增产品架构说明和运行路径图。安装指南说明三个检查各自的成功条件。CLI 指南按用户遇到的中断场景组织恢复命令。开发指南用实际改写的一轮 Select 展示稳定 key 和恢复记录。

## 验证

迁移与字段兼容组 53 项通过。日志、正式事件、子进程事件、CLI 和同版本 RRSI 恢复组 72 项通过。对同一个迁移前的 CANNBench stub 归档，退役映射前后 CLI 报告完全相同。新版续跑明确因实现身份变化而被拒绝。提取开发指南中的代码运行，将进程在 Select 提交后、整轮结束前中断，恢复复用同一逻辑调用。归档只有一次 Select 开始记录，Rollout 未派发。

sdist 和 wheel 已构建并检查实际文件。仓外安装的 wheel 通过 CLI 启动、MiniAgent 本地资源检查和 SearchQA 配置展开。这些检查使用本地环境和确定性测试组件，未调用外部模型。
