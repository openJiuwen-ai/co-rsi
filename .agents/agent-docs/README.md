---
title: Co-RSI 模块地图
type: reference
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
---


# Co-RSI 模块地图

按独立职责与维护边界定位模块，从 D 查阅所属 S 和有长期价值的 N。D 说明当前设计；S 按独立逻辑规定当前行为保证；N 保存取舍、隐蔽根因及可复用恢复经验。日常实施和测试流水由 PR、代码、测试及 Git 历史承接。

```mermaid
flowchart LR
入口与配方 --> 编排与算子
编排与算子 --> 运行内核
运行内核 --> 评估与Harness
运行内核 --> 执行与沙箱
运行内核 --> 快照与记录
快照与记录 --> 运行视图
运行视图 --> RSILab
```

| 模块 | 独立职责 | Design |
| --- | --- | --- |
| `benchmark-integration` | 数据解释、任务准备和评分适配 | [Benchmark 接入](designs/D-20261105-benchmark-integration/design.md) |
| `sandbox` | 执行档位、Broker 资源和可信网络 | [沙箱](designs/D-20261114-sandbox/design.md) |
| `managed-execution` | 物理调用、结束证明与恢复查询 | [受管执行](designs/D-20261105-managed-execution/design.md) |
| `rsi-lab` | 用户工作区、原生会话、作业控制与结果展示 | [RSI Lab](designs/D-20261123-rsi-lab/design.md) |
| `kernel-runtime` | 调用调度、阶段提交和恢复 | [运行内核](designs/D-20261105-kernel-runtime/design.md) |
| `recipe-assembly` | 解析 Experiment 与 Recipe、绑定实现和冻结输入 | [配方装配](designs/D-20261105-recipe-assembly/design.md) |
| `evaluation` | Train、Validation 与 Sealed 的执行和反馈隔离 | [评估引擎](designs/D-20261105-evaluation/design.md) |
| `orchestration` | 安排阶段、绑定算子与提交方法状态 | [演进编排](designs/D-20261116-orchestration/design.md) |
| `harness-integration` | 注册 Target 与 Worker、装载候选资源和后端环境 | [Harness 接入](designs/D-20261125-harness-integration/design.md) |
| `run-views` | 从正式记录生成报告、进度和比较视图 | [运行视图](designs/D-20261109-run-views/design.md) |
| `paper-refinement` | 论文候选、编译、双向盲评与领域准入 | [论文优化](designs/D-20261112-paper-refinement/design.md) |
| `snapshot-storage` | 双线内容寻址存储、受限工作区、租约与引用保护 | [快照存储](designs/D-20261105-snapshot-storage/design.md) |
| `scope` | 文件可见性、只读优先级与实际差异约束 | [Scope 权限](designs/D-20261105-scope/design.md) |
| `run-records` | 版本、尝试、正式事件与关联产物的持久化 | [运行记录](designs/D-20261105-run-records/design.md) |
| `metering` | 物理调用用量、价格快照与预算保护 | [调用计量](designs/D-20261105-metering/design.md) |
| `observability` | 过程日志、事件关联与脱敏 | [运行观测](designs/D-20261105-observability/design.md) |
| `run-entry` | CLI、运行准备、格式识别和恢复入口 | [运行入口](designs/D-20261105-run-entry/design.md) |
| `doctor` | 声明式资源检查、主动探测与启动前校验 | [环境预检](designs/D-20261114-doctor/design.md) |
| `operator-library` | 通用与算法专属阶段策略、领域任务函数 | [算子策略库](designs/D-20261105-operator-library/design.md) |
| `cannbench` | 固定算子源码、官方评分、受管探针与准入 | [CANNBench 产物优化](designs/D-20261109-cannbench/design.md) |
| `werewolf-arena` | 游戏状态、玩家会话与多角色候选评估 | [狼人杀场景](designs/D-20261123-werewolf-arena/design.md) |
| `host-runtime` | 选择、启动和复用本地或外部 Broker | [宿主运行环境](designs/D-20261124-host-runtime/design.md) |

D 使用 `D-YYYYMMDD-<module>` 目录，S 使用全局唯一编号的 `specs/S-NN-<topic>.md` 平铺，N 使用 `N-YYYYMMDD-<topic>.md` 平铺，通过 `modules` 与相关 D 关联。日期表示首次建立日期，普通修订不改名。模块内部的源码分布见各 D 的实现入口。旧阶段目录、F/B 分类和 INDEX 已收敛；原文标识及署名在承接文档保留，历史正文由 Git 追溯。研究条件与实验结果仍由[方法比较研究](../../docs/research/harness-method-comparison/README.md)维护。

文档写作与只读校验见[维护规则](../skills/corsi-doc-writing/references/document-metadata.md)。
