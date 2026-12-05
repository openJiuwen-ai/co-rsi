# 内置编排与算子库

本包提供内置演进编排与六个默认策略，依赖 `corsi.contracts` 的输入、输出与阶段能力。六个阶段由 Orchestrator 组合，Kernel 管理执行与恢复，算子不直接写入正式快照、评估或晋升状态。该包与 `corsi` 一起随 wheel 分发。

正式 Benchmark 实现及资源位于 [adapters/benchmarks](../adapters/benchmarks)，正式名称与 variant 由 [adapters/benchmarks/registry.py](../adapters/benchmarks/registry.py) 声明。

## 算法目录

代码归属和依赖方向见[贡献指南](../AGENTS.md)。下图列出内置算法和配方的位置。

```text
library/
├── common/
│   ├── operators/           # 六阶段可复用策略
│   ├── orchestrators/       # default、multi_candidate 等通用控制流
│   ├── experience/summary.py
│   └── recipe.example.yaml
├── algorithms/              # GEPA、ACE、AHE、RRSI、OPRO
│   └── <算法>/
│       ├── recipe.yaml
│       ├── orchestrator.py
│       ├── config.py
│       └── operators/
└── domains/                 # Harness 专用实现
```

`default` 每轮处理一个候选。`multi_candidate` 每轮共享父本、Select、Rollout 和 Diagnose，依次生成候选，分别执行 Filter 和正式 Gate。将 `loop.candidate_train` 设为 `true` 后，通过 Filter 的候选会在 Gate 前执行 Train 评估。下一轮可选择本轮任何已接纳版本。 `orchestrator: {use: multi_candidate, config: {candidate_count: 4}}`

`population` 绑定 GEPA。ACE、AHE、RRSI 和 OPRO 分别使用 `ace`、`ahe`、`rrsi` 和 `opro`。每种算法维护一份默认 Recipe，场景作者在 `examples/` 绑定具体的任务与后端。 [编排注册](common/orchestrators/__init__.py)

## OPRO 文本优化

用 `scope.editable` 声明 Target 实际消费的文件。框架从初始快照解析 UTF-8 文件，OPRO 将路径和完整文本作为候选。常见 Harness 场景使用该 Target 登记的系统提示词，支持多文本的 Target 可同时消费多份文件。

OPRO 用同一基础快照和同一完整 Train 计划评估初始版本及后续候选。每轮的 `opro_history` 从已归档的可比评分选取前 K 条，按从差到好排列，并附上公开 Train 示例。所有 `opro_text` 调用使用同一轮输入。通过 `resource_guard` 后的完整 Train 成绩进入历史。预算结束时按 Benchmark 指标方向交付 Train 最佳版本，同分保留最早版本。最终报告以 `selected_evaluation` 指向评分证据，独立 Test 在选版之后运行。 [OPRO 配方](algorithms/opro/recipe.yaml)

旧 `batch` Recipe 和冻结运行需使用原 CO-RSI 版本恢复。开启新运行时，通用多候选使用 `multi_candidate`。OPRO 使用独立的 `opro` 入口，并从 Scope 派生编辑集合。历史归档可以继续只读查看。

## 策略与配置

算子配置使用 [S-11 的 Recipe 引用](../.agents/agent-docs/specs/S-11-recipe-assembly.md#322-算子引用与冻结身份)，支持 `module/name/config` 和加载时展开的 `use/config`。算子目录见 [S-01](../.agents/agent-docs/specs/S-01-operator-contracts.md#8-算子注册与查询)。表中构造配置放入 `config`，未列出的阶段无需构造参数。Kernel 使用 `primary_metric` 指定 Benchmark 已声明的主指标，方向来自该指标的 `direction`，并向 Select 和 Gate 传入同一份设置。

| module | name | 构造配置与行为 |
| --- | --- | --- |
| `library.common.operators.select.greedy_best` | `GreedyBest` | 按正式主指标选择父本；同分优先较新的接受记录，再按快照 ID 排序 |
| `library.common.operators.rollout.full_or_random_sampler` | `FullOrRandomSampler` | `sample_size=None` 全量；正整数启用不放回抽样 |
| `library.common.operators.diagnose.raw_passthrough` | `RawPassthrough` | 完整保存公开 Train 反馈，成功与失败项均保留 |
| `library.common.operators.optimize.direct_llm_patch` | `DirectLLMPatch` | 必填 `objective`；`evidence_chars=12000` 限制每项内联输出、日志或错误文本，不截断诊断产物 |
| `library.common.operators.filter.resource_guard` | `ResourceGuard` | `required_entries={"main.py": true}` 要求入口存在且非空；false 仅要求存在；可用 `python_version=[3,13]` 核对目标解释器版本 |
| `library.common.operators.gate.simple_hillclimb_gate` | `SimpleHillclimbGate` | 按原始主指标不退化接纳，同分接受 |

`run_seed` 与稳定 attempt 身份共同决定抽样种子。实际列表及阶段输入先持久化，重启和阶段恢复均沿用原选择。Select 输入中的 `accepted_order` 来自正式接受次序，根版本最早；最终 `selected_version` 沿用相同排序，确定后再显式调用 `kernel.audit(...)`。

## 模型与阶段产物

向 `Kernel(..., model=model_config, meter=meter)` 传入模型描述。内核在受管 Diagnose/Optimize 子进程内构造客户端并绑定 `worker_usage`、attempt、阶段、父本与执行身份。未提供 Meter 时创建 run 级默认 Meter；费用配置和预算沿用 S_06。以下配置仅演示接口，运行前须替换模型与服务地址，并在环境中设置对应密钥。

```python
model_config = {
    "client": {
        "module": "corsi.substrate.metering.model_client",
        "name": "AgentCoreClient",
        "config": {
            "model": "your-model-id",
            "client_provider": "OpenAI",
            "api_base": "https://your-provider.example/v1",
            "api_key_env": "CORSI_MODEL_API_KEY",
            "timeout": 30,
            "max_tokens": 4096,
        },
    },
    "provider": "your-billing-provider",
    "model_name": "your-model-id",
}
```

`client_provider` 是 agent-core 协议名称，`provider` 是价格配置中的计费渠道。密钥仅在子进程初始化时从环境读取。客户端使用项目锁定的 agent-core 正式发布包，内部重试配置为 0；明确可恢复的错误由 S_07 阶段恢复管理。每次恢复使用新的执行和模型调用身份，已知失败调用用量也保留。

提示词以一份完整系统模板和一条 JSON 用户数据消息组成。文件按 Editable、Readonly 标记；`CandidateWorkspace.access(path)` 提供权限分类。新路径的允许规则随 Scope 一并传入。非 UTF-8 文件标记为省略，文件引用不触发工具读取。完整诊断保存在阶段结果中，缩短的内联内容有逐项省略记录。

`ctx.record` 将实际提示词、原始响应和错误保存为 `executions/<execution>/artifacts/*.json`，内核登记带哈希的正式引用；原始模型用量在子进程保存后归入 Archive，再恢复 run 预算。阶段结束后的恢复复用原结果，不重发已完成模型请求。算子返回操作列表经过完整结构检查，再依次应用；应用或权限错误使整个候选失败，部分工作区只保留为失败证据。

## 评估契约与验证边界

Benchmark 对零分表示失败的指标声明 `zero_is_failure: true`，缺失判分默认补 0。其他指标显式提供 `failure_scores`，例如耗时指标使用适当的有限惩罚值。失败规则参与评估身份；报告中 `score_source`、`failure_scored`、原始状态与实际判分覆盖率共同说明正式分数的来源。报告完整性不解除预算、取消和固定截止时间限制。

在项目根目录运行 `uv run pytest tests/system_tests/library/common/orchestrators/test_basic_operator_pipeline.py tests/unit_tests/library/common/operators/rollout/test_epoch_training.py tests/system_tests/kernel/recovery/test_pipeline_commit.py` 可验证基础策略及离线完整链路。测试使用确定性模型替身和真实 POSIX 受管子进程，包含响应复用、调用计量、失败批次、预算停止和晋升恢复；不证明真实模型的修改质量或真实服务可用性。提示词参考固定版本 [RSIHub A-Evolve](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/library/operators/mutate/aevolve.py) 的证据组织和工作区边界，本实现采用单次 JSON 文件操作协议，不启动其工具循环。

2026-11-05 的真实模型冒烟验证使用公开要求“返回整数 2”的合成函数：模型将返回值从 1 改为 2，Validation 分数从 0 提升至 1，完成晋升及 Test 审计；重复进入已结束运行未再次调用模型。该次记录 1 次调用、1174 Token，费用估算不完整。它验证模型接入与最小闭环，不验证真实项目优化质量、独立泛化能力或真实请求下的异常恢复。

## 注册名与查询

基础注册名按六个阶段分别为 `greedy_best`、`full_or_random_sampler`、`raw_passthrough`、`direct_llm_patch`、`resource_guard`、`simple_hillclimb_gate`。注册仅提供实现位置，参数默认值及检查仍由算子维护。

```python
from corsi.kernel.registry import builtin_registry

registry = builtin_registry()
entries = registry.list()
select = registry.resolve("select", "greedy_best")
```

列举按阶段与名称排序，返回不可变记录，不导入或实例化算子。自定义实现可显式注册，也可直接使用完整引用；注册与 Recipe 使用示例见[项目说明](../README.md#算子注册与发现)。

## 高阶策略组合

每个阶段另有一个可替换的高阶实现：`pareto_selector`、`cached_failure_sampler`、`structured_rca_diagnoser`、`targeted_component_mutator`、`novelty_and_minibatch_guard`、`retention_cost_gate`。另有四个可选 RRSI 算子，与既有方法条目共同通过注册表发现。Diagnose 与 Optimize 通过受计量模型分析和修改，Filter 通过受管 TrainProbe 比较父子同批任务；正式接纳仍由 Gate 和 Kernel 完成。

[advanced.yaml](recipes/advanced.yaml) 是 operators 配置片段，可合入完整 Recipe。它不是可独立运行的 Recipe；需填写实际 Target、Benchmark、Worker、Scope 与预算。示例中的 `target_cost` 必须是 Benchmark 声明单位的非负 minimize 指标，`max_cost` 使用该单位。使用这段配置前，先确认 Benchmark 的报告包含该指标。示例阈值需按业务调整，模型计费仍由现有价格配置管理。

结构化诊断输出观测、假设、任务与文件证据、建议组件及不足项；定向修改只允许组件映射和 Editable 的交集。`components` 使用明确的相对路径列表，不使用路径 glob；两个阶段应使用一致的组件映射。基础 RawPassthrough 不产生结构化建议，不能直接与 TargetedComponentMutator 配对。

结构化诊断和定向修改共用的模型文本接口支持字符串、content 响应对象及 AgentClient 的 output 聚合结果。原生结果须执行无错误且用量完整；原始响应先记录，缺失正文或截断响应明确失败。

快筛在同父本、同 Train 条件下检查重复修改，然后按固定种子选取当前 Rollout 批次中的任务进行父子评估。`syntax_check` 明确控制是否编译检查。Gate 要求主指标增益、保持率和目标成本上限全部满足；同题全部重复测量成功才算已解，父本无已解题时保持率取 1。缺失或失败计分成本会明确失败，不当作零。

离线完整运行和恢复的入口分别为 `tests/system_tests/library/common/orchestrators/test_advanced_operators.py` 与 `tests/system_tests/kernel/recovery/test_advanced_pipeline.py`。该测试通过公共 Recipe API、真实受管子进程和确定性模型完成链路，独立核对 Target 执行次数与模型用量；不代表真实模型收益或真实服务验收。

## 显式连续会话 Optimize

`library.operators.optimize.continuous_session_mutator.ContinuousSessionMutator` 是可选算子，配置片段见
[continuous_session.yaml](recipes/continuous_session.yaml)。通过完整 `module/name` 引用启用，不增加默认注册项。
Select、Gate、Scope、内核和通用 `AgenticMutator` 保持原契约。它在每次 Optimize 使用 CO-RSI 当前父本的新工作区，
同时通过 Jiuwen 原生 `session_id` 和持久化目录继续先前对话；历史中的候选可能已被拒绝，不能据此覆盖当前父本。
Jiuwen 会固定首次绑定的项目路径，因此 Driver 使用会话自有的 `native/workspace`，每轮完整重置为当前父本，
并把本轮任务中的工作区路径映射到该目录。原生完成且停止经确认后，全部交付文件复制回本轮暂存区，
继续由通用 Scope 检查越权修改；不会只复制 Editable 文件来隐藏其他差异。

本轮只提供 `jiuwenswarm` Driver。使用项目已锁定的 JiuwenSwarm/Core 源码及其独立 Python 环境，
`source_dir`、`core_source_dir`、`python_executable` 必须为绝对路径；不会自动安装依赖。
密钥和服务地址只配置环境变量名，`model` 填实际服务模型名。为每个正式 run 分配唯一 `scope_id` 和独立 `directory`，
宿主计算固定任务、数据与 Scope 的 SHA-256 填入 `input_fingerprint`。这些信息连同 Driver、模型、实现摘要绑定后，
变更需新建 run/会话目录。候选父本可随 Select 改变，不属于这项固定输入摘要。

同一会话串行执行。重复 attempt、绑定变化、并行 batch sibling，以及无法确认停止或历史身份的恢复均被拒绝；
不自动重试或静默开启新会话。`session.json` 的 `blocked/active` 需人工核查，不能只删除状态重跑。
支持普通 `attempt-N`、ACE `attempt-N-tally`、反思 `attempt-N-reflection-M` 和整理 `attempt-N-curate`，不提供会话 fork。
首轮尚未派发且没有既有会话时，临时准备故障会先清理本轮认领且身份未变的初始化目录，成功后允许下一新 attempt；
未知非空目录、被替换目录或清理失败会进入 blocked 并保留现场。已派发或已有会话不会因此被清理或自动重跑。
`best_effort` 保留原生历史并核查持久消息数；Jiuwen 可能压缩上下文，因此 `full_required` 会在派发前拒绝。

组合 ACE 调度时，在 Optimize 的 `config` 中额外声明
`optimization_object: {kind: instruction, paths: [prompts/system.md]}`，并配置与目标一致的 Scope 和 Filter。
当前仅接受一个规范相对文件路径。对象声明参与会话绑定，本次操作及来源反思通过受管输入传给 Agent。
这使连续算子接通 ACE 的 tally/curate 调度，具体修改仍由显式选择的 Agentic Optimize 和 Filter 决定，
不等同于原 `ace_playbook_updater` 的确定性 tally/ADD 实现。

每轮保留完整诊断和平台历史，提示外层时限、当前父本及交付规则。原生工具只开放文件读取、写入和列目录，
不开放 shell/MCP/网络工具；这不构成宿主断网或 OS 权限隔离。强隔离由运行容器或 UID 提供。
用量沿用现有外部 Agent 的不完整回执，算子不绕过其预算/晋升规则，也不能据此声称没有模型费用。

时限从内向外留足开销：示例原生 run 900 秒，源码检查最多两次各 60 秒，恢复前后查询各 70 秒，
还需进程启动和清理，故 Optimize 为 1320 秒、stage 为 1380 秒；总预算仍由原内核约束。
模型 API 排队时间计入这些时限。会话状态和原生数据在 run 自有目录，交付日志经有界脱敏后进入既有 `agentic-session`，
额外 `session-continuity` 记录会话 ID、消息数和停止证据。

后续 Agent 实现 `SessionDriver` 的配置校验、`run_turn`、能力声明和实现文件清单，再在 `session.adapter` 中显式指定
可信 Python `module/name`。Driver 必须提供身份绑定的成功/失败回执和停止证明；未知后端不会退回独立会话。

## 可选 RRSI

`latest_accepted`、`rrsi_patch`、`rrsi_critic`、`rrsi_gate` 配合显式 orchestrator.use=rrsi 使用。Critic 声明 model 能力，其调用同样归 Worker 计量；缺失证据或调用错误不放行。配置、质量/成本口径、轮次恢复及工程适配差异见 [RRSI 说明](../docs/zh/how-to/configure-rrsi.md)。单独替换 Gate 不等于完整轮次策略。

RRSI 可组合失败优先采样和结构化诊断，proposer 接收摘要及全部 findings。高阶 Optimize / Filter 未提供 RRSI 专用证据，不能直接替换；其他 Gate 与 RRSI 编排规则取交集。组合边界与配置示例见上述说明。

RRSI 与连续会话是独立选项。当前 `ContinuousSessionMutator` 不提供 RRSI 的提案证据，不能直接替换 `rrsi_patch`；初始化会在调用 Agent 前拒绝。单次运行也不能同时选择 RRSI、multi_candidate、population、ACE 或 AHE 多个控制器。
