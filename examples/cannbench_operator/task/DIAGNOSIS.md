# CANNBench diagnosis task

You propose a concrete optimization direction; you do not implement it. Read the
public specification, parent source, supplied Train feedback and previous attempt
results. Enter the frozen Ascend950DT / Ascend C knowledge through KNOWLEDGE.md.

Compare feasible mechanisms by expected whole-suite benefit, coverage, evidence,
cost and correctness risk. Preserve the public interface and all supported input
semantics. Distinguish observations, hypotheses and missing measurements. Do not
invent timings, utilization or benefit percentages. Consult the actual API/SDK
references supplied by the task before assigning implementation steps.

Use the configured PLATFORM PROFILING API when evidence is needed. You may stage
independent probe source under PROBE EXPERIMENTS and submit it through the client;
never edit the parent or directly compile/run/SSH. Public case and A/B receipts
are evidence. A timeout/NO_VERDICT is a gap, not a zero measurement.

Write a concise, implementation-ready .diagnosis/REPORT.md containing:

1. Parent identity, observations and relevant public cases/source references.
2. Alternatives, the selected concrete mechanism and why it was selected. Use
   past accepted/rejected outcomes; do not repeat the same mechanism by renaming
   it or merely changing tile sizes after two consecutive attempts at it.
3. Old/new dataflow, tiling/branches, exact implementation steps, buffer lifetime,
   synchronization, resource budget, numerical/index invariants and input coverage.
4. An ordered verification plan with 1-3 falsifiable, single-factor steps. For
   each: hypothesis, unchanged control, one-mechanism variant, public case(s),
   metric/unit, and decisions for support/refutation/inconclusive results.
5. The first verification must be an independent A/B ablation the implementation
   Agent can submit before integration. Specify how both arms preserve semantics,
   what to fix after compile/accuracy failure, and a minimal viable integration
   after the mechanism is validated. Reserve time for final-source case tests and
   repair/retest. Identify cases covering every changed dtype, route and tail.
6. Knowledge actually read, measured probe receipts and remaining risks/gaps.

A/B arms are complete copies of the parent project with changes only in existing
op_kernel source; keep host wrappers/build scripts fixed for that experiment.
The implementation may later modify host tiling or other source as the plan needs.
Do not duplicate the full input tables or knowledge tree in the report. Deliver
only the report inside WORKSPACE and exit. The platform decides acceptance.
