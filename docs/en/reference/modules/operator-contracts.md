# Stage operator contracts

## [src/corsi/contracts/interfaces.py](../../../../src/corsi/contracts/interfaces.py)

### ModelCalls

Model access already bound to substrate-owned usage attribution.

```python
invoke(self, **kwargs) -> object
stream(self, **kwargs) -> AsyncIterator[object]
```

### CandidateWorkspace

Scope-visible candidate files; the implementation enforces every write.

```python
parent_id(self) -> str
list_paths(self) -> tuple[str, ...]
access(self, path: str) -> str
read_bytes(self, path: str) -> bytes
write_bytes(self, path: str, content: bytes) -> None
delete(self, path: str) -> None
```

### TrainProbe

Only the supplied parent/candidate and allowed Train tasks may be probed.

```python
run(self, snapshot_id: str, task_ids: tuple[str, ...]) -> EvalReport
```

### DiagnoseContext

```python
experiences: tuple[dict, ...] = ()
record: Callable[[str, object], None] | None = None
model: ModelCalls | None = None
ask: Callable[[str], str] | None = None
history: 'HistoryQuery | None' = None
```

### HistoryQuery

Read existing run evidence through the current Scope and feedback rules.

```python
query(self, request: dict) -> dict
```

### OptimizeContext

```python
experiences: tuple[dict, ...] = ()
history: tuple[AttemptSummary, ...] = ()
record: Callable[[str, object], None] | None = None
model: ModelCalls | None = None
ask: Callable[[str], str] | None = None
```

### ExperienceContext

```python
record: Callable[[str, object], None] | None = None
model: ModelCalls | None = None
```

### ExperienceOperator

```python
summarize(self, evidence: ExperienceInput, ctx: ExperienceContext) -> ExperienceSummary
```

### FilterContext

```python
history: tuple[ChangeSummary, ...] = ()
probe: TrainProbe | None = None
record: Callable[[str, object], None] | None = None
model: ModelCalls | None = None
```

### GateContext

```python
record: Callable[[str, object], None] | None = None
```

### SelectOperator

Choose one of the eligible parents for the current attempt.

```python
select(self, versions: tuple[VersionSummary, ...], history: tuple[AttemptSummary, ...], ctx: OperatorContext) -> Selection
```

### RolloutOperator

Plan Train execution or request compatible recorded evidence.

```python
plan_rollout(self, parent: VersionSummary, train_tasks: tuple[TrainTask, ...], cached_results: tuple[CachedRollout, ...], ctx: OperatorContext) -> RolloutPlan
```

### DiagnoseOperator

Interpret public Train evidence for the selected parent.

```python
provided_plan_formats: tuple[str, ...] = ()
diagnose(self, parent: ScopeView, rollout: EvalReport, ctx: DiagnoseContext) -> DiagnosisReport
```

### OptimizeOperator

Modify the candidate through Scope-checked file capabilities.

```python
required_plan_format: str | None = None
mutate(self, *args, **kwargs)
optimize(self, candidate: CandidateWorkspace, diagnosis: DiagnosisReport, ctx: OptimizeContext) -> None
```

### BatchScoreOperator

Choose one shared Train task set for the submitted batch.

```python
plan_scores(self, candidates: tuple[str, ...], train_tasks: tuple[TrainTask, ...], ctx: OperatorContext) -> dict
```

### FilterOperator

Check whether a candidate may proceed to formal evaluation.

```python
check(self, parent: ScopeView, candidate: ScopeView, diff: tuple[FileChange, ...], rollout: EvalReport, ctx: FilterContext) -> Decision
```

### GateOperator

Admit candidates using comparable formal evaluation results.

```python
decide(self, candidate_val: EvalReport, parent_val: EvalReport, ctx: OperatorContext) -> Decision
```

### PairwiseEvaluator

Optional evaluation port (``evaluation.pairwise``): compare candidate with parent directly.

```python
compare(self, parent: str, candidate: str, *, context: dict) -> dict
```

### PairedGateOperator

Optional Gate protocol used when a pairwise evaluator is configured; otherwise ``decide``.

```python
decide_paired(self, candidate_gate: EvalReport, parent_gate: EvalReport, pairwise: dict, ctx: OperatorContext) -> Decision
```
