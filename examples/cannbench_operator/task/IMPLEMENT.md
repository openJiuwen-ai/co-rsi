# CANNBench implementation and public verification task

Implement the diagnosis's selected direction, verification plan, dataflow,
resource/synchronization budget and correctness invariants. Do not restart the
diagnosis or substitute an unrelated mechanism. Read only references needed to
resolve actual implementation/API questions. Preserve input/output semantics,
dtypes/layouts, tail handling, indexing/ties/NaN and numerical tolerances.

You are allowed and required to test through PLATFORM PROFILING API. Invoke its
provided absolute probe.py path from your shell. The platform executes your
submitted probes with its verifier credentials and returns public results. Do
not directly SSH, install dependencies, run private checkers or fabricate a PASS.

1. First submit the plan's independent A/B ablation: stage full copies of the
   parent at PROBE EXPERIMENTS/<id>-A and <id>-B, changing only existing op_kernel
   source, with fixed build scripts and host wrappers. Submit --experiment <id>
   --a-description "control mechanism" --b-description "changed mechanism".
   Both arms must compile, pass correctness and have official public-suite scores
   before verdict=PASS. Repair failed arms using the diagnostics and resubmit;
   compile/accuracy failure does not consume a successful-call allowance, but time
   still counts. Use the actual difference to choose the plan's concrete variant.
2. Integrate the verified mechanism into project/**. Host tiling, workspace,
   fusion or synchronization changes are allowed when required by the plan.
   Keep build.sh, setup.py and cann_bench/__init__.py. Resolve C++ dispatch and
   scratch/buffer sizes against actual active branches; do not invent SDK APIs.
3. Submit ordinary --case <public_numeric_id> probes against the FINAL current
   project. Cover the changed dtypes, fast/slow routes and tails specified in the
   plan. Require build_status=passed AND correctness_status=passed, and record
   the returned delivery_source_sha256. An A/B receipt is not final validation;
   build success alone is insufficient. Fix compilation, runtime or accuracy
   failures and retest the affected cases while budget remains.
   Inspect failure_log on runtime/accuracy failures: it includes the stage,
   filtered exception/traceback or accuracy log, process status when supplied,
   and truncation/availability flags. compile_log carries the build log tail.
   Match logs to case_id and source digest; unavailable logs are not a PASS.
4. After a passing receipt, changing any project file except DELIVERY.md requires
   fresh validation. Keep a verified backup; if later edits fail, recover the
   verified changed version rather than pretending the new source passed.

Source delivery is enforced against private platform receipts for this session
and the final source digest. You cannot deliver unverified source by writing a
success claim in DELIVERY.md. If blocked by infrastructure or exhausted budget,
record the obstruction; do not claim successful delivery. Keep binaries, build
outputs and independent probe projects outside the delivered source tree.

Write project/DELIVERY.md early and update it when source is complete: selected
mechanism, changed files, knowledge used, A/B controls/results/choice, final case
IDs and verified source digest, repair/retest history, risks and gaps. Distinguish
passing public probes from pending independent full-suite validation/performance
and Gate acceptance. Only deliver after compilation and final-source public-case
correctness pass, then exit. The platform still independently evaluates and gates.
