---
name: corsi-adapter
description: 为 CO-RSI 接入或修改 Target、Benchmark、Worker 适配器；用于用户要求新增或修复适配器、核对真实后端响应、选择最小模板的场景，通过配置复用、离线契约测试和真实调用提供接入证据。
---

# CO-RSI 适配开发

先确认目标仓库中的当前协议和可复用组件，再决定是否需要新增适配器。读取 [常规接入与运行规则](references/contracts.md) 确认配置、权限和生命周期；模板位于 [assets/templates](assets/templates)，运行测试时直接使用这些资产。接入真实后端时再读取 [接入检查](references/integration-checks.md)，核对用量、失败语义和冒烟调用次数。

## 工作边界

输入是目标仓库、适配器角色和协议。输出是实现、配置、参数交接表、离线证据和真实后端证据。无法执行的验证明确标为未验证。不得从字段名推断缓存语义，也不得把冒烟值当永久上限。

缺少真实调用的模型或预算授权、清理未确认、运行身份冲突时，停止相关执行并询问用户。参数来源、真实响应样例和五段验收（离线、真实调用、评分、用量、清理）要求见 [接入检查](references/integration-checks.md)。

## 接入范围与完成条件

按 [CO-RSI 架构索引](../../../docs/zh/explanation/architecture.md#模块索引与扩展位置) 确定代码位置。先识别外部能力的接入点，再按对应阶段查找使用该能力的算子。

开始时从用户目标确定交付入口。Recipe 接入通过 module/name/config 引用实现，完成接口、装配和真实调用验证即可；Experiment 接入还须让 benchmark/harness 名称可发现，并完成数据准备、资源准备和生成 Recipe 的整条链路。用户要求通过统一 Experiment 入口准备和运行时，不能以 Recipe 冒烟通过代替完成。目标未指明入口且会影响实现范围时，先说明两种交付差别再确认。

可在独立仓库副本中完成注册、装配和验收，无须直接修改主工作区。先核对任务允许修改的范围。如果 Experiment 接入所需的框架文件不在范围内，明确报告缺口。不得在未说明的情况下改为 Recipe 交付。具体流程见 [接入检查的 Experiment 接入全流程](references/integration-checks.md#experiment-接入全流程)。

## Harness 接入

文本 Harness 共用 `corsi.adapters.targets.agent_target:AgentTarget`。在 `corsi/agents/<backend>/` 提供 `resources.yaml`、种子准备和 `runner.py`。登记资源声明和任务运行入口。只有后端提供 ask/edit 能力时才登记 Worker，Experiment 可另选 Worker。具体接口和候选加载验证见 [Harness 装配与执行](references/integration-checks.md#experiment-接入全流程)。

## 接入步骤

1. 区分 Target 执行、Benchmark 准备/判分和 Worker 模型职责，确认超时、输出、任务身份及所需能力。复用时核对 Target/Worker 角色和接口；同名后端不表示两种角色均已支持。复用已有实现能满足需求时只修改配置。
2. 将模板复制到目标仓库可导入的模块目录，按实际协议修改实现及 module/name/config。Target、Benchmark、Worker 不要求算子 use 注册；Experiment 接入还需按下述全流程完成注册、准备与装配，不能只增加名称登记。
3. 在模板所在目录运行 `PYTHONPATH="$PWD:$CORSI_ROOT/src:$CORSI_ROOT" python -m pytest test_adapter.py`。此命令适用于模板的顶层模块布局。若实现引用为 `my_adapter.target`，PYTHONPATH 还须包含 `my_adapter/` 的父目录；源码检出运行 CLI 时同时包含项目 `src/` 和项目根目录（用于 `library` 和 `adapters`）。CORSI_ROOT 指目标仓库根目录，使用其已初始化 Python 环境。模板 Target 读取快照中的 answer.txt；测试自动创建种子目录，不需要在线服务。
4. 检查 recipe_min.yaml 的路径，创建明确的种子资产后运行 `python -m corsi doctor --recipe recipe_min.yaml --components --format json`。配置、环境或清理未确认时停止，按检查 ID 处理，不自动换后端或重试未知进程。
5. 使用独立目录执行 `python -m corsi prepare --recipe CONFIG --output DIR`，再执行 `python -m corsi evaluate --output DIR --snapshot SNAPSHOT_ID --split train --evaluation-id EVAL_ID`（或使用 `--split val`），最后执行 `python -m corsi report --output DIR`。SNAPSHOT_ID 取 prepare 后的实际快照，EVAL_ID 标识本次评估；需要演进时才选择 `run`。`run` 即使 `max_attempts=0` 也会先评估 Validation 基线，须计入真实调用预算；只需单题接入冒烟时优先显式 evaluate，并确认该 split 的题数与 repetitions。模板为离线协议示例，真实后端冒烟须明确模型、输入、输出上限和费用范围，遵循用户已有授权。

## 结果与边界

记录接口测试、公共装配与真实后端分别取得的证据。冒烟通过只证明接入可用，不证明算法收益。发生 ExecutionUncertain 时保留现场，不能删除目录或启动替代执行。

components_min.yaml 展示 liteagent 的组件权限分类，与 Recipe 的实现引用分开使用。新增文件或工具权限按共享规则及实际组件能力核对，不用模板扩大授权。更换实现后新建运行目录；已有运行按原身份恢复，不复用跨运行评估分数。

在当前 CO-RSI 仓库中使用本技能。扩展框架或遇到契约冲突时，按共享规则末尾的场景表查阅本仓源码与规约。

按[全仓测试规范](../../../docs/testing.md)判断证据范围，从[Harness 专项验证](../../../tests/README.md#harness-专项验证)选择用例。
