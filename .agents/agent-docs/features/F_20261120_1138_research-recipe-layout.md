---
id: F_20261120_1138_research-recipe-layout
title: 研究配方平铺与正式示例入口
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-20'
designs: []
design_note: 用户在会话中给出并授权五阶段迁移方案。
modules:
- src/corsi/run
- plugins/rsi-lab
- examples
- experiments
files:
- experiments/README.md
- experiments/harness-method-comparison/README.md
- experiments/transfer/README.md
- compose.yaml
- config/official_cases.json
- config/lab_method_defaults.yaml
- config/legacy_experiment_ids.json
- config/legacy/workspace_experiment_fragments.json
- src/corsi/run/experiment.py
- src/corsi/run/experiment_composition.py
- src/corsi/run/experiment_run.py
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_dataset_structured.py
- plugins/rsi-lab/frontend/dist/app.js
- pyproject.toml
---

# 研究配方平铺与正式示例入口

公开研究按问题平铺完整 V1 配方。Lab 直接使用所选配方。Compose 默认运行官方示例，并通过公共只读挂载读取宿主的研究配方。公开配方、应用兼容和 CLI 模式规则分别见 [S_11](../specs/corsi/S_11_recipe-assembly.md#374-正式配置与兼容范围)、[S_02](../specs/rsi-lab/S_02_harness-base.md) 和 [S_12](../specs/corsi/S_12_unified-cli.md#310-experiment-执行模式与最终留出)。

## 迁移决策

逐份盘点了旧研究树的 76 份 YAML，包含 46 个运行入口与 30 个片段。44 个运行入口对应的执行条件得到保留。两套 SearchQA 全量方法各有四份，按实际 Recipe 和数据计划合并为四份。两次 pilot 退役。SearchQA 全量和 HotpotQA 抽样补充配对基线，最后保留 40 份研究配方。全量 ACE、GEPA 显式声明原来由框架派生的三次上限，使冻结配置能够重新加载。

Codex 两份自检沿用原条件。JiuwenSwarm HotpotQA 保留原研究演进并另建零尝试、2/1/1 题的官方自检。V1 的可选 `mode` 及 `transfer_method` 保留旧 V2 入口的动作约束与来源方法核验。历史工作区按既有冻结配置继续恢复，Lab 在重新准备时解析等价入口或已知旧片段。产品方法默认值从研究配置移出，由 `config/lab_method_defaults.yaml` 维护。

## 验证

- 用正常装配入口逐一比对旧有效配置。核对全部新研究 YAML 冻结后可重读，并检查三种迁移协议的九条目标基线配对。
- Lab 行为测试修改了全量 ACE 配方的 batch size，直接启动仍用该 YAML。通用模板继续使用产品的 batch size 8。结构化数据集的独立基线经过离线准备，旧基线保留了覆盖值。历史结果读取和 dry-run 恢复不依赖原模板。旧 V2 基线用本地模型替身完成 Test，移除旧入口后恢复，前后只收到一次 Test 请求。
- Linux amd64 Compose 中装配了正式 SearchQA 与全量 ACE 研究配方。Codex 和 JiuwenSwarm 默认 doctor 通过配置与后端检查。JiuwenSwarm 装配结果为 HotpotQA 2/1/1。恢复公共挂载后，Compose 展开结果显示五个服务均继承研究挂载，两个后端的自检命令仍指向官方示例。使用现有 Linux amd64 镜像直接装配全量 ACE，读取到宿主修改后的批大小 13，模型调用次数为零。
- sdist 包含 40 份研究配方，wheel 包含五份官方 YAML。仓外安装检查内置配方及本地模型替身运行。Compose 检查使用临时环境，没有执行正式题库的真实模型评分。
