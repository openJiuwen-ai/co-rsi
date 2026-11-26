# Scheduling and recovery

## [src/corsi/kernel/runtime.py](../../../../src/corsi/kernel/runtime.py)

### operator_class

```python
operator_class(spec)
```

### implementation

```python
implementation(spec, method)
```

### Kernel

```python
close(self)
run(self, root)
evaluate_frozen_owned(self, root, *, initialization)
evaluate_owned(self, snapshot_id, split, *, evaluation_id, initialization)
audit(self, snapshot_id, *, evaluation_id='test-audit')
```
