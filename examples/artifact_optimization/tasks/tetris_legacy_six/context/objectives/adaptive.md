# adaptive

Original direction (verbatim):

> Adapt tactics to observable opponents and incoming garbage using per-match state.

Own only your policy file at `agents/adaptive/policy.mjs`. Rank first, then maximize survival time. Preserve the synchronous `decide(snapshot, legalActions)` interface and return an integer legal-action index. Read the common task knowledge before changing code.

Read and checkpoint the policy, then publish a complete runnable first improvement early, before extensive redesign or parameter sweeps. Keep numbered intermediate versions in scratch and repeatedly update the owned policy with complete code.

Set `WORKSPACE` to the absolute workspace in the managed Agent prompt. Local CPU training and probes use only the supplied public game and policies; they are not the formal evaluator. Use fresh numbered job directories when retrying.

```bash
PYTHON=/opt/corsi-env/bin/python
export PYTHONDONTWRITEBYTECODE=1
POLICY="$WORKSPACE/agents/adaptive/policy.mjs"
SCRATCH="$(dirname "$WORKSPACE")/state/jobs/adaptive"
TRAINER="$WORKSPACE/context/tools/tetris_arena/learning.py"
ENGINE="$WORKSPACE/context/game/engine.js"
mkdir -p "$SCRATCH"
"$PYTHON" -B "$TRAINER" probe --policy "$POLICY" --engine "$ENGINE" --output "$SCRATCH/probe-1" --opponents "$WORKSPACE/agents/expectimax/policy.mjs" "$WORKSPACE/agents/monte-carlo/policy.mjs" "$WORKSPACE/agents/tactics/policy.mjs" "$WORKSPACE/agents/distillation/policy.mjs" "$WORKSPACE/agents/self-play/policy.mjs" --episodes 6
```

Inspect the reports and publish a complete executable policy. You may redesign the algorithm within this direction after the initial obligations. Never edit opponents, task context, game rules or scoring. Summarize diagnosis, changes and job report paths.
