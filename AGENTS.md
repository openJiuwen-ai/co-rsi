# CO-RSI 开发

按[组件接入指南](docs/zh/how-to/develop-corsi.md)定位实现，从[模块地图](.agents/agent-docs/README.md)查找行为契约。职责、行为和兼容方式明确时直接开发；存在需要维护者决定的取舍时先讨论。

具体 Benchmark、Target 和 Worker 实现分别由 `adapters/benchmarks/`、`adapters/targets/` 和 `adapters/workers/` 维护。共享的绑定、派发和工作区交接由 `src/corsi/adapters/` 维护。

检视保持只读。修改后沿真实消费者选择[验证用例](tests/README.md)，交付时说明行为变化、验证结果及对旧配置和已有运行的影响。

开发文档的章节引用可用 `uv run --no-sync python scripts/agent_lint/check.py` 核对。

| 要改变的行为 | 维护位置 |
| --- | --- |
| 选父本、抽取训练题、诊断、修改候选、初筛或准入 | `library/common/operators/<阶段>/` 或 `library/algorithms/<算法>/operators/` |
| 决定阶段顺序、分支、循环和停止条件 | `library/common/orchestrators/` 或 `library/algorithms/<算法>/orchestrator.py` |
| 使用论文或 CANNBench 等领域知识指导演进 | `library/domains/<领域>/` 或场景目录 |
| 维护扩展共用接口、数据模型和记录 | `src/corsi/contracts/` |
| 执行候选 | `adapters/targets/`，通用绑定在 `src/corsi/adapters/targets/` |
| 准备任务并评分 | `adapters/benchmarks/`，正式名单在 `adapters/benchmarks/registry.py`，通用绑定在 `src/corsi/adapters/benchmarks/` |
| 调用 Worker 后端 | `adapters/workers/` 与共享层 `src/corsi/adapters/workers/` |
| 维护 Harness 实现、初始材料和专属环境 | `src/corsi/agents/<后端>/` |
| 绑定算子、适配输入和发起受管调用 | `src/corsi/orchestration/` |
| 调度执行，判定已执行步骤能否复用 | `src/corsi/kernel/` |
| 执行权限约束、管理快照、计量和归档 | `src/corsi/substrate/` |
| 准备运行输入、选择运行入口、处理恢复命令 | `src/corsi/run/` |
| 从归档读取运行视图与生成报告 | `src/corsi/views/` |
| 交付官方用例 | `examples/` |
| 发布研究设计、结论和复现附件 | `docs/research/<研究>/` |
| 维护公共默认配置 | `config/` |
| 接入 WorkSwarm 前端、选择模板、管理用户运行工作区 | `apps/rsi_lab/` 与 `plugins/rsi-lab/` |

独立 RSI Lab 页面、共享产品 API、Agent 服务与用户运行工作区由 `apps/rsi_lab/` 维护；WorkSwarm 宿主接入和插件发布包组装由 `plugins/rsi-lab/` 维护。

每个内置 Operator 在算法库有唯一的实现位置。注册名供用户选择，Recipe 负责绑定。`EpochBatchSampler` 由 `library/common/operators/rollout/` 维护，SearchQA 默认演进配置选用这项通用采样策略。[采样实现](library/common/operators/rollout/epoch_batch.py) · [案例演进配置](examples/searchqa_harness/searchqa.yaml)

## 2. 跨模块职责边界

- **Orchestrator 与受管调用**。`library/common/orchestrators/` 或 `library/algorithms/<算法>/orchestrator.py` 决定步骤怎样组合。 `src/corsi/orchestration/` 绑定算子并通过框架执行这些步骤。
- **研究定义与运行能力**。`examples/` 提供正式运行入口；`docs/research/` 说明条件之间的对照关系，引用对应版本的案例并保存研究专属附件。 `src/corsi/run/` 负责准备、启动和恢复运行。

- **Optimize 与 Worker**。Optimize 根据诊断制定修改任务，并解释候选改动。Worker 负责启动后端、管理会话、交接工作区和取回回执。以 JiuwenSwarm Optimize 重试为例，重新制定修改方案归 Optimize，重连同一次调用归 Worker，平台重启后判定是否重新派发归内核的运行恢复逻辑。[连续会话配置](library/README.md#显式连续会话-optimize) · [会话执行](src/corsi/adapters/workers/continuous_session/turn.py)
- **Benchmark 与 Gate**。CANNBench 的领域策略根据性能反馈决定下一轮优化哪个环节。Benchmark 负责上传候选、执行官方测量、核对报告与当前候选的身份并提取分数。Gate 消费评分并作准入决策。[CANNBench Gate](examples/cannbench/src/gate.py) · [CANNBench Benchmark](adapters/benchmarks/cannbench/benchmark.py)
- **Filter 与 Scope**。通用候选筛选归 `library/common/operators/filter/`，算法或领域专用筛选随其实现维护。底座对所有算子和编排方式强制执行文件访问限制，更换 Filter 后同一 Scope 继续生效。[Scope 执行](src/corsi/substrate/storage/scope_guard.py)

## 3. 核心组件的新增与变更

| 组件 | 需要同步的内容 | 完成标志 |
| --- | --- | --- |
| Operator | 确定阶段和通用或领域归属。移动实现时核对 Python 导入、注册短名、活动 YAML 和 profile 的完整模块路径、RSI Lab 生成配置及冻结运行的实现身份。 | 正式配方加载预期实现，归档显示该阶段的计划、候选或裁决。 |
| Orchestrator | 在编排入口绑定实现，定义阶段组合、停止条件和失败收尾。通过受管运行时执行步骤，为同一逻辑调用使用稳定的 key。 | 正常运行按预期结束，恢复复用已提交步骤。 |
| Harness | 在对应实现维护种子、提示词、技能、来源和环境声明。在注册项中明确支持 Target、Worker 或两种角色。 | 通过公开名称选择 Harness，在声明的环境中完成对应角色的一次调用。 |
| Benchmark | 按数据集维护输入解释、任务构造、评分协议、来源与注册项。实验作者管理实验成员、切分和迁移关系。 | 仓外安装后可选择该 Benchmark，准备预期任务并由指定评分器生成结果。 |

新增算法（Operator 与 Orchestrator）、Benchmark 和 Harness 的目录规范与接入步骤，统一参阅[开发 CO-RSI](docs/zh/how-to/develop-corsi.md)。

正式支持项即使没有首页案例，也要更新[正式支持清单](docs/zh/reference/supported-components.md)和 [wheel 资源清单](pyproject.toml)。

## 4. 代码风格与命名

开发和检视代码时遵循 openJiuwen 编程规范，保持代码风格统一。

- Python 遵循 [PEP 8](https://pep8.org/)。
- JavaScript 遵循 [openJiuwen JavaScript 编码规范](https://gitcode.com/openjiuwen/community/tree/main/contribute/style-guide/openJiuwen-JavaScript-coding-style-guide.md)。

本仓库的命名与接口约定如下。

- 公共类型、配置键、注册项和记录使用 Scope、Optimize、Filter 等正式术语。Experiment 使用 v3 参数结构。恢复依据归档中的绑定、阶段输入和调用键，源码变化不改变已提交的结果。
- 类名描述具体行为，目录表达组件角色。命名参照同阶段算子或同类适配器。
- 公共扩展点说明输入、输出、失败条件和副作用。
- 关键注释解释恢复、权限或评分约束，例如稳定的调用 key 如何定位已提交结果。

## 5. 测试与验证

按[全仓测试规范](docs/testing.md)选择验证边界、编写和检视测试。用例位置、环境准备和运行命令见[测试导航](tests/README.md)。

## 6. 提交规范

使用 Conventional Commits。一次提交围绕一个可独立检视的行为变化。移动算子时，在同一次提交交付实现、注册、活动配方、直接消费者和相应测试。

提交前核对暂存差异、移动与删除项及第三方许可。凭据、用户运行配置和本地归档留在工作目录。交付说明写清用户可见变化和实际验证结果。涉及配置或持久化兼容性时，说明对旧配置和已有运行的影响。


## AI coding 流程与文档基础设施

编写或修订项目级 Skill 时参考 [Google](https://geminicli.com/docs/cli/skills-best-practices/)、[OpenAI](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra) 和 [Claude](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) 的编写指南。本地副本位于 `.agents/local/skill-authoring/`。

按当前任务选择项目级 Skill。已有契约能确定职责、行为和兼容方式时，可直接开发，包括跨模块修改。 开发计划默认在对话中维护；需跨会话接续时记录在本地任务目录，用户明确要求时再入仓。

- [corsi-design](.agents/skills/corsi-design/SKILL.md) 用于职责、行为契约或兼容方式尚有待决取舍的任务。
- [corsi-dev](.agents/skills/corsi-dev/SKILL.md) 用于落实已确认的方案或目标明确的修复，验证实际行为并同步受影响的模块文档。
- [corsi-doc-writing](.agents/skills/corsi-doc-writing/SKILL.md) 用于独立编写或核实文档，也供开发同步使用说明时参考。
- [corsi-test](.agents/skills/corsi-test/SKILL.md) 用于编写和审查 Python 测试、诊断可靠性或耗时问题，以及按行为和交接边界选择 UT/ST。
- [corsi-review](.agents/skills/corsi-review/SKILL.md) 用于只读检视工作区、提交或分支。实现偏离契约时交回开发，修复后复查；预期行为仍有待决定时交回设计。
- [corsi-contribute](.agents/skills/corsi-contribute/SKILL.md) 用于起草 Issue、PR 和 squash message，处理 GitCode 关联与提交核对。

**静态检查与格式化**：检视保持只读。开发时可对受影响的代码运行静态检查和格式检查，格式化或自动修复仅限本次改动；工具无法限定范围时，先检查，再定向修改。

模块文档从[模块地图](.agents/agent-docs/README.md)进入。
