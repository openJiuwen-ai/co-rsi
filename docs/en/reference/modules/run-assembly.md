# Recipe and component registration

## [src/corsi/kernel/recipe.py](../../../../src/corsi/kernel/recipe.py)

### RecipeError

### ResolvedRecipe

```python
config(self)
implementations(self)
input_resources(self)
```

### load_recipe

```python
load_recipe(path: str | Path, *, validation_timeout: float=5, registry: OperatorRegistry | None=None, components: bool=True, cancelled=lambda: False) -> ResolvedRecipe
```

### validate_operator_binding

Validate the binding envelope before resolving a registry alias.

```python
validate_operator_binding(value, *, partial=False, stage=None)
```

### ComponentCheck

Import and validate a selected implementation inside the supervised worker.

```python
check(self, reference, kind, base_dir)
```

### normalize_recipe

```python
normalize_recipe(mapping, *, base_dir, validation_timeout=5, registry=None, components=True, cancelled=lambda: False, frozen=False)
```

## [src/corsi/kernel/registry.py](../../../../src/corsi/kernel/registry.py)

### RegistryError

An operator registration or lookup is invalid.

### OperatorEntry

```python
stage: str
name: str
module: str
implementation: str
scope: str = 'generic'
```

### OperatorRegistry

Instance-owned names; populate before loading a Recipe.

```python
register(self, stage: str, name: str, *, module: str, implementation: str, scope: str='generic') -> None
resolve(self, stage: str, name: str) -> OperatorEntry
list(self, stage: str | None=None, *, scope: str | None=None) -> tuple[OperatorEntry, ...]
```

### builtin_registry

Create an independent directory of the bundled operator strategies.

```python
builtin_registry() -> OperatorRegistry
```

## [src/corsi/run/experiment.py](../../../../src/corsi/run/experiment.py)

### ExperimentError

### load_legacy_experiment

Read a legacy configuration graph for explicit migration.

```python
load_legacy_experiment(path, *, content=None)
```

### load_experiment

Load an author-owned, complete Experiment from one YAML document.

```python
load_experiment(path, *, content=None)
```

### builtin_experiment

```python
builtin_experiment(name)
```

### effective_experiment_config

Project a complete source configuration onto its recorded operation.

```python
effective_experiment_config(config, operation)
```

### plan_experiment

Compile future inputs without creating directories or loading plugins.

```python
plan_experiment(path, destination, *, frozen=None, operation=None)
```

### validate_experiment

```python
validate_experiment(path, destination, *, run_dir=None, dataset_cache=None, offline=False, cancelled=lambda: False, frozen=None, operation=None)
```

### prepare_experiment

```python
prepare_experiment(path, destination, *, dataset_cache=None, offline=False, cancelled=lambda: False)
```

### prepare_validated_experiment

Materialize a plan returned by validate_experiment into a staging directory.

```python
prepare_validated_experiment(plan, destination, *, dataset_cache=None, offline=False, cancelled=lambda: False)
```
