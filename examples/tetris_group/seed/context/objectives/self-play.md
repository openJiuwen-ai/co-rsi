# self-play

Original direction (verbatim):

> Explore policy learning from local arena outcomes and match history.

Own your player directory, with the entry at `agents/self-play/policy.mjs`. Rank first, then maximize survival time. Use synchronous `act(observation, actionSpace)` and return `{action:{index:i}}`; `actionSpace.actions` lists legal placements. The old `decide` entry remains compatible. Read the common task knowledge before changing code.

Learning must come first. Check this lane's prior verified training/probe evidence; if none is supplied, immediately complete a real training/export/probe cycle before free optimization. Do not count rule tuning as learning. Record completed reports, finite losses, checkpoint and the probe matching the exported policy SHA-256. A verified prior cycle need not be repeated solely for acceptance.

Set `WORKSPACE` to the absolute workspace in the managed Agent prompt. Local CPU training and probes use only the supplied public game and policies; they are not the formal evaluator. Use fresh numbered job directories when retrying.

```bash
PYTHON=/opt/corsi-env/bin/python
export PYTHONDONTWRITEBYTECODE=1
POLICY="$WORKSPACE/agents/self-play/policy.mjs"
SCRATCH="$TMPDIR/jobs/self-play"
TRAINER="$WORKSPACE/context/tools/tetris_arena/learning.py"
ENGINE="$WORKSPACE/context/game/engine.js"
mkdir -p "$SCRATCH"
"$PYTHON" -B "$TRAINER" self-play --policy "$POLICY" --engine "$ENGINE" --output "$SCRATCH/required-train-1" --episodes 2
"$PYTHON" -B "$TRAINER" probe --policy "$SCRATCH/required-train-1/policy.mjs" --engine "$ENGINE" --output "$SCRATCH/required-probe-1" --episodes 2
cp "$SCRATCH/required-train-1/policy.mjs" "$POLICY"
```

Inspect the reports and publish a complete executable policy. You may redesign the algorithm within this direction after the initial obligations. Never edit opponents, task context, game rules or scoring. Summarize diagnosis, changes and job report paths.
