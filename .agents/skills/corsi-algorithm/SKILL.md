---
name: corsi-algorithm
description: 为 CO-RSI 评估并接入新的演进算法（Operator、Orchestrator 或完整算法方法）；用于用户要求接入论文算法、移植外部演进策略、排查算法效果无提升或补齐算法所需底座能力与 Benchmark 的场景，覆盖能力评估、规范接入、离线契约测试、Benchmark 对照验证与文档沉淀。
---

# CO-RSI 算法接入

接入新算法前，先判断当前仓库底座能力能否承载目标算法，再按“能力补齐 → 规范接入 → 对齐审计 → 离线契约验证 → Benchmark 效果对照 → 文档沉淀”推进。核心开发规范见[开发 Co-RSI](../../../docs/zh/how-to/develop-corsi.md)，能力对照与集成点速查见[能力与验收清单](references/capability-checklist.md)。

## 工作边界

输入是目标算法说明（论文、伪代码或参考实现）、期望演进对象及验收目标。输出是能力评估结论、必要时的底座/Benchmark 缺口清单、算法实现、离线与真实对照证据及同步文档。

- 未完成能力评估前，不直接堆砌绕过底座的私有逻辑。
- **三个强制确认门禁**：
  1. **缺失通用底座能力**：先列出缺口清单与补齐方案，经用户确认后再由 Agent 开发补齐。
  2. **缺失合适 Benchmark**：先列出所需 Benchmark 规格（任务、数据源、评分协议），经用户确认数据来源与范围后再由 Agent 接入。
  3. **真实 Benchmark 运行**：Agent 准备对照配置、预算估算与执行命令，经用户明确授权（模型、预算、环境）后再由 Agent 启动实验并回收分析结果。
- **默认严格对齐原则（仅允许 3 类明确豁免）**：迁移论文或官方仓库算法时，算法逻辑、超参面、核心提示词模板、上下文构造、调度/并发语义、准入与选版规则**必须严格对齐原实现**；仅允许以下 3 类豁免，且必须在算法 `README.md` 专节逐项写明「未对齐内容、原因、若要对齐需做的事情」：
  1. 框架底座能力暂不支持（经门禁确认先简化实现、后续单独立项补齐底座）；
  2. 破坏公平对比或反馈隔离契约的内容（如泄露私有测试/答案补丁、将 Validation 的逐题输出/轨迹/诊断文本或任何 Test 信息送入模型诊断/优化阶段、绕过 Scope 或计量）；**注意**：依据 [S-05 三分评估引擎规约](../../agent-docs/specs/S-05-evaluation-engine.md)，Validation 的**汇总标量指标**（如 `val_score`）与接纳建议允许在 `Select` / `Gate` 阶段用于父本采样、Pareto 选择或准入（如 GEPA、HyperAgents 的 `select_parent`），不得误判为隔离违规而刻意不对齐；
  3. 独立的数据集 / Benchmark 接入（归属 `corsi-adapter` 单独管理，不耦合在算法包内）。
- 不能仅凭单次真跑“涨分”判定接入正确，也不能在未做离线协议核对前直接归因于算法无效。

## 接入流程

### 1. 算法拆解与仓库能力评估

将目标算法拆解为 **演进对象、阶段策略、编排控制流、信息流与执行/计量需求**，对照[模块地图](../../agent-docs/README.md)与[能力与验收清单](references/capability-checklist.md#一仓库能力四维评估表)逐项核对：

1. **判断接入粒度**：
   - 仅替换部分阶段策略 → 复用现有通用编排器（`default`、`multi_candidate`、`tree_exploration`、`artifact_group`、`composite`），只实现对应 `Operator`。
   - 需要新的种群/树状态、分支调度或停止条件 → 新增 `Orchestrator` 及算法专属 `Operator`。
2. **判断能力缺口与归属边界**：
   - **能直接接入**：进入第 2 步。
   - **缺失通用底座能力**（如调度原语、历史查询视图、Scope 规则、Worker/Trainer 协议）：**暂停直接改内核**，先输出缺失能力清单、影响范围与补齐方案（按 [corsi-design](../corsi-design/SKILL.md) 明确设计与兼容取舍），**经用户确认后**再按 [corsi-dev](../corsi-dev/SKILL.md) 由 Agent 开发补齐底座及单测。
   - 仅属该算法私有的状态机、打分公式与提示词，保留在 `library/algorithms/<algo>/`，不下沉到 `src/corsi/`。

### 2. 规范接入实现

按 [corsi-dev](../corsi-dev/SKILL.md) 与[新增算法指南](../../../docs/zh/how-to/develop-corsi.md#1-新增算法operator-与-orchestrator)实现并装配：

1. 在 `library/algorithms/<algo>/` 组织 `config.py`、`orchestrator.py`（如需）、`operators/<stage>/<name>.py`（按阶段子目录组织注册算子，不保留顶层 `operators.py`）、`recipe.yaml` 与 `README.md`；可独立复用的通用算子放 `library/common/operators/<stage>/`。
2. 算子继承 `src/corsi/contracts/interfaces.py` 对应阶段基类，在 `normalize_config` / `prepare` 中完成装配期校验；随机性使用显式 `seed`，所有外部文件、模型与历史访问均通过框架注入能力完成。**移植论文/外部仓库算法时，应尽量保真保留原算法核心提示词与协议细节，不随意压缩改写；凡因框架契约或范围取舍未能对齐的部分，必须如实登记。**
3. 编排器使用 `runtime` 受管调用与稳定 `key`（按需选用 `call` / `submit_call` / `search`），通过 `record_candidate`、`commit_candidate_decision`、`finish_selected` 等接口提交完整证据链。若实现并发校验钩子，签名须为 `validate_loop(config, loop)`，从 `loop["concurrency"]` 字典读取 `max_operator_calls` 与 `max_active_workers` 校验并发配额；对照示例 YAML 开启并发时同步配置匹配的 `loop.concurrency`。
4. 按交付入口完成注册：
   - **Recipe 交付**：通过 `module` / `name` / `config` 直接装配即可。
   - **仓库正式内置**：按[集成点速查](references/capability-checklist.md#二仓库内置集成点)登记 Operator/Orchestrator 短名、Experiment 方法绑定（如需）及对照配方。

### 3. 对齐审计门禁（进入测试前必须完成）

实现完成后、进入测试前，逐项对照原论文与官方仓库核心源码执行[对齐审计清单](references/capability-checklist.md#三对齐审计清单)：

1. **逐项核对八个维度**：
   - **超参与开关**：原实现每个算法超参是否均有对应配置且被实际消费（禁止声明了却未生效的假参数）；
   - **提示词模板**：逐一核对核心 Prompt 文件，确认保真移植（含输出格式、约束条款与元目标分支），未私自大幅压缩改写；
   - **上下文与状态**：核对输入给模型的历史、轨迹、祖先补丁链与轮次状态是否与原实现一致；
   - **控制流与语义**：核对采样公式、并发语义、过滤/准入阈值、停止条件与选版规则；
   - **输出解析、编辑与容错重试**：核对模型输出格式解析、编辑动作及解析失败/空改动/报错时的重试或跳过语义；
   - **评估口径、聚合与同分裁决**：核对分数聚合方式、同分（tie）归属、重复评测与失败计分，以及 Train/Val 各自承担的角色；
   - **演进对象与阶段工具面**：核对面向的可编辑对象类别、阶段所需工具与改动上限是否在 `Scope`、`Filter` 与 `Optimize` 中准确体现；
   - **其他算法特有机制（通用兜底）**：逐段对照原论文方法章节与官方仓库入口代码，排查任何不落入上述 7 项的特有启发式、去重/缓存规则、外部钩子或边界处理，确保无遗漏。
2. **阻断与豁免登记**：
   - 发现未对齐项且**不属于 3 类合法豁免** → **阻断进入下一步，必须先补齐代码**；
   - 属于 3 类合法豁免 → 登记到算法 `README.md` 的未对齐表，并在“如果要对齐需要做的事情”中**先写明动作类型**（如 `**底座能力补齐**`、`**Benchmark 补齐**`、`**刻意不对齐（隔离契约）**`）。
3. **复杂算法只读复核**：对结构复杂或核心算法，可按 [corsi-review](../corsi-review/SKILL.md) 对照原仓库做一次只读复核。

### 4. 第 1 层验证：离线确定性契约测试

在运行真实模型前，按 [corsi-test](../corsi-test/SKILL.md) 完成离线 UT 与 ST，证明代码忠实于算法协议与框架契约：

- **UT**（`tests/unit_tests/library/algorithms/<algo>/`）：覆盖配置校验、算子输入输出边界、随机种子确定性、异常与越权拒绝。
- **跨模块契约回归 UT**：正式内置时须同步更新预期内置名单并运行 `tests/unit_tests/kernel/test_registry.py`、`tests/unit_tests/library/common/test_operator_layout.py`，同时运行 `tests/unit_tests/test_managed_documents.py`；新增官方案例 YAML（`examples/<case>/variants/`）时同步更新并运行 `tests/unit_tests/plugins/rsi_lab/test_rsi_lab.py -k test_lab_catalog_import_and_method_configs_use_user_workspace`；若同时修改了底座文件（如 `local_broker.py`），必须同步运行对应底座 UT。
- **ST**（`tests/system_tests/library/algorithms/<algo>/`）：用离线替身验证完整演进闭环、准入/淘汰、预算停止、**轮中中断与 `--resume` 恢复及计量复用**。
- **配置静态契约自检**：对新增的对照实验 YAML 运行 `corsi doctor --experiment <yaml> --components`（不发模型请求），提前排查必填算子参数（如 `direct_llm_patch` 的 `objective`）与组件绑定错误。

### 5. 第 2 层验证：Benchmark 效果对照

离线验证通过后，按 [corsi-experiment](../corsi-experiment/SKILL.md) 用真实 Benchmark 依次完成以下 4 项验证：

1. **Benchmark 适配确认**：查阅[正式支持清单](../../../docs/zh/reference/supported-components.md#可用的-benchmark)。
   - 仓库已有匹配 Benchmark → 直接选用。
   - 仓库无合适 Benchmark → **先暂停进入真跑**，明确列出所需 Benchmark 的任务类型、数据来源/格式、评分协议及环境依赖；**经用户确认后**，由 Agent 按 [corsi-adapter](../corsi-adapter/SKILL.md) 完成 Benchmark 接入与验收，再继续下一步。
2. **前置环境核对、授权与深度连通性探测**：
   - 在请求用户授权前，Agent 必须先**只读核对**运行前提是否就绪：项目独立 Python 环境（`.venv`）、模型凭据配置（`.env` / `CORSI_MODEL_ENV_FILE` 及所需环境变量如 `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`MODEL_NAME`、`WORKER_MODEL_NAME`）、Docker（Linux 容器模式，镜像目录磁盘空间充足）与目标镜像、以及本地 Broker 私有目录（Windows 核对 `CORSI_RUNTIME_DIR` 私有 ACL）；有缺失时明确列出并请用户先补齐；
   - Agent 准备好对照配置（Baseline 与新算法使用**同任务、同切分、同模型、同预算**）、预计调用量/预算估算及执行命令，提交用户确认授权（一次授权默认覆盖连通性探测、小规模冒烟与正式对照；若用户希望分阶段确认，则冒烟完成后先汇报再启动正式对照）；
   - 获得授权后，先通过 `corsi doctor --experiment <yaml> --components --deep --image corsi-corsi:latest --probe-model --model-ref target.adapter.config` 一次性验证组件、容器与模型服务连通性。
3. **小规模端到端冒烟与公平对照实验**：
   - 先执行小规模端到端冒烟（参考规模：Train 4 / Val 2 / 1 轮），核对 `prepare` → `run` → `report` 全链路无设施故障，且日志、结构化报告、`README.md` 与 `changes.md` 产物完整；
   - 确认冒烟无误后启动正式公平对照实验（Baseline vs 新算法，分别列账记录 Target 推理与 Worker 开发消耗）并回收报告（若用户偏好自行运行，则交付配置与命令并等待报告路径）。
4. **效果与产物核查**：
   - **有提升且产物合理**：确认 Test 分数提升、无数据泄露、无计量异常且 `changes.md` 改动可解释，视为接入成功。
   - **无提升或回退**：按以下顺序排查，修正后复测：
     1. 核对协议还原度（提示词模板、反思上下文、编辑步长、准入阈值、历史顺序与去重）；
     2. 核对候选资源是否实际生效于 Target 执行；
     3. 核对实验设定（Baseline 是否已饱和、样本过少导致方差过大、预算是否足以完成有效迭代）。
     4. 确认实现与实验设定无误后，如实记录算法在当前场景下的效果边界，不强行调参粉饰结论。

### 6. 文档与工程资产沉淀（提交前硬门禁）

只要完成第 4 步离线验证、准备提交代码或阶段性交付（**即便第 5 步真实 Benchmark 因模型服务/外部环境暂缓**），都必须在提交前先按 [corsi-doc-writing](../corsi-doc-writing/SKILL.md) 与 [corsi-test](../corsi-test/SKILL.md) 逐条完成以下 4 项收尾：

1. 编写或更新 `library/algorithms/<algo>/README.md`，说明算法协议、关键配置参数与适用场景，且**必须包含以下三部分**：
   - **「使用」专节**：写明接入方式（单文件实验配置与 Recipe 组合）、前置环境/配置约束、可复制执行的自检/启动/断点续跑/查看报告命令（`corsi doctor`、`corsi run`、`corsi run --resume --output ...`、`corsi report`）、成功与正常淘汰的判定说明，以及对照示例配置说明；
   - **「与原论文/官方仓库未完全对齐项」专节**：逐项写明未对齐的内容、原因、以及如果要完全对齐需要做的事情（须先标明动作类型，例如 `**底座能力补齐**`、`**Benchmark 补齐**`、`**刻意不对齐（隔离契约）**`）；
   - **合理适配说明**：凡在迁移中对原实现做出的**任何合理变化**（包括提示词泛化适配、省略特定数据集变体、修正原仓库已知 Bug、以及评估/选版/存储路径向 CO-RSI 契约的适配），也须在 `README.md` 中显式说明。
2. 正式内置时同步更新 `docs/zh/reference/`（及对应 `docs/en/reference/`）下的 `supported-components.md`、`operator-catalog.md`、`orchestrator-catalog.md`。
3. 保留可复现对照配置（如 `examples/searchqa_harness/variants/liteagent-sampled/`），同步更新 `tests/unit_tests/plugins/rsi_lab/test_rsi_lab.py` 中的内置示例集合，并在涉及动态注册或新测试组时更新 `scripts/ut_selection.json`。
4. 运行 `uv run --no-sync ruff check <变更的.py文件>`、`uv run --no-sync python scripts/agent_lint/check.py`（Windows 环境需先设置 `PYTHONUTF8=1`）与 `uv run --no-sync python scripts/select_ut.py --preview`，核对静态检查、文档引用与测试选例。

## 交付清单

交付时明确说明：

- 能力评估结论（及已补齐或待补齐的底座 / Benchmark 缺口）；
- 接入范围（Recipe 入口或正式内置，新增/修改的注册点）；
- 两层验证结果（离线 UT/ST 命令与结果；真实 Benchmark 对照条件、Baseline vs 新算法指标与产物观察）；
- 文档与选测规则同步状态。
