# 适配器与 Harness

## [src/corsi/agents/registry.py](../../../../src/corsi/agents/registry.py)

### normalize_options

Shared model/limit schema; a harness may register a stricter normalizer.

```python
normalize_options(config, *, base_dir=None)
```

### resolve

```python
resolve(reference)
```

### component

```python
component(reference, config)
```

### Harness

```python
resources: str
task: str
resource_manifest: str
worker: str | None = None
target: str = 'corsi.adapters.targets.harness.agent:AgentTarget'
candidate_check: str | None = None
smoke_resources: str | None = None
task_options: tuple = ()
task_kinds: tuple = ('text',)
model_api: bool = True
environment_check: str | None = None
environment_setup: str | None = None
resource_check: str | None = None
no_access: tuple = ('runtime/**', 'tools/**', 'agent.yaml', 'components.yaml')
normalize: str = 'corsi.agents.registry:normalize_options'
resource_profiles: tuple = ('text',)
instruction_file: str | None = None
evolution_profiles: tuple = ()
evolution_paths: tuple | None = None
resource_inventory: str | None = None
resource_target_options: tuple = ()
environment_load: str | None = None
container_entry: str | None = None
container_validate: str | None = None
wire_api: str = 'chat_completions'
broker_worker: bool = False
artifact_mounts: str | None = None
chat_sse_capability: str | None = None
uses_max_turns: bool = True
execution_options: str | None = None
preserve_instruction: bool = False
resource_guard: str | None = None
resource_validator: str | None = None
source_environment_check: str | None = None
external(self)
```

### harness

```python
harness(name)
```

### load_managed_environment

Read a selected backend's runtime paths without starting its interpreter.

```python
load_managed_environment(backend, directory)
```

### normalize_resource_validator

Interpret a frozen validator reference or a predecessor backend key.

```python
normalize_resource_validator(reference=None, *, legacy_backend=None)
```

### resource_validator

```python
resource_validator(reference=None)
```

## [src/corsi/adapters/targets/harness/agent.py](../../../../src/corsi/adapters/targets/harness/agent.py)

### AgentTarget

```python
allow_failure_scores(self)
usage_metric(self)
usage_provider(self)
usage_model(self)
normalize_config(cls, config, *, base_dir)
from_runtime(cls, config, runtime)
execute(self, snapshot_id, task, *, timeout)
execute_with_recovery(self, snapshot_id, task, *, timeout, previous_failures)
validate_candidate(self, files)
allows_incomplete_usage(evidence)
```

### classify_failure

```python
classify_failure(error, trace)
```

### LiteAgent 候选资源

在 `agent.yaml` 的 `tools` 中按工具名选择能力。每个 `tools/*.py` 模块用字面量列表 `TOOLS` 声明工具，并提供同名异步函数，例如 `web_fetch(args, invocation)`。一个模块可以声明多个工具。宿主读取声明，Task 加载所选模块。宿主按任务权限注册文件工具，Worker 在写回前用 Scope 核对实际改动。

主 Agent 和子 Agent 共享任务内的模型网关。使用 `max_calls` 配置模型请求上限，使用 `max_turns` 配置逻辑轮次。本机运行沿用宿主账户的操作系统权限。

选择 `web_search` 取得搜索结果链接，选择 `web_fetch` 按 URL 获取正文。工具返回最多 16000 个字符，超长时在返回文本内标注截断。网页操作经文档服务转发，模型账单只记录模型请求。使用 `web_search_url_env`、`web_fetch_url_env` 和 `web_api_key_env` 为本机 Target 和自动 Broker 引用文档服务设置。独立 Broker 从自身配置读取这些环境变量引用。

候选用 `rails: [review]` 启用 `rails/review.py`。文件导出继承 agent-core `AgentRail` 的 `Rail` 类。通过 `init(agent)` 和 `agent.register_tool(...)` 注册工具。框架按实际提供给模型的工具表分派调用。模型与工具调用前后可使用已有回调，例如在 `after_model_call` 更新 `ctx.inputs.response.content`。

用 `sub_agents: [evidence]` 选择 `sub_agents/evidence.md`。父模型看到名称和简介，调用 `delegate` 时显式提供任务。子模型以正文为系统提示词，以任务为用户消息。

```markdown
---
name: evidence
description: 检查给定证据能否支持候选答案。
tools: []
max_turns: 1
---

核对任务中列出的结论。指出哪些结论有直接证据，以及哪些结论需要补充材料。
```

委派共享当前任务的回合额度、截止时间和网关请求上限。父模型发起一次委派并在下一轮使用结果时，连同子模型的一轮共需三步。子模型只使用声明工具与父本轮授权工具的交集。

LiteAgent 配方使用 `rails/<name>.py`、`sub_agents/<name>.md` 和 `skills/<name>/SKILL.md`。Skill 元数据中的 `name` 与目录一致，并提供 `description`。可编辑路径和筛选条件直接引用这些资源。

## [adapters/workers/liteagent.py](../../../../adapters/workers/liteagent.py)

### LiteAgentWorker

Keep legacy file-only calls and the fixed Broker-only Agent resource mode.

```python
ask(self, prompt)
aask(self, prompt)
edit(self, checkout_dir, instruction, scope)
aedit(self, checkout_dir, instruction, scope)
```

## [adapters/benchmarks/searchqa/scoring.py](../../../../adapters/benchmarks/searchqa/scoring.py)

### normalize

```python
normalize(value, *, lite=False)
```

### metrics

```python
metrics(prediction, answers, *, lite=False)
```

## [adapters/benchmarks/searchqa/benchmark.py](../../../../adapters/benchmarks/searchqa/benchmark.py)

### SearchQA

```python
resolve_config(config, *, base_dir)
input_resources(cls, config)
prepare(cls, config, context)
create(cls, prepared, context)
grade(self, task, result, *, timeout)
```

### SearchQAText
