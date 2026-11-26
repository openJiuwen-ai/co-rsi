# Werewolf harness task package

`recipe.yaml` selects the existing `artifact_group` orchestrator,
`artifact_single_agent` Optimize, and `group_lexicographic` Gate. It binds four
Jiuwen and four Mini commands to the generic `native_edit` Worker. The generic
operators do not distinguish source artifacts from harness artifacts: both are
scoped candidate files. Here those files are `agents/<id>/harness.json`, executed
as prompt, evidence preparation, memory and action postprocessing by native
players. Do not optimize the game implementation.

- `context/task.json`: eight agents, editable paths and objective file references.
- `context/objectives/*.md`: direction-specific optimization goals.
- `context/KNOWLEDGE.md`: rules, optimization workflow and intermediate delivery.
- `context/API.md` / `PLAYER.md`: precise harness and game-action interfaces.
- `context/runtime.json`: native player roster and local probe limits.
- `context/game/*`: readonly authoritative game, player execution and JS sandbox.
- `context/tools/*` / `worker.json`: optional task-owned local feedback command.

Each native Worker starts with the current frozen parent files and the framework
diagnosis/history. It may write complete intermediate products repeatedly. An
ordinary model failure or deadline still delivers the current files once owned
execution has stopped; cleanup uncertainty is fatal. Scope import rejects changes
to readonly files or another role. A malformed final product is rejected by task
evaluation. There is no automatic rollback to an earlier write.

Local probes are optional. The final product does not need a matching probe.
Formal evaluation reruns a frozen parent and each one-role candidate with four
role assignments and all eight seat rotations. The task reports weighted game
wins whose mean equals balanced faction win rate. Only strict improvement
promotes that role; ties retain its parent. Game draws remain non-wins.

The framework supports durable group-step recovery. These mixed native Workers
use fresh conversations with explicit files/history, not cross-round native
session continuation. A completed managed run can be reopened with `corsi run
--resume`; do not resume old standalone arena directories as managed runs.

Rollout and Optimize have independent limits: `rollout_workers` controls
simultaneous task execution, `optimization_workers` controls harness optimizers.
Rollout uses the platform Coordinator and ProcessExecutor, with one writer for
evaluation records and results aggregated in task order. A shared resource pool
bounds formal task execution and optional local probes together; it is admission
control, not a second scheduler. Waiting consumes the existing wall-clock budget.

Run in the prepared Linux image with `PYTHONPATH` including the repository root
and `src`, and model credentials only in environment variables. A static recipe
is supplied for the image's `/opt/corsi-env/bin/python`; the arena CLI generates
the same bindings for its interpreter. `prepare` and `run` use normal framework
snapshots, permissions, process supervision, archive and Gate. This package has
not been used to claim a new real-model win-rate improvement.
