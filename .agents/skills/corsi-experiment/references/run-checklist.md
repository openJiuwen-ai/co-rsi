# 实验参数与报告检查

入口与恢复实现见 [experiment_run.py](../../../../src/corsi/run/experiment_run.py)，命令行参数以 `python -m corsi --help` 为准。

## 预检、预算与软预算边界

- **价格缺失与费用限额**：缺必要模型价格时 `doctor` 给 `warn` 并停用费用限额（报告记录 `configured_cost_limit`、`effective_cost_limit`、`cost_limit_ignored`）；若用户要求硬性费用上限，必须停止真实运行，先补齐价格或改用其他预算约束。
- **软预算**：框架在开始新工作前检查已记录用量，并发在途调用可能超额；`token_limit`/`cost_limit` 为 `null` 表示未设限额、`0` 表示立即触限。
- **阶段覆盖**：`loop.stage_overrides` 仅支持覆盖各阶段 `timeout`（正数），不支持阶段独立重试或预算字段；同一逻辑调用的重试与恢复共享原截止时间。

## 评估、恢复与迁移规则

- **`run` vs 显式/冻结 `evaluate`**：`run` 即使 `max_attempts=0` 也会执行 Validation baseline；普通路径每个进入 Gate 的 attempt 还会重新评估 `attempt-N:parent-val`（不复用 baseline）。单题冒烟使用显式 `evaluate --snapshot ... --split ... --evaluation-id ...`（自定义 ID 避开 `baseline`、`test-audit`、`attempt-` 前缀）；冻结评估或迁移（`transfer_from` + `max_attempts=0` + `transfer_resources`）使用 `evaluate --config CONFIG --output DIR`。
- **恢复与中断**：恢复不重跑数据准备，也不重置累计用量和总时限；实现或行为配置改变必须新建运行目录。遇到 `ExecutionUncertain` 或归属不明须保留现场与锁文件，核实终态前不得续跑或替代执行。

## 推荐起点与来源

用户指定输出上限时在模型/API、上下文与 adapter cap 约束内取最小值；未指定且不确定时优先使用已核实可用的模型最大输出长度保证稳定运行，运行后再结合截断与推理 Token 调整。

## 报告完整性与失败解释

- **业务分 vs 完整性**：模型答错属有效评分；`failure_scored` 计入全部计划项分母，不可剔除。报告须同时列明 `valid`、`failure_scored`、未判分/取消项及实际覆盖率，不可只报局部均分。
- **截断与用量缺失**：区分模型输出达上限、输出捕获截断与执行超时；未知用量与费用须单独标注未知，禁止计零，`requires_usage=True` 下缺完整用量属设施失败。
- **只读报告**：只读查询直接读取既有报告或运行 `report --output DIR`，不执行 `doctor`、`prepare` 或 `report --refresh`。
