# Co-RSI architecture

Co-RSI runs interchangeable evolution strategies on a common execution and evaluation substrate. Starting from a known version and fixed evaluation conditions, a declarative recipe binds the orchestrator, stage operators, editing scope, and adapters. Isolation, version lineage, and cost accounting apply throughout candidate generation, screening, validation, and promotion.

## 1. From individual improvements to collaborative evolution

Artifact optimization depends on the agent doing the editing. With a fixed model, harness improvements can lead to longer prompts and higher inference costs. Conversely, a model fine-tuned offline can fall out of step with a changing harness.

Consider a compute kernel. Its source is the artifact. If proposed edits repeatedly fail compilation or miss performance targets, the harness can acquire compilation and profiling skills. Successful interactions can then supply model training data. Once the model has learned the behavior, the combined system can be evaluated under the original conditions and redundant prompt instructions removed.

These three forms of evolution can be combined in one run.

- **Auto-Evolve** improves artifacts such as compute kernels, application code, papers, policy scripts, and static datasets.
- **Auto-Harness** improves prompts, skills, tools, memory, workflows, and framework source.
- **Continual Learning** uses fresh trajectories and contamination-controlled data to update lightweight gating models or specialized model weights.

## 2. Mapping the four layers to the framework

![Co-RSI collaborative self-improvement architecture](../images/architecture/architecture-overview.svg)

| Layer | Implementation | Responsibility |
| --- | --- | --- |
| Evolution coordination | Programmable Orchestrator | Arrange stage pruning, local loops, branching, evolution trees, and group search. Coordinate alternating updates across layers. |
| Evolution engine | Recipe, six operator types, Scope | Freeze run identity and bindings, restrict editable resources, and supply selection, sampling, diagnosis, modification, precheck, and admission policies. |
| Shared capabilities | Substrate and kernel | Check actual diffs, store snapshots and traces, isolate evaluation and credentials, and meter costs. The kernel commits steps under stable keys for recovery. |
| Platform adaptation | Adapter contracts | Target executes candidates, Benchmark prepares and scores tasks, and Worker invokes editing backends. Trainer is an extension for training and weight merging. |

## 3. Core primitives and responsibility boundaries

Operators define policy, the kernel schedules execution, and the substrate enforces runtime rules.

**Scope** partitions workspace resources into editable, read-only, and inaccessible paths. Cross-layer stages narrow the editable set to the current object. Evaluators and sealed test data remain protected.

**Operators** implement six stage strategies.

| Stage | Inputs | Output | Decision |
| --- | --- | --- | --- |
| Select | Eligible versions and attempt history | One or more parents | Choose a starting point using greedy selection, a Pareto frontier, or tree search. |
| Rollout | Parent, training task pool, and existing feedback | Sampling plan and feedback to reuse | Select the full training set or a batch, for example with `EpochBatchSampler`. |
| Diagnose | Parent and training feedback | Structured findings and suggested edits | Examine failure traces and cost bottlenecks, or pass feedback through directly. |
| Optimize | Diagnosis and scoped candidate workspace | File changes and an account of the edits | Generate a candidate through a patch, a continuous editing session, or a hotfix proposal. |
| Filter | Candidate changes, parent, and stage context | Precheck decision and rationale | After the kernel checks Scope, screen for syntax or compilation errors, duplicates, or issues found by probing candidates in the same batch. |
| Gate | Comparable parent and candidate evaluation reports | Promotion, archival, or rollback decision and rationale | Apply admission criteria to independent validation scores, retention on previously solved tasks, and cost. |

**Recipe** binds the evolution object, benchmark, Scope, orchestrator, operators, and resource limits. Preparation resolves implementations and freezes run identity and dataset fingerprints for reproducibility.

Three boundaries determine where a change belongs.

- **Scope and Filter.** The substrate enforces file access and editing permissions. Filter screens candidates before formal evaluation. Changing or disabling Filter leaves Scope in force.
- **Optimize and Worker.** Optimize plans and revises edits. Worker manages backend processes, sessions, and workspace handoff. After an interruption, the kernel decides whether to dispatch the call again.
- **Benchmark and Gate.** Benchmark defines how to score each task. Gate uses those scores, retention on previously solved tasks, and cost to decide whether to promote a candidate.

## 4. Extending algorithms through programmable orchestration

### Search within one layer

The default orchestrator attempts one edit at a time. The multi-candidate orchestrator shares selection, rollout, and diagnosis, then branches at Optimize according to `candidate_count`. Branches A and B in the figure each produce a candidate. Each candidate that passes Filter proceeds to independent validation and then to Gate.

![Two search flows using the same operators](../images/architecture/orchestrator-search.svg)

Other orchestrators include `tree_exploration` for multi-parent evolution trees, `artifact_group` for multi-role competition and collaboration, and `evaluation` for evaluation alone. GEPA, ACE, AHE, OPRO, and RRSI also have native orchestration. Between rounds, `corsi hotfix` can change operators, workers, and budget limits. [Default](../../../library/common/orchestrators/default.py) · [Multi-candidate](../../../library/common/orchestrators/multi_candidate.py) · [Tree exploration](../../../library/common/orchestrators/tree_exploration.py)

### Alternating across layers

In Harness–Model or Artifact–Harness evolution, changes to an outer layer can make historical trajectories unrepresentative. A composite orchestrator freezes the other layers and switches Scope and operators at stage boundaries. For example, after updating a harness it can collect fresh trajectories, train a model, and then simplify the outer prompts. Switching can follow a fixed cycle, respond to a bottleneck metric, or use attribution evidence for dynamic routing.

### Choosing an extension point

| Desired change | Extension point | Example |
| --- | --- | --- |
| Change one policy within the same flow | Operator | Apply a new cost or retention threshold in Gate. |
| Change call counts, concurrency, or transitions | Orchestrator | Share one diagnosis across branches or switch stages when progress stalls. |
| Change both topology and policy | Orchestrator and Operator | Select multiple parents with a dedicated operator and allocate branch budgets in the orchestrator. |

Custom orchestrators invoke stages through the managed runtime with stable logical call keys. The kernel commits results by key so recovery can reuse completed stages and distinguish the edits and decisions of different branches. [Managed runtime](../../../src/corsi/orchestration/runtime.py) · [Execution and recovery](execution-and-recovery.md)

## 5. Shared runtime substrate

Algorithms use common accounting and execution rules so outcomes and costs can be compared under the same tasks, scoring protocol, and budget.

| Service | Mechanism |
| --- | --- |
| Version management | Immutable content snapshots and append-only records link parents, candidates, evidence, and decisions for rapid rollback. Snapshots refer to large model weights by lightweight pointers. The weights reside in an external content-addressed store. |
| Trajectories and data | Associate execution traces, tool calls, and stage outputs with tasks, versions, and call keys for diagnosis and training data preparation. |
| Independent evaluation | Separate Train, Validation, and Sealed Test for tasks with reference answers. For open-ended tasks, combine deterministic checks with anonymous comparisons in both presentation orders. |
| Isolation | Scope controls visibility and actual-diff checks catch unauthorized edits. ExperimentBroker runs container tasks in credential-free sandboxes, with upstream credentials held by a separate model gateway. |
| Costs and metrics | Track tokens, time, and budgets separately for Target inference and Worker development. Run preflight checks with `doctor` and audit four comparability conditions after execution. |

For Optimize, the kernel checks the workspace diff against Scope and stores the candidate snapshot before committing the stage. After a network interruption or container timeout, `--resume` checks saved records against stable call keys to reuse completed work and avoid duplicate dispatch. [Execution and recovery](execution-and-recovery.md) · [Evaluation and comparison](evaluation-and-comparison.md)

## 6. Platform contracts and repository map

### Adapter contracts

A recipe can replace external components independently while retaining the orchestration loop.

| External change | Contract | Responsibility and deliverable |
| --- | --- | --- |
| Harness, artifact, or execution environment | Target | Execute a specified snapshot and return outputs for scoring. Evolution can target resources around a fixed kernel or the kernel source itself. |
| Agent backend for diagnosis or editing | Worker | Accept editing tasks from Optimize, manage a process or continuous session, and return workspace changes and usage receipts. |
| Dataset, task environment, or scoring protocol | Benchmark | Prepare fixed task splits, deliver isolated environment payloads, and generate comparable evaluation reports. |
| Fine-tuning, reinforcement learning, or weight merging | Trainer (model evolution extension) | Receive decontaminated training data and a parent model reference, and return updated weight references and compute usage. |

A harness such as LiteAgent, JiuwenSwarm, or Codex can take the Target role, the Worker role, or both, according to its supported interfaces. Inputs, deliverables, and cost attribution distinguish the roles. [Contracts](../../../src/corsi/contracts/) · [Adapters](../../../src/corsi/adapters/)

### Source directories

| Directory | Responsibility |
| --- | --- |
| [Contracts](../../../src/corsi/contracts/) | Operator interfaces, stage models, and input/output validation |
| [Orchestration](../../../src/corsi/orchestration/) | Operator binding, input adaptation, and managed calls |
| [Kernel](../../../src/corsi/kernel/) | Scheduling, commits, stable call keys, and recovery |
| [Substrate](../../../src/corsi/substrate/) | Scope enforcement, snapshots, sandbox broker, model gateway, evaluation, metering, and observability |
| [Adapters](../../../src/corsi/adapters/) and [agents](../../../src/corsi/agents/) | Shared adapter utilities and harness-specific environments |
| [Benchmarks](../../../adapters/benchmarks/) | Official registry, task preparation, and scoring implementations |
| [Library](../../../library/) | Common operators, built-in algorithms, and domain strategies |
| [Run](../../../src/corsi/run/) and [views](../../../src/corsi/views/) | CLI, recipe assembly, resume and hotfix entry points, archive views, and comparison reports |
| [RSI Lab](../../../plugins/rsi-lab/) | WorkSwarm desktop plugin and experiment interface |

**Further reading** · [Run assembly and candidate lifecycle](evolution-process.md) · [Evaluation and version comparison](evaluation-and-comparison.md) · [Execution and recovery](execution-and-recovery.md) · [Develop algorithms, benchmarks, and harnesses (Chinese)](../../zh/how-to/develop-corsi.md)
