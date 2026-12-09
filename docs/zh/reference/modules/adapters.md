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
target: str = 'adapters.targets.harness.agent:AgentTarget'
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

容器规格和请求超时可在 Experiment 的 `agent.target` 或 `agent.worker` 下声明。以下字段也可放入对应的 Recipe 容器适配器配置。

```yaml
container_resources:
  memory_mib: 1024
  cpus: 1.5
  pids: 128
model_request_timeout: 30
gateway_binding: optimize
max_calls: 6
model_roles:
  proposer:
    reasoning_effort: low
    temperature: 0.2
    max_calls: 2
  researcher:
    upstream: research
    reasoning_effort: high
    temperature: 0.8
    model_request_timeout: 45
```

`timeout` 约束 Task 或 Worker 执行，`model_request_timeout` 约束一次上游请求。阶段和运行期限分别由 `loop.stage_timeout`、`loop.total_timeout` 控制。容器默认内存为 2048 MiB、PIDs 为 512，CPU 沿用 Docker 默认。部署可设置 `CORSI_BROKER_MAX_MEMORY_MIB`、`CORSI_BROKER_MAX_CPUS`、`CORSI_BROKER_MAX_PIDS` 和 `CORSI_BROKER_MAX_MODEL_REQUEST_TIMEOUT`。显式请求超限时，Broker 预检报告请求值和允许值。

本机自动 Broker 的物理调用上限优先取 Experiment 的 `broker.max_calls`，其次取宿主环境的 `CORSI_BROKER_MAX_CALLS`。设置任一上限时，Target 和 Worker 的请求均受其约束。两者均未设置时，Target 的上限默认为 11，Recipe 显式声明更高的 `max_calls` 可提高上限，Worker 的上限取操作的 `max_calls` 或有效轮数。外部 Broker 的上限由服务部署配置决定，CLI 在派发前核对。

`gateway_binding` 选择 Task 的默认模型配置，默认绑定名为模型名。未声明 `upstream` 的角色继续使用默认上游，可独立声明 `temperature`、推理参数、输出上限、请求超时和子额度。声明 `upstream` 时，角色使用部署批准的别名解析模型、地址和凭据。所有角色共用 Task 的 `max_calls` 和网关协议。

本地自动 Broker 支持用宿主 YAML 文件声明角色上游。设置 `CORSI_BROKER_ROLE_UPSTREAMS_FILE` 指向该文件，例如 `/etc/corsi/role-upstreams.yaml`。文件中的别名可直接填写模型名和地址，凭据来自指定环境变量。

```yaml
model_bindings:
  research:
    model_name: research-model
    base_url: https://models.example.com/v1
    api_key_env: RESEARCH_API_KEY
```

也可用 `model_env`、`base_url_env` 分别引用模型名和地址。指定文件时以文件为准；省略文件路径时继续读取旧的 `CORSI_BROKER_ROLE_UPSTREAMS` JSON 映射。

外部 Broker 在 `model_bindings` 中配置默认绑定与各个上游别名，字段沿用原 `model`。在默认绑定的 `model_roles` 中批准角色及其参数，Recipe 声明应与部署批准值一致。别名对应配置的模型输出上限同时约束该角色。显式使用 `upstream` 或 `temperature` 需要 Broker 支持 `model_role_upstreams_v1`。

使用同名委派的 LiteAgent Task 会选择相应角色。自定义 Task 可以使用 `X-Corsi-Model-Role` 请求头，或将网关 SDK 的 base URL 设为 `http://model-egress:8080/roles/<角色>/v1`。

角色子额度用尽时，该角色的后续请求收到 HTTP 429 和 `model_role_call_budget`。其他角色仍可使用 Task 的剩余额度。Task 成功结束时照常交付输出，编辑 Worker 同时取回工作区。查看 `trusted_model_gateway.role_budget_rejections` 可确认被拒角色、原因和次数。Task 共享额度用尽后，请求被拒时标记 `budget_exhausted`，并在 `task_budget_rejections` 中记录各被拒角色的次数。

查看容器回执的 `container_resources` 核对实际规格。网关记录 `model_role`、已生效的请求参数和物理请求用量。用量报告在 `usage_context.model_roles` 按阶段、角色和实际请求模型汇总，不完整的角色用量保留未知值。混合模型的聚合账单保留总调用数和 token 数，单模型成本估算留空。

#### 回收执行产物

在容器 `agent.target` 中声明 `execution_artifacts`，由 Broker 保存 stdout、stderr 和指定结果文件。路径相对容器中的 `/tmp/task`，值为 `true` 表示必需。使用空映射只收集日志。Broker 预检需要 `execution_artifacts_v1`。

```yaml
execution_artifacts:
  results/summary.json: true
  results/debug.txt: false
max_artifact_bytes: 32 * 1024 * 1024
```

逐次评测的执行回执包含私有产物清单。查看 `@logs` 或文件条目的保留长度、完整性、原因和归档引用。缺失或截断的必需产物使评测证据不完整，不能据此认定正式评测完成。拥有运行目录读取权限的调用方可用 `Archive.read_artifact_range(record_id, path, offset=..., limit=...)` 按字节读取已被记录引用的产物，每次最多 1 MiB。路径和记录 ID 可从 `corsi.views.reading.execution_artifact_manifests` 对应的评测记录取得。

Broker 在容器启动前连接 Docker 输出流。每项默认保留开头 64 MiB。运行和部署的字节限额均接受正整数或整数乘积，YAML 中可直接写 `128 * 1024 * 1024`，配置加载时计算为字节数。自动 Broker 从启动命令的环境读取 `CORSI_BROKER_MAX_ARTIFACT_BYTES`，独立 Broker 从服务进程环境读取。运行可用 `max_artifact_bytes` 为合并日志和每个文件设置相同的单项字节上限。显式设置需要支持 `artifact_size_limit_v1` 的 Broker，请求超过部署上限时预检报错。

产物超过上限时，从清单查看 `reason: size_limit`、`length` 和 `retained_bytes`。可选产物的前缀仍可读取，必需产物截断记为证据不完整。内联日志摘要和工作区传输仍应用原有大小限制。归档确认或 24 小时到期后释放 Broker 副本。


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

## [adapters/workers/liteagent/worker.py](../../../../adapters/workers/liteagent/worker.py)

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
