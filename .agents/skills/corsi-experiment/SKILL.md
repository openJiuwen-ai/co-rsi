---
name: corsi-experiment
description: 在 CO-RSI 中准备、运行或恢复 baseline/evolution/transfer 实验；用于用户要求启动实验、选择配置、核对预算或解释报告的场景，提供入口判断、参数核对、终态与失败解释；只读请求直接读取报告。
---

# CO-RSI 实验运行

先辨认请求是新实验、原运行恢复还是只读报告。使用当前 CO-RSI 仓库（CORSI_ROOT）的 Python 环境。新建或恢复运行时读取本 Skill 的[配置与执行规则](references/runtime-rules.md)；启动与解释结果时读取[运行检查](references/run-checklist.md)。新增或修复适配器时使用 [corsi-adapter](../corsi-adapter/SKILL.md)。通过 WorkSwarm 操作 RSI Lab 时使用插件入口，本 Skill 负责仓库中的 CLI 运行。

## 工作边界

输入是实验配置、运行目录或报告。输出是入口判断、参数与预算核对、终态与失败解释。实验成功依据终态与评估完整性判断。操作/开发预算与 Target 预算分别核对；目标交互轮数以 harness 行为和运行记录为准。

缺少配置、模型或真实调用预算授权时，先完成只读核对，再询问缺失项。身份冲突、清理未确认或声明值与实际生效值不一致时停止后续执行并报告差异。参数交接表可写入配置说明或运行记录。

## 选择入口

新实验先核对 benchmark/harness 在目标仓库中的 Experiment 注册表。在目标仓库已初始化的 Python 环境执行：

```sh
PYTHONPATH="$CORSI_ROOT/src:$CORSI_ROOT" python -c "from adapters.benchmarks.registry import BENCHMARKS; from corsi.agents.registry import HARNESSES; print(sorted(BENCHMARKS)); print(sorted(HARNESSES))"
```

已注册且配置符合 Experiment 支持的选项时走 Experiment YAML。自定义或未注册的实现，在用户接受 Recipe 入口时走 Recipe。如果目标是通过 Experiment 准备和运行，交给 corsi-adapter 完成注册、数据与资源准备、装配及全流程验收。入口变更需说明实际支持范围，并取得用户同意。若 doctor 只返回泛化错误，先核对注册表；具体错误处理由代码修复。

## 新实验

1. 按[运行检查表](references/run-checklist.md#推荐起点与来源)确定模型、输出上限、两类预算及预计调用数。**优先保证实验能正常、稳定运行。** 用户未指定且按任务需求仍无法确定输出上限时，可使用已核实的模型/API 最大输出长度作为默认值，再按实际限制调整。记录参数来源与实际生效值。
2. Experiment 先执行 `python -m corsi doctor --experiment CONFIG --components --format json`；Recipe 改用 `--recipe CONFIG`。检查退出码及逐项状态，必需项失败、blocked 或清理未确认时停止。`--deep`、`--probe-model` 只在已有相应容器或付费探测授权时使用。
3. Experiment 使用 `python -m corsi prepare --config CONFIG --output DIR`。离线准备显式加 `--offline` 和所需 `--dataset-cache`。启动时会再次预检当前环境。
4. 在独立配置和目录完成授权范围内的小规模冒烟，再开始正式运行。正式目录保持已确认的配置、规模与预算。
5. Experiment 使用 `python -m corsi run --output DIR --resume`；只有明确需要最终留出时加 `--audit-final`。Recipe 接入冒烟使用下面的显式评估路径。

Recipe 的最小调用路径为：

```sh
python -m corsi prepare --recipe CONFIG --output DIR
python -m corsi evaluate --output DIR --snapshot SNAPSHOT_ID --split train --evaluation-id EVAL_ID
python -m corsi report --output DIR
```

SNAPSHOT_ID 取 prepare 后的实际快照标识，EVAL_ID 标识本次评估；根据任务可改为 `--split val`。恢复评估先核对已有身份。`python -m corsi run --resume --output DIR` 即使 `max_attempts=0` 也会评估 Validation baseline。单题接入冒烟优先显式 evaluate，显式 evaluate 只请求指定 split 的评估，但初始化、资源准备、Target 内部交互及重试仍须计入授权范围。

## 恢复与报告

已有 Experiment 使用原目录、保存配置和 `--resume`。实现或行为配置变化应使用新目录；transfer 迁移资源，并在目标数据上重新评分。

Recipe 准备中断且已创建输出目录时使用 `prepare --resume --output DIR`。若身份尚未写入，用 `prepare --recipe FILE --resume --output DIR` 提供原配方，并沿用原目录。如果输出目录尚未创建，重跑原准备命令。

Recipe 使用 `report --output DIR`，不加载组件或准备数据。Experiment 读取已有首页/README 和 reports；`report --refresh` 会刷新派生文件，仅在用户要求刷新时使用。只读报告不运行 doctor、prepare 或模型。

按运行检查核对请求/运行证据中的实际生效值。汇报已完成数量、终态、失败类型、用量与费用完整性及缺失证据。框架使用软预算，在途调用可能超额；未知用量单独标注。

校验失败只保留输出诊断；资源准备开始后的失败才可能有本次 _debug 证据。取消时等待受管执行范围的结束确认。旧记录先复查对应资源的实际状态，确认归属与结束状态后再决定后续操作。区分离线替身与真实服务证据。
