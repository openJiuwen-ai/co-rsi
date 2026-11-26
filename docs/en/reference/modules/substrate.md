# Scope and snapshot storage

## [src/corsi/substrate/storage/scope_guard.py](../../../../src/corsi/substrate/storage/scope_guard.py)

### ScopeConfigurationError

An unsupported or unsafe rule must be corrected before using a Scope.

### ScopeWarning

A valid Scope configuration or view grants no file visibility.

### RuleMatch

```python
access: FileAccess
pattern: str
```

### ScopeViolationDetail

Safe to pass to an operator: rule metadata only, with no file contents.

```python
path: str
kind: Literal['added', 'modified', 'deleted']
access: FileAccess
matched_rules: tuple[RuleMatch, ...]
```

### ScopeGuard

Validated rules fixed for one attempt; new rules require a new instance.

```python
spec: ScopeSpec
_rules: tuple[tuple[RuleMatch, re.Pattern[str]], ...] = field(init=False, repr=False)
matching_rules(self, path: str) -> tuple[RuleMatch, ...]
resolve(self, path: str) -> FileAccess
visible_paths(self, paths: Iterable[str], *, warn: bool=True) -> tuple[str, ...]
violations(self, diff: Iterable[FileChange]) -> tuple[ScopeViolationDetail, ...]
```

## [src/corsi/substrate/storage/snapshot_store.py](../../../../src/corsi/substrate/storage/snapshot_store.py)

### SnapshotError

A snapshot operation failed without delivering a usable result.

### ScopeViolation

### FileRules

Run-fixed file selection policy; callbacks are trusted substrate code.

```python
managed: Callable[[str], bool]
description: str
exclude: Callable[[str], bool] | None = None
excludes(self, path: str, *, directory: bool=False) -> bool
```

### CandidateResult

A saved candidate or an explicit no-change result, never a promotion.

```python
snapshot: Snapshot | None
diff: tuple[FileChange, ...]
no_change(self) -> bool
```

### build_snapshot

Construct a root or successor with canonical identity and owned file state.

```python
build_snapshot(files: Mapping[str, FileState], *, parent: Snapshot | None=None) -> Snapshot
```

### actual_diff

```python
actual_diff(before: Mapping[str, FileState], after: Mapping[str, FileState]) -> tuple[FileChange, ...]
```

### format_diff

Human-readable display only; authorization always uses actual_diff.

```python
format_diff(before: Mapping[str, FileState], after: Mapping[str, FileState]) -> str
```

### CandidateDirectory

CandidateWorkspace capability backed by an independently materialized tree.

```python
path: Path
parent_id: str
scope: ScopeGuard
max_operations: int | None = None
resource_validator: Callable[[bytes], object] | None = None
_operations: int = field(default=0, init=False)
list_paths(self) -> tuple[str, ...]
access(self, path: str) -> str
read_bytes(self, path: str) -> bytes
write_bytes(self, path: str, content: bytes) -> None
delete(self, path: str) -> None
```

### SnapshotStore

```python
save(self, snapshot: Snapshot) -> Snapshot
load(self, snapshot_id: str) -> Snapshot
capture(self, source: Path, paths: Iterable[str]) -> Snapshot
view(self, snapshot: Snapshot, scope: ScopeGuard) -> ScopeView
materialize(self, snapshot: Snapshot, *, workspace_parent: Path | None=None) -> Iterator[Path]
edit(self, parent: Snapshot, scope: ScopeGuard, *, workspace_parent: Path | None=None) -> Iterator[CandidateDirectory]
create_candidate(self, parent: Snapshot, workspace: CandidateDirectory, *, validate=None) -> CandidateResult
```
