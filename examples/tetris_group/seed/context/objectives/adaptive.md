# adaptive

Original direction (verbatim):

> Adapt tactics to observable opponents and incoming garbage using per-match state.

Own your player directory, with the entry at `agents/adaptive/policy.mjs`. Rank first, then maximize survival time. Use synchronous `act(observation, actionSpace)` and return `{action:{index:i}}`; `actionSpace.actions` lists legal placements. The old `decide` entry remains compatible. Read the common task knowledge before changing code.

Read and checkpoint the policy, then publish a complete runnable first improvement early, before extensive redesign or parameter sweeps. Keep numbered intermediate versions in scratch and repeatedly update the owned policy with complete code.

In the official private Worker, call `benchmark_practice` with your policy source and a
permitted training seed. Rotate through seats 0–5 for the six-game check, using the
same seed and tick limits when comparing policies. The host supplies the frozen opponents.

The shell example below is for a full-lineup export. Set `WORKSPACE` to its absolute path
and choose a fresh scratch directory before running the probe.

```bash
PYTHON=/opt/corsi-env/bin/python
export PYTHONDONTWRITEBYTECODE=1
POLICY="$WORKSPACE/agents/adaptive/policy.mjs"
SCRATCH="$TMPDIR/jobs/adaptive"
TRAINER="$WORKSPACE/context/tools/tetris_arena/learning.py"
ENGINE="$WORKSPACE/context/game/engine.js"
mkdir -p "$SCRATCH"
"$PYTHON" -B "$TRAINER" probe --policy "$POLICY" --engine "$ENGINE" --output "$SCRATCH/probe-1" --opponents "$WORKSPACE/agents/expectimax/policy.mjs" "$WORKSPACE/agents/monte-carlo/policy.mjs" "$WORKSPACE/agents/tactics/policy.mjs" "$WORKSPACE/agents/distillation/policy.mjs" "$WORKSPACE/agents/self-play/policy.mjs" --episodes 6
```

Inspect the reports and publish a complete executable policy. You may redesign the algorithm within this direction after the initial obligations. Never edit opponents, task context, game rules or scoring. Summarize diagnosis, changes and job report paths.
