# Report generation and comparison

## [src/corsi/reports/reading.py](../../../../src/corsi/reports/reading.py)

### decision_reason

```python
decision_reason(reason)
```

### condition

```python
condition(config)
```

### score_protocol

Name the frozen answer protocol; never infer evidence scores from a task name.

```python
score_protocol(config)
```

### score

```python
score(config, final)
```

### percentage_score

```python
percentage_score(config, final)
```

### stage_label

```python
stage_label(evaluation)
```

### overview

```python
overview(config, facts, final, state, attempts, evolution, recent, *, failure=None, pool=(), has_changes=True, usage_context=None, composition=None)
```

### console

```python
console(result)
```

### transfer_changes

```python
transfer_changes(root, config)
```

### changes

```python
changes(root, report, attempts)
```

## [src/corsi/reports/comparison.py](../../../../src/corsi/reports/comparison.py)

### require

```python
require(condition, message)
```

### tree

```python
tree(directory)
```

### states

```python
states(files)
```

### snapshot

```python
snapshot(directory, version)
```

### prepared_target

```python
prepared_target(root)
```

### dataset_member_paths

Interpret declared split filenames without rewriting frozen input bytes.

```python
dataset_member_paths(root, counts)
```

### actual_target_models

Read actual model identities from trusted metering, never environment names.

```python
actual_target_models(directory, report)
```

### check_actual_models

```python
check_actual_models(experiments, *, reader=None)
```

### transfer_inputs

Revalidate a frozen transfer's source and bytes; stored audits are not authority.

```python
transfer_inputs(candidate, config, *, source_run=None)
```

### check_inputs

```python
check_inputs(baseline, candidate)
```

## [src/corsi/reports/publication.py](../../../../src/corsi/reports/publication.py)

### root_path

```python
root_path(directory)
```

### clean

```python
clean(value)
```

### publish

```python
publish(root, relative, value)
```

### owner

```python
owner(root, relative)
```

### metadata

```python
metadata(root, *, canonical=True)
```

### execution_config

```python
execution_config(meta)
```

### md

```python
md(value)
```

### csv_text

```python
csv_text(columns, rows)
```

### summarize

```python
summarize(directory)
```

### batch_index

```python
batch_index(directory)
```
