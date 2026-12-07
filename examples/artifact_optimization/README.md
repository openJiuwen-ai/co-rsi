# Task-owned artifact knowledge

All generic artifact strategies read the same visible, read-only snapshot files:

- `context/KNOWLEDGE.md`: domain knowledge and instructions for the task.
- `context/task.json`: task objective and, for multiple participants, each agent's
  `id`, `objective_file` and relative `editable` file rules. Each direction is a
  separate UTF-8 Markdown file under `context/`, e.g. `context/objectives/player_a.md`.
  Inline `objective` remains supported; specify exactly one of these two fields.
  `mode` describes the task as `joint` or `adversarial`; both use frozen-parent
  comparisons in group optimization. It does not enable sequential same-round edits.

Include `context/**` in the target and mark it read-only in Scope. These files are
part of the snapshot and archived identity. They are task data, not host paths or
permission grants. Keep secrets and private evaluation information outside them.
Each file is limited to 64 KiB; larger knowledge collections can be supplied as
additional read-only task resources referenced by the knowledge document for an
Agent to read. Text strategies use visible task context, not arbitrary host files.

Single-agent choices (existing registered operators and interfaces):

```yaml
diagnose:
  use: artifact_diagnoser       # managed model, structured findings
# or artifact_agent_diagnoser  # managed coding Agent, report-only
optimize:
  use: artifact_patch           # managed model, file operations
# or artifact_agent            # managed coding Agent, source delivery
```

Paper and CANNBench examples provide task context using this layout. Their
evaluators and required integrity/correctness checks remain task-owned. CANNBench
offers the generic Agent strategy alongside its specialized diagnosis/plan path;
select `artifact_agent` when replacing its specialized diagnosis. The generic
strategy does not implicitly receive the specialized profiler tools.

The two user-facing strategies are **single optimization** and **group optimization**.
Single optimization uses the existing `default` orchestrator with `artifact_patch`
or `artifact_agent`. Group optimization uses `artifact_group`, which coordinates
one single-role optimizer per participant through the existing runtime:

```yaml
orchestrator:
  use: artifact_group
  config:
    num_agents: 6
    optimization_workers: 6
    seed: 0
    persistent_sessions: true
  operators:
    # Include the normal select/rollout/diagnose bindings required by Recipe.
    optimize:
      use: artifact_single_session
      config:
        timeout: 1800
        session: {}  # Supply the existing native continuous-session configuration.
    filter:
      use: resource_guard  # Or the task's required delivery checks.
    gate:
      use: group_lexicographic
      config:
        criteria:
          - {metric: '{agent}.rank', direction: minimize}
          - {metric: '{agent}.survival_ticks', direction: maximize}
loop:
  concurrency:
    max_operator_calls: 6
    max_active_workers: 12
```

This is a configuration fragment. The task supplies Target, Benchmark, declared
metrics and any required delivery checks. Each Validation task receives
`public_input.optimization_group = {seed, order, round}`. Its Target must execute
the supplied seating order and seed, and its Benchmark must return metrics named
by the Gate. The generic strategy does not implement game rules or scoring.

Every round freezes the parent lineup and a shuffled cyclic seating plan. Role
optimization calls run concurrently against that same parent; native sessions
are isolated by run and role and reused across rounds. Each candidate is graded
by replacing only its role against the frozen opponents, using the same seed and
seatings as the baseline. The Gate compares that role's declared metrics.
Failures, invalid deliveries and regressions retain that role's parent. Only
after all decisions does the runtime compose accepted roles into the next lineup.
All changed candidates with N seats cost N + N*N task calls per Validation task.
Evaluation parallelism uses the existing `loop.concurrency.max_active_workers`;
optimization concurrency is also bounded by `max_operator_calls`.

`num_agents` must be at least two and match the task's role list. Recipe overrides
the task JSON count; omitted counts use the task JSON or list length. Each role
has a unique `id`, `editable` rules and exactly one `objective` or `objective_file`.
Goal files must be read-only, nonempty UTF-8 snapshots under `context/` (64 KiB
maximum). Permissions use the existing Scope syntax, and role writes cannot
modify another role or the task context.

`persistent_sessions: true` requires `artifact_single_session`. The session uses
the existing supervised Jiuwen Process CLI driver and continuity receipts. Native
file tools are the default; local training explicitly opts into `bash` and trusted
directories through native permissions. Dedicated experiment containers can opt into
`allow_local_execution: true`; this applies the native host configuration
`permissions.file_guard.enabled: false`, so authorized local Python training is
not rejected by non-interactive Process CLI command admission. The default is
false and this opt-in is refused outside a container. `shell_type: bash` tells
the Agent to pass the native tool parameter explicitly; no upstream method is
patched. The wall-clock limit remains enforced.
For stateless alternatives set `persistent_sessions: false` and select
`artifact_single_agent` or `artifact_single_patch`. Those are execution variants
of the same role strategy, rather than separate domain algorithms.

Round plans, completed optimization calls and task evaluations are durable runtime
records. Resume reuses them without changing opponents or evaluation seeds.
The current native driver accepts completed, verified turns only: timeout drafts
are retained as a failed role, not silently promoted. Historical Tetris timeout
checkpoint harvesting is not enabled by copying its prompt.

`tasks/tetris/context/` illustrates four file-defined player goals;
`tasks/tetris_legacy_six/` restores the original six directions and parent policies.
Both are task resources to connect to a task-owned evaluator, not a new game engine.

Resume uses the frozen Recipe and snapshot. Change task knowledge, objectives or
strategies in a new experiment rather than rewriting an archived run.

For the restored historical six-direction experiment (expectimax, Monte Carlo, tactics, adaptive, distillation, self-play), see [tetris_legacy_six](tasks/tetris_legacy_six/README.md). This includes original instruction-source references and first-round parent policies, not a claim of an end-to-end rerun.


The legacy task uses the `tetris` Benchmark and the Target in `adapters.targets.games.tetris`.
`run_tetris_round.py` freezes a one-round Recipe in the CPU runtime. Its Filter
is the existing generic `resource_guard`; the Gate is the configurable generic
`group_lexicographic`. Learning evidence is collected by
`audit_tetris_round.py`, not a task-specific Filter. The audit exposes reports,
checkpoint tensor metadata, export/probe hashes and candidate policies for manual
direction review. It does not equate a matching keyword with algorithm compliance.
