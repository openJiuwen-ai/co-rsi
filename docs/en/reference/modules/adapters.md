# Adapters and harnesses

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
