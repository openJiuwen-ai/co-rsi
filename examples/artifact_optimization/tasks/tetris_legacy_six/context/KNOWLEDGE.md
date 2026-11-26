# Restored six-direction Tetris instructions

This task restores the directions of `tetris-arena-20261123-1205-training-first-5r`,
using the retained pre-round-001 policies as initial products. It is not the later
failed continuation that was explicitly deleted. The original six role names,
direction strings, shared native prompt source and training-order instructions
are preserved under `context/reference/` with provenance and hashes.

## Objective and policy interface

Six-player Tetris. Minimize rank first, then maximize survival ticks. Export a
synchronous `decide(snapshot, legalActions)` returning an integer index into
`legalActions`. The flat board uses 0 for empty, 8 for garbage and 9 for bedrock.
Each action supplies rotation, x, y and four cells. Use visible current state and
per-match JavaScript state; the next piece and opponents' boards are unavailable.
Never invent hidden observations. Keep bounded work per decision and deterministic
operation limits. The recorded rules use 18,000 maximum ticks, 100 ms per decision,
and rising bedrock every 10 seconds; attacks target a random survivor.

Your owned product is `agents/<role>/policy.mjs`. This replaces the old per-lane
workspace containing only `policy.mjs`; each role still owns exactly one policy.
All opponent policies and context are read-only to this role. Read public history
and replay evidence when the task provides them. Frozen first-round parents are
initial products; final accepted policies are read-only references under
`context/reference/final-policies/`. Do not mistake historical results for scores
of a newly edited policy.

## Ordered work and local tools

Read and checkpoint the current policy. Publish a complete runnable improvement
early, then alternate small local probes, diagnosis and numbered intermediate
versions. Keep scratch data, training outputs and models outside the product
workspace in its managed sibling `state/jobs/<role>/` directory. Only publish the
complete owned policy file as the product. Summarize changes and report paths.

The distillation and self-play directions must first complete a real learning
cycle and probe the exported policy unless prior verified evidence for that lane
has been explicitly supplied. Inspect completed reports, nonempty finite losses,
checkpoint and a completed probe matching the exported policy's SHA-256. Mere rule
search is not self-play training; a hand-written evaluator is not distillation.
After the initial cycle, the lane may redesign its trainer, teacher, features or
algorithm. Use fresh numbered output directories after failures. Initial training
commands are in each direction file; tool scripts are restored byte-for-byte in
`context/tools/` and use the original public engine in `context/game/engine.js`.

Use real Bash and `/opt/corsi-env/bin/python` in the original CPU PyTorch runtime;
login shells may reset PATH. A training command needs Node and CPU PyTorch. Local
probes are task-provided diagnostic tools only. They never determine formal
promotion, and no Agent may change task rules or award itself scores.

## Group execution and real-rerun prerequisites

Use the generic `artifact_group` orchestrator with one `artifact_single_session`
per role. Each round freezes the parents, generates candidates concurrently,
compares one replacement at a time against the frozen opponents under one seed
and all cyclic seats, and independently retains or promotes each role. The next
lineup is published only when all role decisions are durable. Sessions persist
per role; recovery reuses completed candidates and task evaluations.

The task-side Target/Benchmark must consume `optimization_group` seating/seed and
provide original rank and survival metrics. Task delivery checks must enforce the
learning evidence requirements; knowledge text alone does not enforce them.
The supplied YAML remains a fragment until these task adapters, checks, runtime
and frozen input fingerprint are configured. No actual model/training/game rerun
has been performed for this restored task.

The current native driver only imports completed, verified deliveries. It does
not harvest timeout drafts; a timeout retains that role's parent. The old
checkpoint-at-timeout text is historical reference, not permission to bypass
managed stop, identity or delivery validation.
