---
id: F_20261125_1552_searchqa_initial_evaluation
title: 从同一 SearchQA 配方评估初始快照和演进结果
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/run, src/corsi/reports, examples/searchqa_harness]
files: [src/corsi/run/experiment.py, src/corsi/run/experiment_run.py, compose.yaml, tests/examples/searchqa_harness/test_baseline.py, tests/integration/experiments/test_resource_evolution.py]
designs: [D-20261125-1040-official-harness-integration]
---

# 从同一 SearchQA 配方评估初始快照和演进结果

本轮基于 `f58ffd28539447aa95cf5a88a9395bae6d97ccb6` 和前序四 Harness 的未提交工作树。Compose 默认命令与 CLI 教程改用同一演进配方。本阶段保留旧基线文件和内置名称。后续[配方整合](F_20261125_1621_official_examples_consolidation.md)移除了单独的基线文件，保留旧内置名称。依赖 `extends` 的旧配置仍通过显式迁移展开。

运行装配保留冻结源配方，由操作决定生效 Recipe。这样可以直接沿用已有冻结评测、准备发布和恢复流程。报告与自动配对按实际执行条件识别基线。运行与归档契约见 [CLI 规约](../specs/corsi/S_12_unified-cli.md#310-experiment-执行模式与最终留出) 和 [装配规约](../specs/corsi/S_11_recipe-assembly.md)。

## 验证

- 从本地 SkillOpt 固定数据缓存实际准备旧基线、新初始评测和演进三条路径。三份清单均通过 SearchQA 校验。20 个初始资源的内容及可执行位一致，9 个数据文件逐字节一致。Test JSONL SHA-256 为 `3611977d98901a44242f071b661b5295ec5a085dbc977314c429a3b4e9e08bcc`。
- 第一阶段 30 项定向回归通过。原生进程和回环模型替身验证两种配方各自从同一源创建独立评测和演进输出。初始评测仅派发 Test，Worker 装配与实例化探针均未触发。覆盖输入发布前中断、操作改写拒绝、恢复准备和已提交结果的复用。
- 第二阶段 50 项配置、正式 SearchQA 和配对回归通过。验证 Compose 默认命令解析到演进配方，生成与旧基线相同的有效评测参数。
- 最终 79 项 CLI、准备、旧组合、报告与恢复回归通过。历史快照按指定 ID 追加独立评估，重复调用复用结果，已选版本保持原值。对模型替身输出运行只读报告和比较，590 个文件的内容摘要一致。
- 仓外安装本轮 wheel 后，内置演进配方可以展开并编译初始评测 Recipe。

模型请求使用回环替身。本轮 Compose 验证覆盖默认命令解析，容器内的完整运行和真实模型成绩待验证。
