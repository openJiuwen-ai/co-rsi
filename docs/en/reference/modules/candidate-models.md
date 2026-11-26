# Candidate and version models

## [src/corsi/contracts/models.py](../../../../src/corsi/contracts/models.py)

### Stage

### AttemptStatus

### VersionSummary

An eligible version reference, with no files or Test results.

```python
snapshot_id: str
val_score: float | None = None
accepted_order: int = 0
metrics: dict = field(default_factory=dict)
metric_definitions: dict = field(default_factory=dict)
conditions_id: str | None = None
per_task: dict[str, float] = field(default_factory=dict)
```

### AttemptSummary

History is informative and does not grant parent-selection eligibility.

```python
attempt_id: str
parent_id: str | None
candidate_id: str | None
status: AttemptStatus
reason: str
failed_stage: Stage | None = None
```

### ScopeSpec

```python
editable_globs: tuple[str, ...]
readonly_globs: tuple[str, ...] = ()
no_access_globs: tuple[str, ...] = ()
```

### FileAccess

A resolved Scope classification; matching rules belong to Scope.

### FileState

```python
content: bytes
executable: bool = False
```

### Snapshot

Full immutable managed-file state, owned by the substrate.

```python
snapshot_id: str
parent_id: str | None
root_id: str
files: Mapping[str, FileState]
```

### validate_relative_path

Require portable, canonical file names at the view boundary.

```python
validate_relative_path(path: str) -> None
```

### ScopeView

Only substrate-selected visible files; never a complete snapshot handle.

```python
snapshot_id: str
files: Mapping[str, bytes]
```

### FileChange

A substrate-produced change, not a Optimize declaration.

```python
path: str
kind: Literal['added', 'modified', 'deleted']
```

### TrainTask

```python
task_id: str
prompt: str
```

### CachedRollout

Metadata for Train results the substrate has made available for reuse.

```python
result_id: str
snapshot_id: str
task_ids: tuple[str, ...]
report: dict = field(default_factory=dict)
```

### Selection

```python
parent_id: str
```

### RolloutPlan

```python
task_ids: tuple[str, ...]
reuse_result_id: str | None = None
```

### DiagnosticFinding

```python
observation: str
hypothesis: str
task_ids: tuple[str, ...]
paths: tuple[str, ...]
components: tuple[str, ...]
insufficient_evidence: str
```

### ChangeSummary

Visible diff evidence, scoped to one parent and Train condition set.

```python
parent_id: str
conditions_id: str
fingerprint: str
tokens: tuple[str, ...]
```

### DiagnosisReport

```python
parent_snapshot_id: str
summary: str
findings: tuple[DiagnosticFinding, ...] = ()
plan: str | None = None
```

### ExperienceInput

```python
run_id: str
attempt_id: str
tasks: tuple[dict, ...]
parent_id: str | None
candidate_id: str | None
status: str
changes: tuple[dict, ...] = ()
evaluations: tuple[dict, ...] = ()
```

### ExperienceSummary

```python
text: str
```

### Decision

```python
accepted: bool
reason: str
```

### ArtifactRef

A named JSON artifact from an earlier managed call in the same run.

```python
call_key: str
name: str
```

### OperatorContext

Call identity, scalar configuration and stage-visible structured inputs.

```python
call_id: str
config: Mapping[str, ConfigValue] = field(default_factory=dict)
inputs: Mapping[str, object] = field(default_factory=dict)
```
