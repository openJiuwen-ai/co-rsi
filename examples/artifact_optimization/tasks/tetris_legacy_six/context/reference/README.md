# Local arena feedback and CPU learning

Launch the dedicated arena container with `docker run --init ...`. The startup
script rejects a bare PID 1 launch: native children killed at a mutation deadline
must be reaped before the next Process CLI invocation can claim the same session.

The continuous agents can call `read_file`, `list_files`, `write_file` and `bash`.
Arena agents use real Bash by default, including brace expansion and builtin
`time`. Explicit shell choices remain supported. Training commands use
`/opt/corsi-env/bin/python` because a login shell may reset `PATH`.
Arena sessions explicitly enable local execution inside their dedicated Docker
container. Other continuous-session users retain the default file approval guard.
Only `policy.mjs` is accepted as the product; formal evaluation still validates
the observation, action index, VM execution and match result.

The task supplies absolute paths, never replay contents:

- `<output>/history/INDEX.md`: latest navigation, with `index-NNN.md` snapshots.
- `history/current-run/round-NNN/INDEX.md`: incremental summaries and replay chunks.
- `history/versions/<hash>/policy.mjs`: historical policies, stored once.
- `history/parents/NNN/<lane>.mjs`: frozen round parents for local opponents.
- `<output>/jobs/NNN/<lane>/`: scratch scripts, datasets, models and local matches.

History is shared evidence, not an editable product. Agents are instructed to
leave it intact. The shared directory is not an OS security boundary between
agents. Original formal replays and snapshots remain the authoritative archive.
Completed rounds publish their delta immediately, including the final round.
The next task points at these files without copying history into six workspaces.

Inside the image, `python` resolves to the CPU PyTorch environment. Run from the
agent product directory (or pass an absolute `--policy`):

```bash
python /state/scenarios/tetris_arena/learning.py probe --policy policy.mjs --engine /game/engine.js --output /arena-out/jobs/001/expectimax/check-1 --opponents /arena-out/history/parents/001/tactics.mjs --episodes 6
python /state/scenarios/tetris_arena/learning.py distill --policy policy.mjs --teacher /arena-out/jobs/001/distillation/search-teacher.mjs --engine /game/engine.js --output /arena-out/jobs/001/distillation/train-1 --episodes 2 --epochs 10
python /state/scenarios/tetris_arena/learning.py self-play --policy policy.mjs --checkpoint /arena-out/jobs/001/distillation/train-1/model.pt --engine /game/engine.js --output /arena-out/jobs/001/self-play/train-1 --episodes 6
```

Choose a new output directory for each job. Seeds are random unless `--seed` is
provided, and recorded per episode. Seats rotate over episodes; six episodes
cover all seats. Always supply meaningful opponent paths for a comparative probe.
Local seeds and scores never determine formal promotion.

`distill` collects full legal-action features and teacher-selected indices,
then minimizes cross entropy. `self-play` uses REINFORCE with rank-dominated
reward and a rolling pool of greedy checkpoint policies. Both train a 7→16→1
tanh action network with a linear skip. Features describe the placed board's
clears, holes, total/max height, bumpiness and incoming garbage. These are
initial learning algorithms; agents may replace the trainer or representation.
Without a checkpoint, training initializes this network, rather than converting
arbitrary JavaScript parent code into parameters.

Jobs save `report.json`, full `replay-NNN.json`, and, for training, `model.pt` and
a standalone `policy.mjs` with embedded weights. Distillation also saves
`dataset.json`. Checkpoints preserve model and Adam state. Copy an adopted
export back into the product, then probe it. Reports include ranks, survival,
timeouts, losses and source hashes. The mutation receipt links available reports.
Every completed game updates the report, and every gradient update atomically
publishes model and policy checkpoints. An interrupted job leaves its latest
checkpoint and completed replays on disk with `complete: false`; it does not stop the league.
Mutation still has its outer time limit; token and interaction caps remain unset.
At expiry, a verified stopped run can deliver its current product even without
a terminal Agent response. Recovery validates ordered protocol identity, queries
the persisted session/model/workspace and records a checkpoint. Extra files and
invalid policies still go through normal rejection. Missing identity or unverified
cleanup remains blocked. An unchanged product reuses the current parent.
Agents may write early complete policies and replace them repeatedly, keeping
intermediate versions outside the product in their job directory.

All six tasks require early runnable intermediate deliveries and regular updates
to `policy.mjs`, rather than waiting for the final answer. Learning lanes must
first execute the supplied minimal training and exported-policy probe commands,
then freely optimize. The `required-train-N` and `required-probe-N` names are
bootstrap examples, not acceptance requirements. Custom report modes and
directories are supported, including supervised training without episodes.
A completed cycle in the same lane remains valid in later rounds. Delivery checks require a completed training report,
nonempty finite losses, a nonempty checkpoint and a completed probe matching the
export's SHA-256. Missing evidence retains the parent and is recorded as an unmet
learning requirement; it does not stop the league. A trained export may later be
replaced by a stronger candidate once the initial learning cycle is complete.
For arbitrary filenames, put `learning-evidence.json` in the lane directory,
with relative `training_report`, `checkpoint`, `policy` and `probe_report` paths.
Training reports need completion, finite losses (or a scalar loss/MSE), and
sample counts for distillation. Probe reports need completion, game results and
the matching `policy_sha256`. Paths must stay inside that lane directory.

Offline validation commands (image with the repository mounted at `/platform`):

```bash
PYTHONPATH=/platform/src:/platform python -m unittest tests.integration.test_arena_learning -v
PYTHONPATH=/platform/src:/platform python /platform/tests/integration/arena_tools_smoke.py
PYTHONPATH=/platform/src:/platform python /platform/tests/integration/arena_checkpoint_smoke.py
PYTHONPATH=/platform/src:/platform python /platform/tests/integration/arena_timeout_smoke.py
```

The native smoke uses a loopback-only model fixture to exercise actual tools and
two turns of the same native session. It needs `/game/engine.js` and writable
`/out`; no external credentials or paid inference are used.
