# Competitive and cooperative Tetris optimization

Each participant owns a policy implementation. The task evaluates the policies
under the same game rules and seeds, and reports per-player survival, cleared
lines and head-to-head outcomes through its Benchmark interface.

For cooperative runs, configure both objectives to improve a shared team metric.
For adversarial runs, give the players their own winning objectives and use
alternating optimization. A role may read visible opponent policies and public
Train feedback, but may edit only its own policy. Do not modify game rules,
scoring, evaluation seeds or the opponent's implementation. Do not fabricate a
match result. The task evaluator, not the optimization strategy, runs matches.
