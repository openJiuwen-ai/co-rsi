---
id: F_20261111_1739_rrsi-platform
title: 平台可选 RRSI 接入与验证记录
type: F
author: yumotu
author_email: 924602224@qq.com
created: '2026-11-11'
updated: '2026-11-17'
modules:
- src/corsi/kernel
- src/corsi/orchestration
- src/corsi/run
- src/corsi/reports
- library
- experiments
files:
- library/orchestrators/recipe.py
- src/corsi/orchestration/operators.py
- src/corsi/orchestration/runtime.py
- src/corsi/orchestration/configuration.py
- src/corsi/orchestration/assembly.py
- library/orchestrators/rrsi.py
- src/corsi/kernel/runtime.py
- src/corsi/kernel/assembly.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/registry.py
- src/corsi/contracts/interfaces.py
- src/corsi/run/experiment.py
- src/corsi/reports/evolution_details.py
- src/corsi/reports/reading.py
- src/corsi/substrate/reporting.py
- library/operators/optimize/rrsi_patch.py
- library/operators/filter/rrsi_critic.py
- library/operators/gate/rrsi_gate.py
- library/operators/select/latest_accepted.py
- library/_rrsi.py
- examples/searchqa_harness/variants/miniagent-rrsi.yaml
- tests/integration/pipelines/test_optional_search_modes.py
- tests/integration/pipelines/test_rrsi_native_diagnosis.py
designs: []
design_note: 设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。
---

# 平台可选 RRSI 接入与验证记录

RRSI 作为可独立选择的演进编排接入公共 Recipe，最终通过 `orchestrator.use=rrsi` 切换并沿用受管调用、正式 Gate 和归档。最后一次复查针对目标 `a3a9fa9` 上的 `0220db0` 合并候选及 critic 计量分组修复 `a66989ce`。修复后离线定向 **59 通过、1 跳过**，仓外 wheel 验证通过。

## 实际交付与后续决定

- **可选编排。** 复用平台执行、预算、可信快照与评估，同轮候选共享父本，轮决议写入后只投影一次晋升。已提交的 Train/Gate 证据及 metadata 从带摘要的归档引用读取，critic 拒绝和未决议候选保留各自事实。连续会话编辑仍独立可选，缺 RRSI 提案协议的组合在派发前拒绝。 [编排契约](../specs/corsi/S_21_orchestration.md) · [算子契约](../specs/corsi/S_01_operator-contracts.md)
- **初始化、输入与经验。** 保存初始化的实现身份，正文的 `++` 不能绕过编辑审查，非 UTF-8 只读资源在模型输入中明确省略。恢复只重建已提交轮次的经验和 Gate 引用，未决议 sibling 不流入后续提示。正常 critic 拒绝保留编辑历史，晋升版本须有正成本；诊断保留结构化 findings。 [身份与可见输入](../bugfix/corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) · [经验投影](../bugfix/corsi/B_20261116_1530_rrsi-experience-projection.md) · [拒绝和正成本](../bugfix/corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md) · [结构化诊断](../bugfix/corsi/B_20261112_1554_rrsi-structured-diagnosis.md)
- **迁入新编排。** 在 `458f922` 候选把 Kernel 内的专用分支迁入编排库，参数与绑定改用 `orchestrator.config` 和 `orchestrator.operators`。恢复按稳定键序校验 JSON 输入身份，避免在 `diagnose:saved` 后因键序变化重复调用。旧 `loop.search` 和源码摘要继续按匹配版本处理。最后修正 critic 用量在阅读层的分类，原账本、晋升及恢复规则沿用。

## 候选与验证证据

| 候选或基线 | 相对上一版的变化 | 验证入口 | 实际结果 | 遗留 |
| --- | --- | --- | --- | --- |
| `34f1603` 上的初版 | 加入可选 RRSI 与阶段证据 | 策略、公共 Recipe、中断、旧版本和 wheel | 264 项主回归通过，25 项追加定向通过，另有 7 项首轮装配恢复；仓外计划 0 模型调用。 | 追加项有重叠，后续发现拒绝反馈、正成本和结构化诊断问题。 |
| 上游 `12cdf868` 的集成候选 | RRSI 与连续会话分别接入 | 受影响回归、断网原生会话、隔离 wheel | 472 项回归通过。Jiuwen 原生双轮在断网容器中运行，模型使用本地替身。5 次 run/query 的进程及进程组均已退出。230 个包内生产模块核对一致。 | 只覆盖该候选及环境。 |
| `65faa3d` 与 `08cb6e3` 本地合并 | 控制器和共享校验归位 | 定向回归、AST 对照、wheel | 165 通过、10 失败；保留用量契约变化、预检环境及依赖缺失证据。 | 后续候选使用干净环境重新验证。 |
| 目标 `7e05a65` 与功能 `08cb6e3` | 应用相同冲突解和新目标文档 | Python 3.12.13 离线定向、wheel、固定源码容器 | 96 项 RRSI、101 项连续会话、91 项通用回归通过；一项原生用例因环境跳过，另在固定源码容器实测双轮通过，8 次本地替身请求。 | 与下一行复测有重叠。 |
| 11 月 17 日 PR 收敛 | 缩小差异并去掉重复测试 | 单元、身份和装配定向、断网双轮 | 180 单元和 18 集成通过，30 项 Driver 重复复测通过，8 次本地替身请求。 | 设计草稿未纳入该候选。 |
| 目标 `458f922` | 转入 OrchestrationRuntime，修复恢复时 JSON 键序 | 策略、运行恢复、迁移、原生双轮与 wheel | 499 单元、140 不同集成/迁移用例通过，265 个生产模块核对一致，8 次本地替身请求。 | 早期并行时序失败单独记录，最终顺序复验通过。 |
| 目标更新为 `ed983db` | 保留上游方法、Broker 和流式传输 | 方法及恢复补验、原生双轮、隔离 wheel | 228 通过、1 跳过，273 个包内生产模块核对一致，8 次本地替身请求。 | 跳过外部 FlashRSI 指标核验，未重跑完整 Broker Docker 矩阵。 |
| 目标 `a3a9fa9`，候选 `0220db0` 加修复 `a66989ce` | critic 从未分类成本进入 `worker_guardrail` | 原生 RRSI 集成报告、公开实验输出、连续会话及 ACE 回归、重新构建 wheel | **59 通过、1 跳过**。报告显示诊断、修改、critic 各两次，分组调用和 Token 与总账一致。仓外核验 273 个模块，计划 0 模型调用。 | 跳过外部 FlashRSI 核验。早期编排和原生会话证据只沿用于本次未变的部分。 [最终验收详情](#2026-11-17合并前完整差异复查) |

这些结果按候选各自记录。原生双轮使用了真实后端代码和受限容器，模型请求由本地替身提供。交付示例为 Prompt-only，真实模型效果、完整 Harness 编辑能力和全仓验证仍需独立证据。各候选原始记录如下。

<details>
<summary>初版实现、方法偏差、验证与交接</summary>

### 范围与授权

依据用户“接入平台版本”及后续贡献上游的要求，在独立本地分支实现。基线 34f160333387ab7c78ca20e1d1d6d7d636367b9e。相关设计草稿不纳入本次 PR。原平台检出未被本次代码替换；无真实模型实验、无提交或远程写入。

这是独立新增的可选策略；原默认六步策略、官方评分及历史实验继续沿用其原语义。实施时契约同步至 S_01、S_07、S_11、S_13；其中原 S_13 已合入 [S_01](../specs/corsi/S_01_operator-contracts.md#8-算子注册与查询) 和 [S_11](../specs/corsi/S_11_recipe-assembly.md#322-算子引用与冻结身份)；用户入口与局限集中维护在 CO-RSI/v1_mvp/docs/rrsi.md。

### 实现和跨边界决策

- algorithms.rrsi 维护严格配置、官方 t/T 余弦预算、归一化测量、地板、成本分支及历史投影；不拥有模型或可写归档。
- Kernel 保留唯一调度锁、受管阶段和 Evaluator。新增可选候选上下文、阶段 artifact 读取、延迟晋升与最终版本指定服务；不复制进程监督或模型代理。
- kernel.rrsi_runtime 固定每轮父本，执行 m 个候选，先提交本轮决议再幂等投影一次晋升。未完成轮次不会因预算中断晋升；恢复不刷新预算或截止时间。
- mutation-metadata 是带标签的编辑清单；critic 重放它并核对真实字节变化。元数据只从本次已提交执行的带摘要 artifact 获取，拒绝失败尝试的替代证据。
- GuardrailContext 的模型/记录能力是缺省 None 的附加字段，只有声明 model 的 Guardrail 被授予计量模型。RRSI 的 critic 消耗归 worker_usage，不计入 Target 成本。
- 显式 gate_aggregates 反馈提供分数与组件汇总，不投递 Gate 题面、标签、逐题预测、私有路径或 Sealed。Gate 是自适应选择集，最终泛化需独立审计。
- 原配置没有 search 时不注入新配置键。RRSI 冻结 policy/controller/exchange 源码摘要；Mutate/Guardrail 还须声明对应 metadata 协议，缺口在模型调用前报错。

### 方法适配范围

核心提案和选择机制按 RRSI 落地，保留 CO-RSI Train/Gate/Sealed 及可信快照层。当前可运行示例仍为 Prompt-only，没有宣称完整 harness 源码可演进。目标成本与优化器用量分别计量。

已明确的工程差异：候选串行执行；critic 拒绝后不追加自动修复对话；一个文件操作作为编辑计数的工程上界，隐含多机制由 critic 检查；噪声仅使用重复基座聚合分，不包含官方 trial bootstrap 回退。默认参数尚无真实模型效果验证。

### 验证与证据

测试环境为 Python 3.12、POSIX；模型和 Target 都是本地确定性替身。受管阶段和公共 Recipe API 为真实平台代码。进程集成测试需要环境允许监督器查询自己的子进程；沙箱不具备此权限时不能将停止状态不确定当成通过。

验证入口：

```bash
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:. \
python -B -m pytest -q -p no:cacheprovider --tb=short \
  tests/test_rrsi_policy.py tests/integration/test_rrsi_runtime.py \
  tests/frozen tests/kernel tests/integration/test_kernel_runtime.py \
  tests/integration/test_recipe_assembly.py tests/integration/test_native_agent_recipe.py \
  tests/integration/test_basic_operator_pipeline.py tests/test_experiment_config.py
```

| 范围 | 实际状态 |
| --- | --- |
| 初次纯策略、接口及注册回归 | 通过；注册表增加四项后已同步发现预期。 |
| 初次 RRSI 公共装配及中断恢复 | 7 passed；后续元数据协议声明与 critic 差异审查调整需随当前回归重验。 |
| 2026-11-11 初版候选的受影响回归 | 264 passed in 676.87s，覆盖以上命令列出的范围，无失败；不覆盖随后新增的两项缺陷场景。 |
| 追加定向验证 | 25 passed in 29.34s，包含 23 项策略用例和两个新增的公共 CLI / metadata 协议场景；与主回归有重叠，不相加。 |
| wheel 与公共 CLI | wheel 构建成功，8 个新增模块/配置条目齐全；脱离源码目录解析内置 RRSI 配置成功，model_calls=0。CLI init/run/audit/report 已由模拟模型验证。 |
| 原版本恢复兼容 | 使用原 34f1603 在 guardrail:started 边界退出，再用当前代码恢复；六阶段各执行一次，reason=attempt_limit，缺省配置无 search 键。 |
| 真实模型质量、真实服务及算法效果 | 未执行。 |

模拟轨迹独立预设为 0.5 → 0.8 → 0.795：第二轮以更低成本在噪声带内接受小幅分数下降，最终 incumbent 与历史最佳不同。测试核对两个候选同父本、一次晋升、未胜出原因、8 次实际假 Worker 调用、未知用量阻断、critic 先于候选 Gate，以及决议保存前后恢复不重复调用。上述数值是工程 fixture，不是 benchmark 实验成绩。

主回归执行期间只新增测试和文档，没有再修改被测生产代码；新增四个用例由追加定向验证覆盖。独立 wheel 清单和旧版本恢复检查记录在忽略目录 local_runs/rrsi-delivery/，不随上游补丁提交。自检覆盖入口、配置、轮决议、恢复、证据归属与默认兼容，没有独立维护者评审记录。

### 交付与遗留

- 后续按设计中的四个可检视单元组织提交；当前不创建 commit、PR 或 push。
- 远程 co-rsi-architecture HEAD 因本机凭据读取受限尚未核实，后续贡献前须与维护者目标提交重对齐。
- 真正的模型效果实验由 DPH 按用户既定约定执行；Codex 继续负责工程修改。此次接入不自动派发实验。
- 完整 harness 编辑面和真实泛化实验单独验证，不能由当前合成测试推导。

</details>

<details>
<summary>四项缺陷修复及 B 记录</summary>

### 2026-11-12：拒绝反馈和正成本晋升修复

只读复核发现正常 critic 拒绝被清空编辑历史、零成本候选可晋升后破坏下一轮分母两处缺陷。用户明确要求修复；保持原打分、质量地板和预算逻辑，补齐公开拒绝回执与可晋升版本的正成本不变量。根因、红绿回归和交付证据统一维护在 [B_20261112_1526_rrsi-rejection-and-positive-cost](../bugfix/corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md)，上述初版验证保留为历史记录。

### 2026-11-12：结构化诊断兼容与高阶组合

用户随后要求修复原生模型返回格式与 findings 投递，并补齐高阶组合离线测试。此修订沿用现有 DiagnosisReport、算子接口和 RRSI 规则；不扩大 Mutate / Guardrail 的任意组合能力。根因、验证和交付状态维护在 [B_20261112_1554_rrsi-structured-diagnosis](../bugfix/corsi/B_20261112_1554_rrsi-structured-diagnosis.md)，前述测试保留为各历史候选的证据。

### 2026-11-16：初始化身份与可见输入边界

用户在复查后要求修复三项 P2：init 到首次 run 的策略指纹缺口、以 ++ 开头的正文漏过领域规则，以及只读二进制资源阻断提案。沿用现有六阶段接口、RRSI 数学及预算规则；新增统一源码身份计算并在初始化持久化，按文件区分 diff 头部，给非 UTF-8 可见资源投递明确省略标记。红绿回归、兼容边界和本次验证统一维护在 [B_20261116_1007_rrsi-initialization-and-input-boundaries](../bugfix/corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md)。本次不实施 D-20261113-1000-rrsi-strategy-preset，也不将既有 wheel 的历史验证视为本修订的发布验证。

### 2026-11-16：平台经验组合修复

PR 检视发现 RRSI 缺少轮次经验投影、父本 Gate 引用及 proposer 经验投递。根因、恢复边界、数据可见性和本次验证统一维护在 [B_20261116_1530_rrsi-experience-projection](../bugfix/corsi/B_20261116_1530_rrsi-experience-projection.md)；不改评分、选版或连续会话协议。

</details>

<details>
<summary>上游接入和本地候选的原始证据</summary>

### 2026-11-16：迁入最新上游并独立提供两套算子

用户已授权向 `Agent_RSI/CO-RSI` 贡献，并选择把本地 RRSI 和连续会话放入同一分支、两套算子独立可选。
本次使用独立工作区，基线为已从目标远程获取的 `co-rsi-architecture` 提交
`12cdf8689f4a784d36913ae3e70f9d2c9fbcb49c`；保留原有两个工作区及其未提交修改。
RRSI 的来源基线为 `34f160333387ab7c78ca20e1d1d6d7d636367b9e`，连续会话来源基线为
`5c591401516bc732a70dd5bec8f923d86f98d952`，均另外包含已审核的本地实现及修复。

本次把 RRSI 的可选分支接入上游已经拆分的 `_prepare_attempt`、`_check_candidate`、
`_gate_candidate` 和 `_finish_selected`，保留上游现有的经验、batch、population、ACE、AHE
以及冻结评测入口。初始化和恢复共同校验 RRSI 源码身份；没有 `loop.search` 的配置继续使用原控制路径。
registry 在保留上游 37 项的基础上增加 RRSI 四项；连续会话继续采用显式模块导入，不替换通用 AgenticMutator。
RRSI 示例改为继承当前存在的 `experiments/_base/miniagent.yaml`，保持原 Prompt-only 和 40/40/100 数据规模。

两套算子的边界由实际装配用例检查：普通连续会话 Mutate 没有 RRSI 提案协议，装配时在派发 Agent 前拒绝；
RRSI 与 batch/population/ACE/AHE 也在组件派发前拒绝。未扩展“连续会话 + RRSI”的混合协议，
未实施未来策略预设草案，平台补丁不包含任务专用适配或实验数据。

本次独立工作区的验证证据统一位于被忽略的 `CO-RSI/v1_mvp/local_runs/merged-operators/`。
Jiuwen 原生双轮在固定依赖、断网只读容器和本地模型替身下通过：同一原生会话、第二轮请求含先前用户与助手消息、
读取新的父本，5 次 run/query 的进程和所属进程组均退出，付费调用为 0。
当前 wheel 构建、隔离安装与源码目录外双轮 dispatch 通过；230 个 Python 模块逐字节匹配源码，
安装包中的 RRSI 示例可解析，模型调用为 0。对应文件为 `native-smoke/run/result.json`、
`wheel-dispatch-smoke.json` 和 `wheel-rrsi-smoke.json`。这些检查验证接入和发布路径，不代表真实模型收益。

最终受影响回归为 **472 passed in 1559.52s**，0 failed、0 skipped，证据为
`integrated-regression.xml`。覆盖 frozen/kernel、RRSI 策略及初始化/恢复/原生诊断/高阶拒绝组合、
连续会话 manager/driver/Mutate/Jiuwen/正式 Recipe、通用 AgenticMutator、公共 Recipe 和运行入口，
以及上游 advanced、batch、GEPA、ACE、OPRO、AHE 和实验配置。执行期间没有修改被测生产代码；
文档更新不在这些被测生产模块中。早期定向回归与最终回归存在重叠，不相加。
源码、配置、依赖或运行环境变化后应重新核对受影响入口，不能把此结果扩大为全仓或真实服务验证。

远端已有连续会话提交 `fbe3cdb83db620dfd2fdf88dff8fda2809626f7b` 和对应 PR；
本次集成在保留该提交的前提下追加，不强制推送、不另建重复 PR。

### 2026-11-16：架构分支本地合并与目录归位

用户确认按设计第 10 节实施，不设 algorithms 顶层包。上游 `65faa3d` 与本地 `08cb6e3` 的本地合并保留未提交状态；冲突处理同时保留上游 run_id 注入和本地 RRSI 阶段上下文，文档去除双方重复章节并重建索引。

本次将轮次编排与配置归一化集中到 `kernel/rrsi.py`，数学、测量归约及编辑证据校验并入 `library/_rrsi.py`；六阶段算子保持原位置，规则消费者不反向导入 kernel。删除 algorithms 的受管源码和旧控制器，仓库生产及测试导入同步迁移。policy/exchange 指纹均覆盖共享模块，controller 指纹覆盖配置与轮次编排；旧指纹不会被补造或自动升级，旧运行须使用匹配旧源码或显式新建。

定向红测发现 RRSI 测试 Target/Worker 未声明上游新增 metering，完整用量被按 none 记录为不完整；测试替身补齐 external 声明，不更改生产计量规则。合并后早先全量测试曾出现多项失败，且执行期间生产代码发生迁移，已主动停止，该运行不作为本候选验证结论。稳定源码候选的定向回归结果为 165 passed、10 failed（669.92s）。失败分为上游契约变化（unknown 只 WARN、不因未知停止；无计量的确定性 grader 仍显式计入 incomplete）、新 preflight 的环境变量要求，以及当前环境依赖不足。已按 S_06 更新相关断言，补齐离线测试占位环境变量，不绕过生产 preflight、不改预算语义；受影响用例正在重跑。

经验模型摘要失败的执行证据明确为 ModuleNotFoundError: openjiuwen.core.foundation.llm.call_scope。当时测试环境安装 openjiuwen 0.1.16.post2，项目要求 0.1.20.post1；未将依赖问题伪装为摘要成功或削弱恢复测试。后续在干净临时环境安装项目指定版本，并在下述合并候选回归中重新验证。

最终 wheel 已构建；包内全部生产 Python 模块与当前源码逐字节一致，新控制器与共享规则可在源码目录外导入，旧 algorithms 与 rrsi_runtime 模块不在包内。迁移前后的全部策略/控制器函数体经 AST 对比一致（结构比较，不替代行为测试）。独立子代理核对因服务端配置失败未执行；全量回归和真实模型验证尚未通过，历史通过记录不代表本修订通过。

### 2026-11-16：最新目标分支合并候选核验

在独立审核工作树中，以 `08cb6e3` 为现有功能分支、`7e05a65` 为目标分支准备未提交的合并候选。在补充本节验证记录、移除两个文件末尾空行之前，先前在 `65faa3d` 上处理的冲突结果相对各自目标版本逐字节一致；目标后续新增的文档变更保留为上游内容，不纳入功能分支差异。候选仅包含 CO-RSI 通用能力、测试及项目文档，未推送或合并远端 PR。

以暂存内容建立独立源码快照，在不继承宿主 site-packages 的临时 Python 3.12.13 环境安装 `openjiuwen==0.1.20.post1`、PyYAML 与 pytest；`pip check` 无依赖冲突。RRSI 策略、模型文本交换、初始化、恢复、经验、高阶组合和原生诊断共 96 项通过；连续会话管理器、Driver、Jiuwen 替身、父本同步和 Recipe 共 101 项通过，固定源码原生双轮测试因未配置原生环境跳过 1 项；通用 Agentic、Kernel、评测恢复及注册共 91 项通过。全部为离线或本地替身验证，不调用真实模型。在 499 个源码、测试及配置文件中，497 个与测试快照逐字节一致，2 个连续会话文件只去除末尾多余空行；相应 Driver 和 Manager 44 个测试再次通过。上游新增文档不参与测试。

基于同一暂存快照构建 wheel，核对 `corsi/kernel/rrsi.py`、`library/_rrsi.py`、连续会话 Mutate 和 Jiuwen Driver 与源码字节一致；在源码目录外从安装包导入通过。wheel 不含旧目录中的 RRSI 模块及任务专用文件。后续使用审核候选重新离线构建并检查 wheel。该验证不替代全仓回归或真实模型服务验证。

在固定 JiuwenSwarm `241c9a42` 和 Agent Core `c8c621b2`、断网只读容器中，使用本地模型替身独立执行原生双轮冒烟测试并通过。第二轮沿用同一原生会话，验证了先前用户和助手消息可见、读取当前选中父本，进程组正常退出；8 次请求均为本地模拟，付费调用为 0。该用例验证指定的历史消息，不证明完整历史逐条一致，也不验证真实模型服务。

### 2026-11-17：PR 范围收敛与定向复测

按用户要求，设计草稿不纳入本次 PR。移除源码指纹重复参数、重复的无提案协议拒绝用例和重复的连续会话 Recipe 装配用例；注册边界与装配断言保留在正式 Recipe 测试中。保留 RRSI 与其他控制器、连续会话的协议拒绝，以及原生双轮、父本切换和异常恢复覆盖。

同一候选在 Python 3.12.13、openjiuwen 0.1.20.post1 的离线环境中，定向单元测试 180 passed，Recipe、身份、组合边界和轮次集成测试 18 passed；Jiuwen Driver 的 30 项重复复测也通过，不与前述单元测试累加。固定源码断网容器内原生双轮再次通过：相同会话、先前用户及助手消息可见、当前父本读取正确，8 次均为本地替身请求，付费调用为 0。该验证不证明完整历史逐条保留，也不替代真实模型服务验证。

</details>

<details>
<summary>调度迁移、目标更新和最终复查的原始证据</summary>

### 2026-11-17：适配最新编排架构

远程目标更新至 458f922 后，RRSI 迁入 library/orchestrators/rrsi.py，以 orchestrator.use=rrsi 装配；参数和阶段绑定分别使用 orchestrator.config、orchestrator.operators。移除旧 Kernel 内的 RRSI 调度分支，阶段调用、正式 Gate 证据、保留版本和最终选择使用上游 OrchestrationRuntime。算子及配置引用迁至 library/operators/，短注册名保持不变。

编排层增加可选的实现身份和恢复钩子：公共初始化在准备前后比较声明的源码身份，RRSI 恢复只投影已提交轮次的经验，未决议 sibling 不提前进入后续提示。Guardrail 仅在声明 model 能力时获得已计量 Worker；阶段证据只读取已提交、成功执行的有界且摘要匹配的产物。未声明扩展的上游编排器沿用原配置身份及经验恢复路径。

旧 loop.search 配置与旧源码指纹不自动升级；用户指南明确要求改用当前编排配置或保留匹配旧环境。连续会话仍为独立 Mutate，保持当前父本同步、会话绑定、失败阻断及 best_effort 历史边界，不能冒充 RRSI 提案协议。未新增设计方案文档，也未修改任何外部 benchmark 适配。

新编排的调用身份校验暴露了一个恢复差异：反馈以 JSON 字符串进入上下文，Journal 恢复后的字典键顺序不同，混合诊断在 diagnose:saved 后恢复时与既有 Select 调用身份冲突。已对反馈、策略状态和阶段 metadata 使用稳定键排序；原有混合恢复用例先失败后通过，确认没有重复 Worker 或评测调用。身份校验及轮次规则未放宽。

458f922 合并候选在固定源码下完成定向单元回归 499 passed（37.82s）及 140 个不同集成/迁移用例：47 项在首批通过，另 93 项顺序重验全部通过（1130.54s），两组无重叠。首批并行运行出现组件启动、准备中断与 2 秒期限用例的时序失败，已停止该批次；未修改生产超时或削弱断言，在原版上游对照与最终顺序回归中验证。上述 JSON 恢复缺陷先修复再完整重验 RRSI 相关集成用例。499 与 140 的合计 639 项属于定向覆盖，不代表全仓验证。

同一阶段固定 Jiuwen/Core 源码、断网只读容器的原生双轮冒烟通过：同一 session、前轮用户及助手消息可见、当前父本读取正确，所属进程退出且 cleanup_error 为空；8 次本地替身请求，付费调用为 0。wheel 构建和源码目录外导入/示例解析通过，265 个生产 Python 模块与暂存源码逐字节一致。验证证据存于本地临时目录 /private/tmp/corsi-latest-merge-2diug_qr，不纳入 PR；后续上游更新另按实际影响补验。

随后合入目标分支 ed983db，保留上游 YAML 方法、Broker 与流式传输实现；RRSI 和连续会话的编排核心无进一步源码改动。新增影响面的补验为 228 passed、1 skipped（218.62s），覆盖原生客户端、流式传输、配置与报告、RRSI 原生诊断及 GEPA/ACE/OPRO/AHE 原生方法的本地端到端运行与恢复。唯一跳过项为未挂载外部 FlashRSI checkout 的参考指标核验，不属于本次算子行为测试；未用跳过项声称参考一致性。补验与此前 639 项有重复，不直接相加。

最新合并候选的断网原生双轮再次通过，父本、会话、消息和进程清理断言保持；所有 8 次请求仍来自本地替身。最终 wheel 离线构建并隔离安装，273 个生产 Python 模块与源码逐字节一致，在源码目录外可导入两套算子并解析包内 RRSI 示例，plan 的 model_calls=0。补验过程中生产源码及 library 资源未修改。新增 Broker 的完整 Docker 矩阵未重跑，本次仅运行 CO-RSI 差异相关定向回归与上述原生会话容器验证。

### 2026-11-17：合并前完整差异复查

用户授权在完整审查并消除阻塞问题后远端合并。目标固定为 a3a9fa9，候选基于已推送的 0220db0 加入目标的两次文档整理；原生会话、RRSI、Kernel、打包依赖和测试在这两次上游提交中均未改变。按 PR 相对目标的净差异检查注册、装配、调用、决议与经验恢复、当前父本同步、交付及停止回执、权限和错误路径，并核对现有回归与文档。审查和验证均在独立工作树进行，原工作区保留。

确认并修复一项 P2 报告遗漏：Kernel 将 critic 调用记录为 worker_usage/guardrail，总账原值完整，但 C 侧成本分组仅识别 diagnose/mutate，使两次已知 critic 调用落入 unclassified。沿用现有只读账本投影增加 worker_guardrail 和“候选审查”名称；不修改计量事实、评分、晋升或恢复规则。现有原生 RRSI 集成测试补充真实运行后的公开报告检查，修复前在 worker_guardrail 缺失处失败，修复后核对诊断/修改/critic 各两次、无已知调用误入 unclassified，所有分组调用数与 Token 加总等于总账。首次补测曾误用不存在的 source 测试目录，修正为既有 seed 后才取得上述故障复现，不将测试准备错误充当生产红测。

修复后的受影响回归为 59 passed、1 skipped（139.45s），覆盖原生 RRSI、只读报告与阅读页、公开实验输出、普通连续会话正式 Recipe 和 ACE tally/curate。唯一跳过项仍是未挂载外部 FlashRSI checkout 的参考核验。此前 852 项去重定向回归按未变的编排、算子与底座范围保留证据；这些数字不直接累加，也不代表全仓或真实模型服务测试。顺带修正规约中旧 operators 顶层路径及 Kernel 负责 RRSI 规则的陈述，指向当前编排层；未新增设计文档。

修复后重新离线构建并隔离安装 wheel，273 个生产 Python 模块与最终源码逐字节一致；从安装包读取实际集成运行的公开报告，确认 critic 两次调用与分组加总，在源码目录外解析 RRSI 示例的 model_calls=0。审查范围为相对 a3a9fa9 的 72 个净变更文件（31 个生产 Python、17 个测试、2 个配置、22 个文档及索引）；未发现剩余可确认的合并阻塞问题。此前断网 Jiuwen 原生双轮所用的 Driver、管理器、Mutate、监督器、固定依赖与相关配置均未在本次报告修复中变化，其会话/父本/清理证据仅沿用于该未变范围。

</details>
