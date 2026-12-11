# CO-RSI 算法接入：能力与验收清单

## 一、仓库能力四维评估表

接入前逐项核对目标算法需求与当前仓库能力；存在缺口时标明“补齐底座”还是“算法私有实现”。

| 评估维度 | 核对问题 | 仓库现有能力入口 |
| --- | --- | --- |
| **演进对象与 Scope** | 改 Prompt / Skill / Playbook / Harness 源码 / 产物代码 / 模型权重？读写边界能否用 Scope 表达？ | `src/corsi/substrate/storage/scope_guard.py`、`src/corsi/agents/registry.py` |
| **编排与调度原语** | 串行轮次、同父多候选、树/图搜索、按完成顺序推进、群体协同或跨层交替？ | `src/corsi/orchestration/runtime.py`、`search.py`、`library/common/orchestrators/` |
| **信息流与反馈隔离** | 需要逐题分数、轨迹、淘汰分支 `history_query` 还是阶段工具 `benchmark_tools`？是否严守隔离边界（模型诊断仅用 Train 公开反馈、绝不读 Test；`Select`/`Gate` 允许按需消费 Val 汇总标量分）？ | `src/corsi/contracts/interfaces.py`、`src/corsi/contracts/benchmark_tools.py` |
| **执行、计量与恢复** | 使用单次模型调用、Agentic Worker、连续会话 Worker 还是外部 Trainer？状态与随机种子能否随轮次/决策流持久化并支持 `--resume`？ | `src/corsi/orchestration/native_worker.py`、`src/corsi/substrate/metering/` |

---

## 二、仓库内置集成点

仅做 Recipe 接入时，可在 YAML 中直接使用 `module` / `name` / `config`，无需修改下列框架注册点。正式内置进仓库时，按需同步：

| 集成点 | 文件路径 | 说明 |
| --- | --- | --- |
| Operator 短名注册 | `src/corsi/kernel/registry.py` | 在 `builtin_registry()` 登记阶段短名 |
| Orchestrator 短名注册 | `library/common/orchestrators/__init__.py` | 在 `BUILTINS` 登记编排器短名 |
| Experiment 方法绑定 | `src/corsi/run/native_methods.py`、`evolution.py`、`evolution_policy.py` | 需要通过高层 `Experiment` 配置的 `method` 字段选择时同步 |
| 断点分支 / 热更新 / 视图 | `src/corsi/checkpoint/branch.py`、`src/corsi/checkpoint/state.py`、`src/corsi/views/evolution_details.py` | 算法通过 `commit_round` 持久化含分数/成本的 `archive` 状态时，须同步加入 `branch.py` 的评分依赖方法名单，并在 `state.py` 收集 `archive` 依赖的评测 ID；需报告详情或热更新时同步适配 |
| 对照实验配方 | `examples/<case>/variants/`（如 `examples/searchqa_harness/variants/liteagent-sampled/`） | 放置与 Baseline / 已有算法同条件的对照 YAML；新增官方示例时须同步更新 `tests/unit_tests/plugins/rsi_lab/test_rsi_lab.py` 的内置示例集合 |
| 选测规则 | `scripts/ut_selection.json` | 新增动态注册入口或独立测试组时更新，并跑 `--preview` 核对命中 |

---

## 三、对齐审计清单

实现完成后、进入测试前逐项核对；凡不属于 3 类合法豁免的偏差须先补齐代码再继续：

- [ ] **超参与开关**：原仓库每个算法超参均有对应配置，且在编排器/算子中被实际消费（无“只校验未使用”的假参数）。
- [ ] **提示词模板**：原仓库核心 Prompt 文件已逐一核对并保真移植（含输出格式、约束与元目标分支），未私自大幅压缩改写。
- [ ] **上下文与状态**：提供给模型的历史、轨迹、祖先补丁链及轮次状态与原实现一致。
- [ ] **控制流与语义**：采样公式、并发执行（非假并发串行）、过滤/准入阈值、停止条件与选版规则与原实现一致。
- [ ] **输出解析、编辑与容错重试**：输出解析方式、编辑动作及解析失败/空改动/报错时的重试或回退语义与原实现一致。
- [ ] **评估口径、聚合与同分裁决**：指标聚合、同分归属、重复评测与失败计分，以及 Train/Val 各自角色与原实现一致。
- [ ] **演进对象与阶段工具面**：演进对象类别、阶段工具依赖与单轮改动上限在 `Scope`、`Filter`、`Optimize` 中准确体现。
- [ ] **其他算法特有机制（通用兜底）**：已逐段复核原论文方法章节与官方入口代码，确认无遗漏上述 7 项之外的特有启发式、去重/缓存规则或边界处理。
- [ ] **豁免项规范登记**：仅保留 3 类合法豁免项，已在 `README.md` 写明未对齐内容、原因及带类型前缀的对齐动作（如 `**底座能力补齐**`、`**Benchmark 补齐**`、`**刻意不对齐（隔离契约）**`）。

---

## 四、两层验证检查清单

### 第 1 层：离线确定性契约测试（必须先通过）

- [ ] **配置校验**：非法超参、缺失必需字段、不兼容切分在装配期明确报错；实现并发校验时覆盖 `validate_loop(config, loop)` 对 `loop.concurrency`（`max_operator_calls` / `max_active_workers`）配额不足与充足的用例。
- [ ] **协议还原**：父本选择、采样顺序、反思输入、编辑约束、过滤与准入分支与算法定义一致。
- [ ] **隔离与权限**：不读取 Test 反馈；越权写路径被 `CandidateWorkspace` / Scope 拦截。
- [ ] **中断恢复**：轮中/阶段间中断后使用 `--resume` 继续，复用已提交调用与计量，不重复扣费。
- [ ] **注册、布局与目录回归**：正式内置时同步更新预期内置名单并通过 `tests/unit_tests/kernel/test_registry.py`、`tests/unit_tests/library/common/test_operator_layout.py` 与 `tests/unit_tests/test_managed_documents.py`；新增官方案例 YAML 时同步更新并通过 `tests/unit_tests/plugins/rsi_lab/test_rsi_lab.py`；修改底座文件时同步通过对应底座 UT。
- [ ] **代码静态检查**：所有变更 `.py` 文件通过 `ruff check`。

### 第 2 层：真实 Benchmark 对照验证

- [ ] **Benchmark 适配**：已确认仓库存在匹配 Benchmark；若缺失，已先按 `corsi-adapter` 完成 Benchmark 接入与验收。
- [ ] **前置环境与深度连通性探测**：已只读核对 `.venv`、模型凭据、Docker 镜像与 Broker 私有目录，并在用户授权后通过 `corsi doctor --experiment <yaml> --components --deep --image corsi-corsi:latest --probe-model --model-ref target.adapter.config`。
- [ ] **小规模端到端冒烟**：小规模切分（如 Train 4 / Val 2 / 1 轮）跑通 `prepare` → `run` → `report`，无设施故障，产出完整 `README.md` 与 `changes.md`。
- [ ] **公平对照与效果核查**：`Baseline` 与新算法使用相同任务、切分、模型与预算，分别列账 Target 推理与 Worker 开发消耗；Test 分数提升且 `changes.md` 改动合理（若无提升，已按“协议还原度 → 候选生效核对 → 实验设定与饱和度”完成排查并记录结论）。
