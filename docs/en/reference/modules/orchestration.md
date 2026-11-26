# Stage binding and managed calls

## [src/corsi/orchestration/operators.py](../../../../src/corsi/orchestration/operators.py)

### OperatorBindings

## [src/corsi/orchestration/context.py](../../../../src/corsi/orchestration/context.py)

### OrchestrationContext

```python
config: Mapping
operators: object
runtime: object
root: str
```

## [src/corsi/orchestration/runtime.py](../../../../src/corsi/orchestration/runtime.py)

### CallResult

```python
key: str
value: object = None
error: Exception | None = None
failed(self)
```

### BoundOperator

A stage with substrate-owned input adaptation and output validation.

```python
stage: str
prepare: object
validate: object
complete: object = None
role: str | None = None
managed_inputs: bool = False
```

### OrchestrationRuntime

```python
run_id(self)
call(self, operator, *, input, key, adapt_inputs=None)
map(self, operator, *, inputs, keys, batch_key=None, max_concurrency=None)
load_state(self, key)
save_state(self, *, key, value)
max_attempts(self)
terminal(self, attempt)
started(self, attempt)
start(self, attempt, *, parent=None)
parent(self, attempt)
register_parent(self, attempt, parent)
stop_reason(self)
context(self, attempt)
versions(self, ids)
rollout_input(self, attempt, parent, ctx, *, key=None)
record_candidate(self, attempt, parent, mutation, report)
gate_reports(self, attempt, parent, candidate, *, parent_report=None, score_train=True)
finish_attempt(self, attempt, status, reason, **fields)
retain_update(self, attempt, parent, candidate, reason, *, reports=(), decision=None)
conclude_gate(self, attempt, parent, candidate, decision, reports, *, accept, admission=False)
fail(self, attempt, reason)
record_experience(self, event, *, parent_val_evaluation=None, respect_run_stop=False)
finish(self, reason, versions)
config(self)
tasks(self)
metric_calls(self)
validation_report(self, snapshot_id)
snapshot(self, snapshot_id)
record(self, key, value)
promote(self, snapshot_id, *, key)
load_record(self, key)
result(self, key)
inherit(self, attempt, source, stages)
view(self, snapshot_id)
checkpoint(self, label)
evaluate(self, key, snapshot_id, split, attempt=None, task_ids=None, **options)
accepted_versions(self)
policy(self, key, spec, method, args, validate, *, stage)
require_recorded_report(self, report)
evaluation_report(self, evaluation_id)
artifact(self, call_key, name, *, max_bytes=None, required=False)
activate(self, snapshot_id, *, key)
version_state(self)
finish_selected(self, reason, versions, selected, **fields)
evaluation_refs(self, reports)
record_result(self, attempt, stage, result)
validate_group_candidate(self, parent, candidate, role)
commit_group(self, key, parent, roles, attempts)
evaluate_many(self, requests, *, parallelism)
```
