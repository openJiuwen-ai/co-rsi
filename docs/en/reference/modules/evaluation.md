# Evaluation and records

## [src/corsi/contracts/evaluation.py](../../../../src/corsi/contracts/evaluation.py)

### EvaluationConditions

```python
tasks: list[list[str]]
repetitions: int
seed: int | None
grader: str
runtime: str
metrics: dict
failure_scores: dict[str, float]
execution_timeout: float
grading_timeout: float
require_all_graded: NotRequired[bool]
require_all_attempted: NotRequired[bool]
```

### TaskEvalResult

```python
task_id: str
repetition: int
snapshot_id: str
status: str
scores: dict[str, float]
calls: list[dict]
public_feedback: NotRequired[dict]
```

### EvalReport

```python
run_id: str
evaluation_id: str
snapshot_id: str
split: str
conditions: EvaluationConditions
items: list[TaskEvalResult]
metrics: dict[str, float]
complete: bool
planned: int
valid: int
errors: int
cancelled: int
not_started: int
coverage: float
denominator: int
missing_policy: str
failure_scored: int
```

### validate_report

Validate identities and completeness independently of result order.

```python
validate_report(report: dict) -> None
```

### validate_comparable

```python
validate_comparable(candidate: dict, parent: dict) -> None
```

## [src/corsi/contracts/records.py](../../../../src/corsi/contracts/records.py)

### SnapshotRef

```python
run_id: str
snapshot_id: str
```

### EvaluationRef

```python
run_id: str
evaluation_id: str
```

### ArtifactRef

```python
path: str
sha256: str
```

### ArchiveEvent

```python
record_id: str
run_id: str
occurred_at: str
kind: Literal['runtime_recorded', 'call_result', 'recovery_recorded', 'usage_recorded', 'snapshot_recorded', 'version_promoted', 'version_activated', 'attempt_started', 'stage_result', 'evaluation_recorded', 'attempt_finished', 'experience_recorded', 'corrupted_record']
action: NotRequired[Literal['reused', 'reconciled']]
schema_version: NotRequired[int]
source: NotRequired[str]
observed_at: NotRequired[str]
call_id: NotRequired[str]
execution_id: NotRequired[str]
trace_id: NotRequired[str]
span_id: NotRequired[str]
parent_span_id: NotRequired[str]
attempt_id: NotRequired[str]
stage: NotRequired[str]
status: NotRequired[str]
reason: NotRequired[str]
failure_kind: NotRequired[Literal['operator', 'infrastructure']]
snapshot: NotRequired[SnapshotRef]
parent: NotRequired[SnapshotRef]
candidate: NotRequired[SnapshotRef]
evaluation_id: NotRequired[str]
purpose: NotRequired[Literal['train', 'probe', 'val', 'test']]
conditions: NotRequired[dict]
evaluation_refs: NotRequired[list[EvaluationRef]]
artifacts: NotRequired[list[ArtifactRef]]
metrics: NotRequired[dict[str, int | float | None]]
usage: NotRequired[dict[str, int | float | None]]
metadata: NotRequired[dict]
raw: NotRequired[dict[str, str]]
experience: NotRequired[dict]
```

### ArchiveRecord

```python
sequence: int
event: ArchiveEvent
```
