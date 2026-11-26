---
id: F_20261109_1222_cannforge-product-loop
title: cannforge 交付式单算子产物调优闭环
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- src/corsi/adapters
- src/corsi/adapters/benchmarks/cannbench
- examples/cannbench_operator
files:
- src/corsi/adapters/benchmarks/cannbench/product.py
- src/corsi/adapters/targets/cannbench/product.py
- library/operators/optimize/cannforge_delivery.mjs
- examples/cannbench_operator/cannbench_product.py
designs: []
design_note: 用户确认了固定问题、初始产物、Agent 调优、自动评测和接受决策的目标，并明确要求 Agent 不自行验证；实现沿用现有六步契约及官方评分适配，不改变 Kernel 接口。
---

# cannforge 交付式单算子产物调优闭环

## 实施与关系

新增独立产物入口，保留旧 brief/harness 场景。官方评分仍由 [S_16](../specs/corsi/S_16_cannbench-grading.md) 和其既有实施记录维护；新增源码版本、交付与晋升契约由 [S_17](../specs/corsi/S_17_cannbench-product-tuning.md) 维护，不把旧 brief 快照冒充源码父本。

源码以 project/** 进入 SnapshotStore，题目以 context/** 冻结；初始二进制与构建缓存过滤。Target 只打包被评快照。Mutate 复用 RSIagent/cannforge 的 Workswarm adapter、Docker 资源组织与知识库，单独提供“只交付源码”的任务指示，不执行原有 M0～M5 自测里程碑，不修改 RSIagent 仓库。Agent 可多轮编辑文件，但编译、checker、profiler、SSH、KEEP/REVERT 全部交给平台。源码文件新增/删除被纳入真实 Diff，拒绝链接及已知二进制产物。

新 Gate 要求完整官方结果、候选全部精度通过、官方 score 严格提高且默认相对提升至少 1.5%；错误父本到正确候本可以以正确性恢复接受，不能据此宣称性能提升。失败或退化不覆盖已接受父本；下一轮 Select 继续使用已接受源码。

为了使用当前正式报告，将报告算子路径校验从 task_id 改为 spec_dir，兼容固定算子的 ::train/::gate 逻辑身份。公开全量 suite 在 Train 和 Gate 独立重跑，没有持出集或泛化证据。

后端 TS 文件和桥脚本摘要固定到 Mutate 配置。未指定模型时使用现有配置默认模型，避免继承旧 cannforge 默认名与已配置模型名称不匹配。Agent 日志在失败前也会返回，正常结束移除本次唯一容器。容器 PID 1 另有 timeout，避免外层进程被终止后留下无限运行的 Agent。

## 验证

基线 HEAD 为 34f16033 加用户已有 CANNBench 未提交接入及前次评分适配。

- Linux 相关测试：49 passed，使用验证机既有 venv，在独立 product-test-source 目录运行，没有安装或替换生产依赖。
- Windows 新增测试：11 passed、1 skipped（完整 Kernel 需要 POSIX）；包含额外的异常退出与旧二进制交付不覆盖父本的负向测试。
- 完整状态流转采用真实 Kernel/Recipe/受管子进程、可控 Agent 可执行程序及确定性评分替身：源码 VALUE=1 得分 50，第一轮交付 VALUE=2 得分 60 被接受；第二轮从 VALUE=2 开始，交付 VALUE=3 得分 40 被拒绝；导出仍为 VALUE=2。恢复后不再调用 Agent。该测试不证明真实模型或 NPU 收益。
- 测试还覆盖源码种子过滤、只读规格、共享 suite 身份、部分精度失败拒绝、同分及不足阈值拒绝、文件新增导入、后端版本漂移拒绝和既有评分/Target 回归。
- Linux 日志：`/srv/cannbench/corsi-grading/product-test-source/final-test.log`。

首次真实验收采用宿主驱动编码容器并由宿主 SSH 评分；状态与日志位于 `CO-RSI/v1_mvp/local_runs/product-real-host-01` 和 `local_runs/product_real_smoke.log`。首次基线官方报告出现 20 个算子加载失败、score=0；同源码随后 Train 20/20 通过、score=56.96715702266348，不能把该差异解释为代码收益。该次会话未正常交付，不计为链路成功。

追加定位：用同一份已构建工程显式设置候选源码 PYTHONPATH 后，官方单 case 精度探测通过。默认评分命令增加本次 project/评测仓 src 的显式搜索路径，新运行 `local_runs/product-real-host-02` 的初始官方全量基线 20/20 通过，score=56.92507560148759。旧加载失败证据保留，不用零分基线制造性能提升。首次交付会话在测试设定的 600 秒超时，主要修改尚未正常交付，按协议未导入任何部分源码；随后将任务收紧为单机制完成即交付，并使用默认 1200 秒上限重新验收。

### 最终真实结果

`product-real-host-02` 以现有 Exp 完整源码为父本，模型为已配置的 DeepSeek-V4.1-Flash-1017，交付阶段正常退出 0。Agent 仅改 `csrc/ops/exp/op_kernel/exp_kernel.cpp` 并新增 DELIVERY.md，机制为预取软件流水；构建、加载接口及其他源码保持。交付说明明确未编译、未测试、等待平台验证；交付目录无二进制构建产物。独立比较导出文件哈希，最终 selected 工程与初始父本完全相同。

平台独立验证使用 verifier.example.invalid、Ascend950DT npu:6、既有 `/srv/cannbench/venv`，没有更换 Torch/torch_npu。

| 测量 | 正确性 | 官方分数 |
|---|---|---|
| 父本 Gate | 20/20 | 56.92507560148759 |
| 父本 Train | 20/20 | 57.10181727159596 |
| 候选 Gate | 20/20 | 56.79697774507265 |

候选相对父本 Gate 的本次分数差为 -0.2250289%，未达到 1.5% 接纳门槛，ProductGate 返回 accepted=false，selected 仍为父本。这不是统计意义上的退化结论；本次证明自动拒绝未达收益条件的候选并保留父本。

- 父本/所选快照：`61d9d0dff32a451c0f7200442868e76ed97751a324c3316bb9a4068623ac5bfd`。
- 候选快照：`3135f3d10e2ca61782632137e0896e052fd2e7e47acd0165ab818139024f1496`。
- 本地结果：`CO-RSI/v1_mvp/local_runs/product-real-host-02/result.json`。
- 候选正式报告：`grading/e2aae933ff9247ea897d8533684204c8.json`，SHA-256 `6f327a6150417be48f3baecf5274d2cc0d6b6919243e609e347805daeb6249b0`，`result_stage=final`、`contains_performance=true`，20 passed、0 failed。
- 原始命令记录：`grading-workspaces/067bb3494b90492b8bafc1189b0d299d/execution.json`。
- 可审阅候选：`candidate-source/DELIVERY.md` 和源码；最终保留工程：`selected/`。
- 最终后端身份构造检查和新增失败边界复验：Linux `tests/test_cannbench_product.py` 12 passed；此前既有 CANNBench 回归 39 passed。日志为独立测试目录下 product-final.log/final-test.log。

完整 POSIX Kernel 的接受/拒绝/恢复由受控完整测试证明；真实模型与 NPU 这次使用宿主依次调用相同的 SnapshotStore、Mutate、Target、Benchmark、Guardrail、Gate 和导出组件，未冒称真实完整 CLI 状态机验收。

原计划把平台放入容器再挂 Docker socket/模型配置的启动命令被自动审批拒绝，未执行；原因是组合权限可能扩大到宿主级容器控制和凭证读取。后改用宿主进程驱动，不向编码容器挂 Docker socket。正式 POSIX CLI 的状态机由上述完整受控测试验证，真实验收分别调用相同产物组件；两种证据不互相冒充。

## 当前边界

外部 Workswarm Token 用量为 unknown，不宣称完整计费；通过尝试次数和时间约束。当前 Agent 只接收公开分数，不接收私有判分日志，也不在同一 Mutate 内自动修复编译错误。收益门槛不是复测置信区间。任务说明不是 OS 级命令限制。

使用方式见 [PRODUCT_TUNING.md](../../../examples/cannbench_operator/PRODUCT_TUNING.md)。未提交代码或创建 PR；没有运行格式化或静态检查。
