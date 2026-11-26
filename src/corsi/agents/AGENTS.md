# CO-RSI Harness 适配

本规范适用于 `src/corsi/agents/` 下的后端实现、资源声明和注册逻辑。每个 Harness 定义实验最多可以修改哪些资源，并负责用指定候选版本执行任务。实验可以收窄编辑范围，公共 `AgentTarget` 负责评估该版本。

## 模块职责

准备实验时，`run/harness.py` 根据注册项取得后端的资源声明和初始文件，生成 Recipe。运行时，评估器把快照编号和任务交给 `AgentTarget`。它展开该快照、创建工作目录、调用 runner，再将答案、轨迹和用量关联到本次任务。评分由 Benchmark 完成。

```text
agents/
├── registry.py                 # 后端名称、资源与运行入口
├── components.py               # 资源声明与编辑范围校验
├── miniagent/                  # 内置运行方式示例
└── jiuwenswarm/                # 外部进程运行方式示例
    ├── __init__.py             # 准备初始候选
    ├── resources.yaml          # 可编辑资源上限
    ├── seed/                   # 初始候选文件
    ├── smoke/                  # 接入验证样例
    ├── runner.py               # 校验候选、构造请求、调用上游
    ├── container_entry.py      # 在容器内将任务转换成 runner 调用
    └── runtime/                # 随框架部署的运行代码
        ├── entry.py            # 启动上游进程
        ├── output.py           # 处理上游输出
        ├── profile.py          # 部署运行 profile
        ├── prompt_guard.py     # 执行提示词约束
        └── skill_tools.py      # 支持受控 Skill 读取
adapters/targets/harness/agent.py # 统一执行快照并记录结果
run/harness.py            # 准备资源并装配 Recipe
```

新增后端时，将资源声明、初始资源准备和上游调用集中在 `agents/<后端名>/`，沿用公共 Target。上游 CLI 参数、Skill 安装位置等后端差异由 runner 处理。若需改变公共调用接口，应同时核对所有已注册 runner。[公共 Target](../adapters/targets/harness/agent.py) · [注册表](registry.py)

后端名写在目录中，文件名说明职责。下划线前缀用于明确的 Python 内部接口。按文件路径启动的脚本、按清单部署的模块以及容器启动模块，其名称和位置都是运行契约。简单后端可直接由 runner 调用上游。

`seed/` 的资源复制到初始候选。运行时从指定快照读取候选，`runtime/` 则随框架部署。普通任务和连续会话共享后端提供的脚本路径。profile 的部署清单和身份使用同一套文件定义，改名时同步更新独立进程导入和生成的扩展。容器入口负责校验任务并调用 runner，Broker 负责创建、超时和回收。

## 资源契约

**后端声明决定各类别的编辑上限。** 每个后端随包维护一份 `resources.yaml`，其中的路径相对于候选目录。实验声明的每条路径都必须落在后端的同名类别内，候选的实际改动还须落在本次实验允许的范围内。以下示例从 JiuwenSwarm 的资源声明中选取两个类别，并将 `prompt` 收窄到系统提示词：

```yaml
prompt:
  - prompts/system.md
skill:
  - skills/**
```

`skills/**` 匹配 `skills/` 下各级目录中的文件。实验可以把 `skill` 收窄为 `skills/strict_output/SKILL.md`，这样同目录的 `run.py` 就超出本轮编辑范围。把 `prompts/system.md` 声明为 `skill` 则跨越了类别边界，实验准备时会拒绝该配置。[JiuwenSwarm 声明](jiuwenswarm/resources.yaml) · [范围校验](components.py)

**执行时必须读取被评估的候选版本。** 种子只用于准备初始版本。每新增一种可优化资源，都应能指出 runner 从候选目录取哪份文件、上游在哪里接收它，以及生效需要什么条件。只读资源仍可参与执行，例如只编辑 Skill 的实验仍然使用固定的系统提示词。

**修改加载规则时须保留历史候选的选择语义。** JiuwenSwarm 新格式候选按目录发现 Skill，runner 校验元数据和读取权限后将其注册给上游。旧候选由 `agent.yaml` 显式选取 Skill；即使目录中存在 Skill，`skills: []` 也必须保持零注册。注册 Skill 使正文可供读取，实际读取应从工具轨迹验证。

## 后端接入

以 JiuwenSwarm 的系统提示词为例，`materialize_benchmark(destination)` 复制种子并生成初始候选。若优化器随后将提示词从 A 改为 B，评估 B 时，runner 必须打开 B 快照中的 `prompts/system.md`，把正文写入上游请求的 `agent.instructions`，再把题目写入 `input`。[资源准备](jiuwenswarm/__init__.py) · [运行实现](jiuwenswarm/runner.py)

在注册表中用稳定的后端名称关联下列入口。框架根据 `task` 引用，以 `(llm_config, **options)` 实例化 runner。后端专属运行选项通过 `task_options` 传入。[创建入口](../adapters/shared/backends.py)

| 注册项 | JiuwenSwarm 如何填写 |
|---|---|
| `resource_manifest` | `jiuwenswarm/resources.yaml`，路径相对于本包 |
| `resources` | `corsi.agents.jiuwenswarm:materialize_benchmark`，准备可运行的初始目录 |
| `task` | `corsi.agents.jiuwenswarm.runner:JiuwenSwarmAdapter`，提供任务执行入口 |
| `candidate_check` | `corsi.agents.jiuwenswarm.runner:validate_candidate`，检查候选资源能否被加载 |
| `instruction_file` | `prompts/system.md`，让指令优化策略定位实际系统提示词 |

候选校验函数接收 `validate_candidate(files, config)`。`files` 以相对路径索引快照文件，可从文件状态的 `.content` 取出字节。校验失败应在异常中指出具体资源。公共执行入口按以下形式调用 runner，方法须接受关键字参数 `ctx`，其中包含运行、任务和执行编号及截止时间。

```python
answer, trace, usage, error = runner.run_task(candidate_dir, question, working_dir, ctx=ctx)
```

模型后端使用 `UsageStats` 返回本次实际用量，完整记录包含调用次数及相符的输入、输出和总 token 数。未知用量按未知上报。普通执行失败应返回错误和已知轨迹；取消时清理 runner 启动的运行资源并传播取消信号。[用量检查](../substrate/metering/external_usage.py)

外部后端把环境实现和依赖声明放在 `agents/<后端>/`。注册表按调用阶段选择入口。JiuwenSwarm 的三个入口均在 [environment.py](jiuwenswarm/environment.py)。

| 注册项 | 调用时机与职责 |
|---|---|
| `environment_setup` | `corsi agent setup` 显式安装或复用受管环境。 |
| `environment_load` | 规划和普通 Doctor 读取环境元数据并校验路径，不启动后端程序。返回 `backend`、`source_dir` 和 `python_executable`，供框架装配。 |
| `environment_check` | `corsi agent check`、准备和受管执行校验已安装的环境。JiuwenSwarm 会启动独立解释器并核对依赖锁、源码提交与模块来源。 |

Target 按 `agent.backend` 和 `agent.environment` 读取环境。JiuwenSwarm 的新 Experiment Worker 默认通过 Broker Task 镜像执行，控制端不要求后端源码和解释器。显式 `agent.worker.execution: process` 后沿用原独立环境规则，可通过 `agent.worker.backend` 和 `agent.worker.environment` 选择环境。历史 Recipe 缺少内部执行选择字段时继续使用原 process Worker，不以注册表的默认能力切换已有运行。MiniAgent 使用框架所在的 Python 环境。下方案例以 JiuwenSwarm 做题、MiniAgent 编辑，权限限于 `prompt`。[实验示例](../../../experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml)

## 变更验证

根据改动选择能观察到实际行为的测试。新增后端时，应使用自己的注册名和候选资源走公共入口。下表给出的 JiuwenSwarm 用例可以作为参照。

| 改动对象 | 必须观察到的行为 | 测试入口 |
|---|---|---|
| 资源声明与解析 | 同类别的精确文件可被选中，越界路径和跨类别声明在准备时被拒绝 | `test_experiment_plan_checks_paths_within_registered_category` |
| runner 加载候选 | 用 A、B 两个快照运行同一道题，上游请求或加载文件分别出现 A、B 的标记；执行结果关联正确的快照 | `test_agent_target_consumes_each_snapshot_and_preserves_legacy_zero_skills`、`test_prompt_loading_and_session_isolation` |
| Skill 注册与读取 | 上游能读取本次候选的 Skill 正文，工具返回的标记进入后续模型请求 | `test_actual_native_skill_read_and_private_path_rejection` |
| 注册、装配与恢复 | 从实验入口准备 Recipe、执行评估并恢复；历史候选按原来的启用列表运行 | `test_public_experiment_recipe_eval_and_resume`、`test_legacy_zero_skills_keeps_explicit_selection` |
| 运行文件和身份 | 普通任务、连续会话和 Broker 均定位后端入口。profile 清单和 SHA 在控制端、原生进程和 Task 镜像一致 | `test_jiuwenswarm_profile.py`、`test_continuous_session_starts_runtime_and_resumes_history`、`test_jiuwenswarm_broker_native.py`、`test_jiuwenswarm_skill_task.py` |

在已安装项目依赖的环境中，从仓库根目录 运行离线契约测试。原生集成测试需要受管 Linux 环境，`CORSI_JIUWEN_ENVIRONMENT` 指向已准备的 JiuwenSwarm 环境，测试使用真实进程和本地模型服务。

```bash
PYTHONPATH=src:. python -m pytest -q tests/run/test_harness_selection.py
PYTHONPATH=src:. python -m pytest -q tests/agents/jiuwenswarm/test_jiuwenswarm_profile.py tests/adapters/workers/continuous_session/test_continuous_session_jiuwenswarm.py
PYTHONPATH=src:. python -m pytest -q -rs tests/integration/harness/test_jiuwenswarm_native.py tests/integration/harness/test_jiuwenswarm_skill_profile.py
# CORSI_JIUWEN_TASK_IMAGE 指向与控制端同版本的 Task 镜像，并提供 Docker socket
PYTHONPATH=src:. python -m pytest -q -rs tests/integration/sandbox/test_jiuwenswarm_broker_native.py tests/integration/harness/test_jiuwenswarm_skill_task.py
```

资源类别、Scope 和装配入口见[组件绑定](../../../docs/zh/explanation/evolution-process.md#组件怎样绑定) · [Scope 与候选快照](../../../docs/zh/explanation/evolution-process.md#scope-怎样约束修改)，运行环境及支持项见[支持清单](../../../docs/zh/reference/supported-components.md)。

## 固定内核与源码角色

源码实验使用独立的 Target 注册名，准备时绑定固定来源、依赖和构建身份；只有显式 setup 才获取或安装。source_environment_check 允许 agent check 检查已准备的源码目录，不将源码后端误判为需要本地解释器的固定环境后端。源码 Target 不自动提供 Worker，配方须单独选择修改者。

候选源码产物由可信准备入口发布，Broker 与 Task 核对同一身份后只读挂载到任务。已登记产物丢失或损坏不能静默重建替换；稳定逻辑调用与恢复复用仍由内核负责。JiuwenSwarm 的具体身份、发布和兼容契约见[Agent 组件规约](../../../.agents/agent-docs/specs/corsi/S_15_agent-components.md#jiuwenswarm-统一-broker-worker-与源码-target)。