---
id: F_20261119_1136_operator-library-ownership
title: CO-RSI 内置算子与 Worker 归属
type: F
created: '2026-11-19'
designs: []
design_note: 用户在聊天中确认目录归属、迁移顺序和验收路径。
modules:
- library/operators
- src/corsi/adapters/benchmarks/cannbench
- src/corsi/adapters/workers
- src/corsi/orchestration
files:
- AGENTS.md
- src/corsi/compatibility.py
- src/corsi/kernel/state/journal.py
- src/corsi/run/experiment_run.py
- src/corsi/agents/miniagent/qa.yaml
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
---

# CO-RSI 内置算子与 Worker 归属

本次实施以 8f7f667d 为基线。目录归属、消费者检查和验证入口由 [CO-RSI 贡献指南](../../../AGENTS.md) 维护。

| 迁移前的实现 | 维护位置与消费者 |
| --- | --- |
| EpochBatchSampler、AgentGate、历史摘要、资源检查和技能 Patch | Rollout、Gate、Experience、Filter 和 Optimize 对应阶段。SearchQA 基础 profile、注册表和 Epoch 回归分别核对装配与确定性。 |
| 原生方法、组件 RCA、资源演进 | 阶段策略归 Diagnose、Optimize、Filter。原生 Worker 能力及回执解析随 Worker，运行组装继续生成相应绑定。 |
| Agentic 诊断和优化 | 策略、交付内容和响应解释随阶段。Agent CLI、日志、工作区交接和产物扫描随 Worker。 |
| 连续会话 | 接续规则与 Optimize 输入输出归 Optimize。会话管理、驱动及子进程调度随 Worker。 |
| CANNBench 产品 | 既有领域策略由 `library/specialized/cannbench/` 直接供注册与配方装配。 |

## 历史运行

加载冻结 Recipe 和运行事实时，将已知旧算子地址解析为现行身份。实现字节只有位置变动时，摘要保持一致。运行仍校验冻结输入和实现摘要。Agentic 与连续会话的调用链调整形成新的组合摘要。归档记录及其文件字节保留。

## 验证

旧源码生成带 Epoch 绑定的运行，迁移后对同一运行执行 `corsi run --resume --audit-final --format json`。两轮候选、最终 Test 和 Archive 字节全部复用。使用真实 WorkSwarm Web 选取 SearchQA 演进并生成 YAML，CLI 展开结果与官方模板仅实验名不同。

| 验收 | 结果 |
| --- | --- |
| 仓外 wheel | 从 sdist 构建，核对算子、Worker 驱动、CANNBench 专用包和贡献指南的发行位置。独立安装执行基于 AlgoTune 配方的两次演进，Train 批次为 2、1，和旧源码的候选快照、Gate 裁决、计量与 Test 条件一致。 |
| 连续会话 | 源码与仓外 wheel 计算出同一内置 JiuwenSwarm 驱动组合摘要。会话策略和真实受管子进程的集成回归包含接续、失败和 Scope 拒绝。 |
| CLI 与兼容 | 之前已收敛的公开命令继续通过身份写入前中断、原 Recipe 恢复和退役命令回归。迁移兼容测试覆盖两个历史身份记录和冻结 Experiment YAML。 |
| WorkSwarm | 使用 JiuwenClaw 的 upstream/develop 跟踪提交 fdc28e35c0ad7bf3b7c6c0135254e78a1009daff。浏览器通过实际 Gateway 在 `local_runs/` 生成 SearchQA 演进 YAML。 |
