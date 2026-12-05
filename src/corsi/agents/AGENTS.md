# CO-RSI Harness 适配

本规范适用于 `src/corsi/agents/` 下的后端实现、资源声明和注册逻辑。每个 Harness 定义实验最多可以修改哪些资源，并负责用指定候选版本执行任务。实验可以收窄编辑范围，公共 `AgentTarget` 负责评估该版本。

## 模块职责

准备实验时，`run/harness.py` 根据注册项取得后端的资源声明和初始文件，生成 Recipe。运行时，评估器把快照编号和任务交给 `AgentTarget`。它展开该快照、创建工作目录、调用 runner，再将答案、轨迹和用量关联到本次任务。评分由 Benchmark 完成。

```text
agents/
├── registry.py                 # 后端名称、资源与运行入口
├── components.py               # 资源声明与编辑范围校验
├── liteagent/                  # 内置运行方式示例
└── jiuwenswarm/                # 外部进程运行方式示例
    ├── __init__.py             # 准备初始候选
    ├── resources.yaml          # 可编辑资源上限
    ├── seed/                   # 初始候选文件
    ├── smoke/                  # 接入验证样例
    ├── runner.py               # 校验候选、构造请求、调用上游
    └── runtime/                # 随框架部署的运行代码
        ├── run_agent.py        # 子进程内调用上游
        ├── output.py           # 处理上游输出
        ├── profile.py          # 部署运行 profile
        ├── prompt_guard.py     # 执行提示词约束
        └── skill_tools.py      # 支持受控 Skill 读取
adapters/targets/harness/agent.py # 统一执行快照并记录结果
run/harness.py            # 准备资源并装配 Recipe
```

新增后端时，将资源声明、初始资源准备和上游调用集中在 `agents/<后端名>/`，沿用公共 Target。上游 CLI 参数、Skill 安装位置等后端差异由 runner 处理。若需改变公共调用接口，应同时核对所有已注册 runner。[公共 Target](../adapters/targets/harness/agent.py) · [注册表](registry.py)

后端名写在目录中，文件名说明职责。下划线前缀用于明确的 Python 内部接口。按文件路径启动的脚本、按清单部署的模块以及容器启动模块，其名称和位置都是运行契约。简单后端可直接由 runner 调用上游。

`seed/` 的资源复制到初始候选。运行时从指定快照读取候选，`runtime/` 则随框架部署。普通任务和连续会话共享后端提供的脚本路径。profile 的部署清单和身份使用同一套文件定义，改名时同步更新独立进程导入和生成的扩展。框架的 Harness 派发入口选择宿主 runner 或 Broker。容器启动包装和任务协议由 adapters 维护。Target 和 Worker 的适配器解释任务角色，把候选目录、工作目录、工具限制和可选源码产物交给后端。runner 接收后端执行输入，框架任务包与 Worker 操作名在适配器内消费。固定版与源码版由后端 runner 装配。Broker 负责创建、超时和回收。runner 可将进程管理放进 process 模块；采用独立 Python 脚本时使用 runtime/run_agent.py 作为子进程入口。直接调用 SDK 或 CLI 的后端按需拆分。

## 新接入的执行边界

- 在注册项声明平台、依赖、镜像、协议和支持的角色。每个后端在 `runner.py` 提供唯一的 Target 运行逻辑，接收框架已选的资源目录、题目、工作目录和可选的可执行产物。宿主、容器与源码注册名复用该逻辑。
- 框架持有快照身份，负责派发、任务包、工作目录、截止时间及取消回收。runner 装配上游环境和资源，使用真实进程或 SDK 启动任务，并返回轨迹、用量与终态。同一次任务只装配选中版本的资源。跨轮历史、会话复用和工具授权由调用方管理。
- 工具从运行时注入的配置读取服务地址、凭据和超时，向各自服务发请求。网络放行由受信任配置和运行环境执行。可编辑资源不能扩大网络授权，快照只记录配置引用。容器路径必须保留端点隔离。
- 框架从 `substrate/sandbox/gateways/` 组装和管理 Chat Completions、Responses 或 Messages 出口。出口在转发前核对额度、协议与凭据，响应后记录实际用量。框架持有真实模型密钥，LiteAgent 运行时使用分配的地址和任务 token 构造客户端。

## 资源契约

**后端声明决定各类别的编辑上限。** 每个后端随包维护一份 `resources.yaml`，在后端名称下直接声明类别。固定版与源码版共享文件，固定版注册项选取适用类别。清单中的路径相对于候选目录。准备时把生效声明写入候选的 `components.yaml`。实验声明的每条路径都必须落在后端的同名类别内，候选的实际改动还须落在本次实验允许的范围内。以下示例从 JiuwenSwarm 的资源声明中选取两个类别，并将 `prompt` 收窄到系统提示词：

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
| `scoped_resource_check` | 可选，检查 Filter 可见的相对路径与字节，隐藏的固定文件可缺席。通用算子通过注册表调用所选后端的规则。 |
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

Target 按 `agent.backend` 和 `agent.environment` 读取环境。JiuwenSwarm 的新 Experiment Worker 默认通过 Broker Task 镜像执行，控制端不要求后端源码和解释器。显式 `agent.worker.execution: process` 后沿用原独立环境规则，可通过 `agent.worker.backend` 和 `agent.worker.environment` 选择环境。历史 Recipe 缺少内部执行选择字段时继续使用原 process Worker，不以注册表的默认能力切换已有运行。LiteAgent 使用框架所在的 Python 环境。下方案例以 JiuwenSwarm 做题、LiteAgent 编辑，权限限于 `prompt`。[实验示例](../../../experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml)

## 变更验证

按[全仓测试规范](../../../docs/testing.md)确定可观测断言，从[Harness 专项验证](../../../tests/README.md#harness-专项验证)选择复测入口。

资源类别、Scope 和装配入口见[组件绑定](../../../docs/zh/explanation/evolution-process.md#组件怎样绑定) · [Scope 与候选快照](../../../docs/zh/explanation/evolution-process.md#scope-怎样约束修改)，运行环境及支持项见[支持清单](../../../docs/zh/reference/supported-components.md)。

## 固定内核与源码角色

源码实验使用独立的 Target 注册名，准备时绑定固定来源、依赖和构建身份；只有显式 setup 才获取或安装。source_environment_check 允许 agent check 检查已准备的源码目录，不将源码后端误判为需要本地解释器的固定环境后端。源码 Target 不自动提供 Worker，配方须单独选择修改者。

候选源码产物由可信准备入口发布，Broker 与 Task 核对同一身份后只读挂载到任务。已登记产物丢失或损坏不能静默重建替换；稳定逻辑调用与恢复复用仍由内核负责。JiuwenSwarm 的具体身份、发布和兼容契约见[Agent 组件规约](../../../.agents/agent-docs/specs/S-15-agent-components.md#jiuwenswarm-统一-broker-worker-与源码-target)。