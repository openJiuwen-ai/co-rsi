# 固定算子的源码产物调优

当前入口采用通用产物算子，与论文优化案例使用同一套策略：
`artifact_agent_diagnoser` → `artifact_agent`，检查和准入通过
`task_function_filter` / `task_function_gate` 调用案例函数。
仅保留正式优化模式；新运行始终准备完整知识包和任务文件。

## 任务文件与工作链路

`task/operators.yaml` 声明阶段绑定，`task/task.json` 声明任务目标。
`task/KNOWLEDGE.md` 是知识入口，`task/DIAGNOSIS.md` 与 `task/IMPLEMENT.md`
定义两种角色的要求。准备时将这些文件与公开算子规格、完整知识包一起冻结到
`context/**`；源码在 `project/**`。知识不会拼接为一整段大 Prompt，Agent 按需读文件。

1. 导入可复现初始源码，剔除旧构建产物并冻结公开规格和知识。
2. 平台完成初始 Validation 评分与公开 Train 反馈；Benchmark 默认采集代表性 profiling。
3. 通用诊断 Agent 阅读任务文件和父本，在 `.diagnosis/REPORT.md` 交付具体方案，不修改源码。
4. 通用实施 Agent 消费方向和验证计划，先提交受管 A/B 消融，再对最终源码提交公开 case 编译/正确性探针，通过后交付源码和 `project/DELIVERY.md`。
5. `checks.py` 验证源码结构、交付边界和实际源码变化；说明文件变更不等于源码优化。
6. CANNBench 在验证机执行官方编译、精度和性能评测。
7. `gate.py` 要求完整官方正确性、相同条件及严格得分提升，默认相对增益至少 1.5%。
8. 下一轮选择已接受源码；恢复复用归档中的已提交步骤。

两角色使用普通受管编码 Worker，按 Scope 导入变更，UID 隔离与凭据分离保持生效。
诊断不再使用专用 JSON plan schema；Markdown 报告通过通用 `DiagnosisReport` 交接。
阶段通过 `benchmark_tools` 授权具名工具。每次测量从当前工作区读取源码，同一阶段共用预算。串行实现先取得独立 A/B 的 PASS 回执，再为最终源码取得公开用例编译与正确性回执。并行实现使用最终源码的公开套件回执。Filter 根据已归档的工具回执验证最终源码摘要，源码变化后须重验。独立微工程保留为平台内部能力。

正式运行不要求候选一定被接受：Gate 拒绝性能退化的候选属于正常闭环结果。
历史归档和源码保留；删除旧专用算子后，引用其实现的旧运行不能直接按原组件恢复。

## 运行

Windows/Docker 用户可直接使用[统一运行镜像与挂载配置](../../containers/cannbench/README.md)，在一个 Linux 容器内运行完整平台 CLI 与独立 UID 的 Agent，无需嵌套 Docker。

在 Linux 宿主上准备项目 Python 环境、可用的 `jiuwenswarm-process` 与模型配置，
以及预先构建的 950DT 知识包；安装 `cannbench` extra。
平台 SSH known_hosts 须包含已核对的验证机公钥。

```bash
export PYTHONPATH="$PWD/src"
# 通过已有终端环境设置 CORSI_CANNBENCH_PASSWORD，不把值写入脚本或配方。
python -m examples.cannbench_operator.cannbench_product run \
  --run-dir local_runs/exp-product-01 \
  --project /path/to/exp-source \
  --dataset-root /path/to/cann-bench \
  --operator level1/exp \
  --resource-root /path/to/resources/950dt \
  --grading-config examples/cannbench_operator/grading.ssh.local.yaml \
  --max-attempts 2 --agent-timeout 1200 \
  --min-relative-gain 0.015 \
  --export-dir local_runs/exp-product-01-selected
```

`--grading-config` 只复用该文件的 eval 配置；dataset_root 和 operator 由命令行指定。
默认复用 verifier.example.invalid 上 `/srv/cannbench/venv`，设备 6，可在配置中调整。
`--model` 可指定已配置的 Workswarm 模型；省略时使用现有配置的默认模型。默认实施时限 2400 秒、
单次评测时限来自配置，默认收益门槛 1.5%。门槛是接纳策略，不等同于多次复测的置信证明。

```bash
python -m examples.cannbench_operator.cannbench_product resume \
  --run-dir local_runs/exp-product-01 \
  --export-dir local_runs/exp-product-01-selected
```

导出目录必须不存在；保留初始化时生成的 `*-seed` 目录。
`product-result.json` 保存最终选中的快照，正式评测 JSON、执行日志、候选及决策
保留在运行归档中。Agent 的交付摘要存为快照中的 `delivery.json`，它不进入待编译工程。
失败或拒绝的候选不覆盖父本。Agent 后端或任务文件发生变化后，需要新建运行。

## 验证边界

首版 Train/Gate 是同一算子公开全量 case 的独立执行，明确标记
`shared-public-suite`；没有独立保留集，也不作泛化结论。Agent 获得公开分数，
当前不向其开放私有判分日志；Gate 只使用正式报告。

实现 Agent 可在同一 Optimize 内根据受管探针返回的编译、运行及精度诊断修复并复测；未经最终源码编译/正确性验证不能交付。平台之后仍独立做正式全量验证，拒绝候选时保留父本。

两角色的外部 WorkSwarm 用量标记 unknown，不能把平台内部模型计量为零当成总费用为零；
本入口通过 max-attempts、Agent 时限和总时限约束运行。编程任务说明要求不自行验证，
它不是禁止 shell 命令的 OS 沙箱。容器 PID 1 有独立到期时间，即使调度者被终止，
Agent 也会在时限后结束；正常结束清理本次容器。

## 已执行的验证

完整 POSIX Kernel 已通过受控两轮验收：首轮接受改进候选，第二轮拒绝退化候选，
下一轮继承已接受源码，恢复不重复调用 Agent。相关旧接入回归 39 项通过，新增产物测试 12 项在 Linux 通过。

2026-11-09 还以宿主驱动相同组件完成真实 Exp 验收：Agent 只交付源码，平台在指定
NPU 机器自动验证。父本和候选均 20/20 正确，官方分数分别为 56.9251 和 56.7970；
候选未达收益门槛，平台拒绝并导出原父本。证据在 `local_runs/product-real-host-02/`。
该真实验收没有运行整套 POSIX CLI；CLI 状态机与真实 Agent/NPU 采用分别验证的证据。

随后已在统一运行镜像内完成真实完整 CLI：`exp-container-real-20261109-03` 经历选题、初始源码、真实 Agent 交付、平台自动 Gate 与最终导出。候选 20/20 正确，父本/候选分数 56.8079/56.9870，增益约 0.315% 低于默认 1.5%，因此拒绝并保留父本。部署和复现见 [统一镜像说明](../../containers/cannbench/README.md)，宿主证据为 `local_runs/container-e2e-03-result.json`。


正式评估由 CANN Target 上传源码并执行测量，随结果返回 `score_receipt` 和原始报告。
Benchmark 校验源码、任务、条件和报告分数后接纳。有回执不重复测评；无回执时调用
同一测评执行器一次，已有但无效的回执直接报错。执行阶段承担
原测评超时；现成配方生成器已同步预算，手写配方也需将测量时间计入 `execution_timeout`。
恢复已提交的执行回执只重新校验评分。实现变更后新建运行，不修改旧冻结运行的身份。
