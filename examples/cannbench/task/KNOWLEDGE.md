# CANNBench source optimization

Read `context/knowledge/ROUTING.md` and
`context/knowledge/skills/ascendc-perf-optimize/SKILL.md` in the required prepared
knowledge bundle. Follow its references for task-relevant
hardware and API facts; all knowledge stays in the read-only task snapshot.

The artifact contains source under `project/` and public task specifications under
`context/`. Read `context/desc.md`, `context/proto.yaml`, and the visible case
definitions before changing the implementation. Improve correct execution and
performance of the declared operator without changing its interface.

Keep `project/build.sh`, `project/setup.py`, and `project/cann_bench/__init__.py`.
Deliver source, not stale binaries, benchmark answers or fabricated measurements.
Do not access private verification hosts or grade your own candidate. Public Train
feedback is evidence; the task's official evaluator measures correctness and speed.

The generic Agent uses the explicitly configured PLATFORM PROFILING API for
public case and independent A/B probes. Knowledge documents do not grant direct
server access. Diagnosis supplies a concrete verification plan; implementation
must obtain A/B and final-source compilation/correctness receipts before delivery.
Full-suite validation and performance acceptance remain independent platform steps.

For ArgMax tasks, explicitly check axis/keepdim, output shape and index dtype,
ties and NaN/Inf semantics. Do not compare int64 values through floating point
without a correctness proof. Distinguish last-axis and non-last-axis layouts,
neutral tail values, and the resources/synchronization of one- or two-stage
reductions.
