---
id: F_20261119_1959_release-closure
title: 生成 Benchmark、配方与发行验收收尾
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-19'
designs: []
design_note: 用户在会话中明确生成路径、正式配方、研究归档与发行范围、协议重写及验收步骤。
modules:
- plugins/rsi-lab
- src/corsi/agents
- docs
files:
- plugins/rsi-lab/tools/rsi_lab_dataset.py
- plugins/rsi-lab/tools/rsi_lab_dataset_structured.py
- src/corsi/agents/jiuwenswarm/jiuwenswarm.yaml
- src/corsi/agents/miniagent/miniagent-runtime.yaml
- pyproject.toml
- docs/concepts/design.md
---

# 生成 Benchmark、配方与发行验收收尾

WorkSwarm 生成任务包，并在注册表中分别绑定 `<slug>.data` 和 `<slug>.benchmark`。样本和目标目录分别保存，暂存环境带上生成配置所需的方法文件。自定义接入与结构化接入遵循同一落盘边界。JiuwenSwarm 和 MiniAgent 的公共 YAML 直接引用算法库现行实现。历史配置继续通过已有转换读取。

研究文件先按 Git blob 校验，再将 `RSI/` 和对应研究导航移出当前发行树。历史交接文档指向原始研究快照。两套直接服务 WorkSwarm 的 Skills 随 sdist 提供，仓库开发入口保留在完整 Git 检出。

## 首版发行交付链

| 节点 | 本次改变与证据入口 |
| --- | --- |
| 1. 官方案例与发行资产 | 整理官方示例、研究资源、发行文件及 WorkSwarm 双入口。 [首轮目录整理](F_20261118_1718_open-source-layout.md) |
| 2. 运行入口与目录拆分 | Experiment 配置和 Recipe 均可通过 `corsi run --output DIR` 启动。若准备过程在写入 Recipe 身份前中断，可以指定原 Recipe 和原输出目录继续准备。 [运行入口与恢复](F_20261119_1028_release-run-layout.md) |
| 3. 首版发行布局 | 划定评测实现、官方案例和研究配方，分别核对 wheel 与 sdist 的资源。 [首版开源布局](F_20261119_1618_first-open-source-release-layout.md) |
| 4. 发布前检视修正 | 按 `60ff12cc` 基线修正历史身份兼容及观测层归属，验证旧配置和恢复边界。 [开源布局审查整改](F_20261119_1648_open-source-review-followup.md) |
| 5. 适配器角色与发布根 | 将发布入口迁到 Git 根，核对旧 Recipe 适配器引用转换、WorkSwarm 和容器消费者。 [适配器与发布根迁移](F_20261119_1733_adapter-roles-and-release-root.md) |
| 6. 生成 Benchmark 与发行验收 | WorkSwarm 生成任务包并注册数据与评分入口，CLI 用生成的配方准备任务。评分器对已知正确和错误答案分别给出 1 分和 0 分。交付时核对历史研究归档，从解压的 sdist 构建 wheel，并在仓外安装、运行和恢复。 [验收证据](#验证) |

当前目录与安装步骤见 [架构说明](../../../docs/zh/explanation/architecture.md) 和 [安装指南](../../../docs/zh/how-to/install.md)。

## 验证

- 以确定性字段映射接入三条本地样本。插件走暂存、检查和应用，CLI 真实准备任务并展开新配置，评分通过注册表加载。三份切分的已知答案得 1 分，错误答案得 0 分。方法比较和跨数据集迁移实际装配现行模块与类，迁移采用同身份的冻结源夹具。
- 归档逐项对照 526 个 Git 条目，其中 `RSI/` 共 500 个。SHA-256 为 `baaabe56ff804e84c218c3cf538d4200a8dbac8a1b0bbee44df77f31e3aedced`。候选临时克隆确认无 `RSI/`，根开发规范引用的 Skills 和同步脚本均存在。
- 解压 sdist 后独立构建 wheel，并在仓外安装。内置案例可展开，使用本地模型替身完成演进、恢复和报告读取。已完成运行恢复时请求数保持不变。
- 插件、配方与历史兼容回归 154 项通过。恢复与计量定向验证 13 项通过，覆盖终态复用、本地结果补交、进程终止未知时阻止替代调用、晋升写入失败、取消与用量持久化失败。各场景见[候选生命周期与运行协议](../../../docs/concepts/design.md#提交失败与恢复)。
