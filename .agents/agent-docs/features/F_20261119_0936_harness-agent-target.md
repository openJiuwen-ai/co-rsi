---
id: F_20261119_0936_harness-agent-target
title: Harness 资源声明与统一 AgentTarget
type: F
modules:
- src/corsi/agents
- src/corsi/adapters
- src/corsi/run
- src/corsi/adapters/targets/harness
- src/corsi/kernel
- src/corsi/substrate
files:
- src/corsi/agents/registry.py
- src/corsi/agents/components.py
- src/corsi/adapters/targets/harness/agent.py
- src/corsi/run/harness.py
- src/corsi/kernel/runtime.py
- src/corsi/kernel/state/journal.py
- src/corsi/substrate/storage/snapshot_store.py
- tests/adapters/targets/harness/test_harness_agent_target.py
- tests/integration/harness/test_jiuwenswarm_native.py
designs: []
design_note: 按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
---

# Harness 资源声明与统一 AgentTarget

MiniAgent 和 JiuwenSwarm 的新 Recipe 使用同一 AgentTarget。各后端包维护资源上限和候选加载方式。当前接入与权限契约见 [S_15](../specs/corsi/S_15_agent-components.md)。

## 从资源声明到快照执行

原来实验未提供组件声明时会回退到 MiniAgent 清单，而且组件路径解析拒绝 JiuwenSwarm 的一级 Skill 模式。现在准备阶段以所选后端随包声明为上限，再按 Experiment 的类别和具体文件生成 Scope。准备结果在初始快照保留生效声明，供资源迁移和报告使用。

快照写入继续由 Kernel 和 SnapshotStore 按实际差异检查 Scope。可选后端校验接收经合并的完整候选，发生资源加载错误时作为候选输出无效处理。评估阶段由 AgentTarget 物化指定快照并归档执行事实，两个后端的 runner 各自消费候选资源。

## 选择与兼容

保留独立的 Worker 注册项，JiuwenSwarm Prompt 示例使用 MiniAgent Worker。JiuwenSwarm 公开实验按 profile 准备种子，并通过 agent.yaml 保留显式资源选择。runner 兼容缺少 agent.yaml 的候选，按一级 Skill 正文发现资源。对旧 Recipe 保留原导入名和固定摘要迁移，以便沿用原快照及已完成评估。

未采用从候选清单授予编辑权限的方案。候选可编辑资源由可信包声明和实验 Scope 共同决定。JiuwenSwarm 固定配置仍随种子进入快照，resources profile 可额外声明 agent.yaml 的资源选择字段。

## 验证

- 离线检查覆盖 Experiment 的类别和精确文件路径、独立 Worker、候选差异权限、提示词和 Skill 调用边界、失败用量与归档。
- wheel 验证从解包后的安装目录找到两个后端的 runner、声明和种子。
- Linux x86_64 / Python 3.12 容器中，锁定版 JiuwenSwarm 配合本地 HTTP 测试端点通过 9 个原生进程用例，覆盖 A/B Prompt、候选 Skill 的受控读回、显式零 Skill、Worker、Experiment 到 Recipe 评估及恢复，以及取消、超时和进程清理。
- 基线代码写出的 MiniAgent 旧运行可恢复原快照和已完成评估。JiuwenSwarm 旧零 Skill 运行在受控 CLI 边界验证同样的恢复行为，评估记录未重写。
- 扩大回归得到 453 通过、15 跳过和 1 失败。ACE 的 `ACE original task input changed` 在主检出基线与候选均复现，属于现有评分问题。全量回归提前停止。
