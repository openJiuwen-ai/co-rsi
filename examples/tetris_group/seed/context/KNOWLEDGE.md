# Six-direction Tetris task

Read `context/GAME_API.md` and inspect `python context/probe.py --describe`.
Use `act(observation, actionSpace)` returning `{action:{index:i}}`; export it in your module.
The legacy `decide(snapshot, legalActions)` entry remains supported.

Six players compete. Minimize rank, then maximize survival ticks. The flat board is
0 empty, 8 garbage, 9 bedrock. `actionSpace.actions` contains legal placements with
rotation, x, y and four cells. Future pieces and other boards are not observable.
Keep bounded synchronous decisions: 100 ms each, 18000 maximum ticks, bedrock every
10 seconds and attacks targeting a random survivor. The engine and formal scoring
are readonly. The six original research directions and seed planners are retained;
repository provenance tracks the public-interface wrapper as a runtime patch.

Only your `agents/<role>/**`, shared context and your own readonly history are visible.
Never read opponent strategies or battle traces. Every round starts a fresh agent.
Failed and rejected attempts remain available as files, while the current policy
comes from the selected parent. Use `TMPDIR` for private scratch; save trainers,
weights and concise reports in your own directory. Finish child jobs before delivery.

Use the native `benchmark_practice` tool for model-driven checks and the Python client from trainers. Exported workspaces support manual `context/probe.py` runs.
The shared private API returns only your decisions and standing against frozen
supervisor-side opponents; no spectator frames or opponent sources are supplied.
Tests are diagnostic; only the formal evaluator and Gate determine promotion.
Do not use Validation/Test seeds 101 and 1009 for tuning.

Distillation and self-play directions should run actual training and test the export.
The optional CPU PyTorch helper at `context/tools/tetris_arena/learning.py` uses the
same private practice API. Its mode names remain compatible; private-mode training
competes against the frozen league instead of materializing an opponent pool.
Record complete reports, finite losses, checkpoint and a probe with the exported
policy SHA-256. You may replace its algorithm. Do not claim training from rule tuning.

Group evolution freezes parents per round, compares each replacement under the same
seed and rotated seats, then merges only accepted roles. A separate managed rollout
records the selected combination for the human spectator; its frames are not agent inputs.
