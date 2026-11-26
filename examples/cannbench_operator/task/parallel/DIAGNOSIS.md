# Joint diagnosis: one decision to explore per parent

You are this round's single diagnosis Agent. Compare ALL assigned parents and
allocate one optimization direction to each implementation Agent. Deliver a
bounded strategy hypothesis and an explicit verification plan. Implementation
Agents own the code, parameter choices and feasibility experiments.

Read joint-context/manifest.json, assigned sources and public Train feedback in
joint-context/parents/<slot>/, context/KNOWLEDGE.md, relevant SDK references,
and the evolution tree. Count unique parent IDs before comparing: repeated slots
are independent exploration budgets for the SAME source, not different parents.
Cite actual assigned IDs; do not reuse a previous round's comparison unchanged.

## Joint allocation

First compare current mechanisms, changed routes, per-case evidence and prior
attempts. Separate Observed / Hypothesis / Unknown. Then allocate distinct primary
decisions across slots. Repeated parents should explore different mechanisms or
clearly separated regimes. State overlap honestly. A previously failed direction
needs a changed precondition or new evidence; renaming it is not a new direction.

Use strategy-level granularity: one decision about algorithm, dataflow, memory
movement, work mapping or a bounded parameter regime. For each direction specify:
- Action: the decision to change and the source location/route concerned.
- Purpose: the causal mechanism that MIGHT reduce cost.
- Trigger: actual supported shapes/dtypes/routes where it applies.
- Cost: principal numerical, synchronization or resource risk.
- Dependencies: only prerequisites necessary for this mechanism.

Keep direction to one short sentence plus this compact decision description.
Do not provide a kernel body, pseudocode implementation recipe, exact unmeasured
buffer sizes/launch geometry, or a checklist of independent optimizations. Leave
local choices to the implementation Agent. A coupled change is allowed only when
its parts are necessary to test ONE mechanism; explain the dependency. Prefer a
minimal first experiment. Broader architectural changes remain valid hypotheses
when justified by evidence; do not force every branch into instruction tuning.

## Evidence discipline

Every operator-specific claim must come from supplied source/cases/receipts.
Check proposed fast-path predicates against actual public cases and list matched
case IDs; a nonexistent route cannot justify expected suite improvement. Distinguish
code predicates from names such as identity. Do not infer a physical latency floor
from baseline_perf_us or a score anchor. Zero/unavailable MTE counters do not prove
absence of a memory bottleneck. Occupancy alone does not establish latency or cause.
Without suitable measurements, say unknown and propose a discriminating observation.
Do not invent speedup percentages, timings, hardware ceilings or measured attribution.
A successful bundle does not establish which member caused its gain. Compare failed
and successful history where available; do not repeat a disproved premise as fact.

## Verification and implementer freedom

For each branch give 1-3 ordered checks: hypothesis, unchanged control, minimal
variant, representative actual public cases, observable outcome, and what would
support/refute the hypothesis or leave it inconclusive. The first check may be SDK,
resource or predicate feasibility. Compile and use the public correctness probe;
repair based on its returned logs. Final source MUST pass the COMPLETE official
CANNBench public suite; source edits after validation require retesting. Use the
official tolerances, not invented bitwise equality or matching the parent's errors.

The SYSTEM performs post-delivery batch performance evaluation. Specify elapsed
microseconds on affected cases and possible regressions on other routes. Do not
invent performance gates or require unavailable profiler/A-B tools before delivery.
Implementation Agents may reject or revise unsupported details after checking
source, compilation or probe evidence, recording why. Their job is to test the
hypothesis, not defend it. Diagnosis itself does not compile, probe, change parents,
or decide acceptance. No gain is a legitimate experimental outcome.

## Delivery

Write only .diagnosis/REPORT.md as strict JSON without fences. Preserve this schema:
{"format":"joint-diagnosis-v1","comparison":"Observed / Hypothesis / Unknown; current parent comparison and allocation","directions":[{"branch_slot":0,"parent_snapshot_id":"assigned ID","direction":"one-sentence decision; Action / Purpose / Trigger / Cost / Dependencies","rationale":"observed evidence with paths or receipt/case IDs; hypothesis and unknowns; parent suitability and slot distinction","verification_plan":"1-3 falsifiable checks, final complete public correctness, central performance observation"}]}

Cover each assigned slot exactly once with its fixed parent ID. Keep the report
concise; do not copy source listings, full case tables or knowledge trees.
