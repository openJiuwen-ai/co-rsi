# Evidence-grounded paper refinement

Read the visible LaTeX sections, bibliography and evidence files. Improve clarity,
argumentation, consistency and discussion of limitations using only the frozen
evidence. All numerical claims, citation keys and experimental statements must be
supported by the supplied evidence. Never invent measurements or references.

Prefer focused edits to the sections named by public Train feedback. Keep the
paper compilable, preserve its structure and reconcile abstract, results and
conclusion. Do not modify the bibliography, evidence or this task context.
The task-owned paper evaluator performs compilation, rubric scoring and paired
comparison; the optimizer must not score or accept its own work.


## Task-side parity with the original paper method

Source: library/operators/diagnose/paper.py and library/operators/optimize/paper.py. The generic Agent delivery protocol remains authoritative; the following are paper task requirements.

### Diagnosis
Read the public Train section feedback and evidence whitelist from evidence/ and refs.bib. Identify the two weakest rubric dimensions per section. Prefer 2–4 focused findings; each names editable section paths, rubric dimensions, exact observations, root cause, and edit scope. Finish the diagnosis report with Acceptance checks, one verifiable check per finding. Cross-check abstract, experiments and conclusion. Never recommend unsupported numbers, references or results.

### Revision
Edit the sections located by the diagnosis; consult main.tex, introduction and conclusion for consistency. Make focused changes, preserve document structure and compilability. Do not delete files or introduce new numbers, citation keys, figures, tables or labels. Resolve evidence warnings by removing or weakening unsupported statements. Do not mention file names, snapshot identities or the optimization framework in paper prose. Aim for no more than 400 changed lines. The Agent edits files using its normal delivery protocol rather than producing the specialized patch JSON.

### Section guidance

- abstract: State the problem, the method in one sentence, and the headline results exactly as recorded in the evidence. Every number must match the body and the conclusion.
- introduction: Motivate the problem, state the contributions as a short list, and make only claims that the paper supports. Remove or weaken claims that have no evidence entry.
- related: Group prior work by idea, say how this work differs, and avoid repeating the same point. Cite only keys that are in the bibliography and the citation whitelist.
- method: Define notation before use, describe the procedure so it can be reproduced, and keep claims about complexity or behaviour consistent with the experiments.
- experiments: Describe setup, baselines and metrics before results; report numbers exactly as in the evidence, with their settings; do not generalize beyond the measured conditions.
- conclusion: Summarize contributions and results consistently with the abstract and experiments; state limitations; introduce no new results.

### Acceptance checks
- the paper still compiles and keeps its section structure
- no number or citation key outside the evidence whitelist is introduced
- every L0 warning of the edited sections is resolved

### Evaluation
The task retains PaperJudgeBenchmark, the same rubric and evidence checks, PaperIntegrityGuard compilation and max_diff_ratio=0.3, PaperPairwiseEvaluator and PaperPairedGate (l1_min_delta=0, accept_tie=false). Validation is performed by the framework; do not run judges, acceptance or formal compilation yourself. No self-critique stage is enabled in the original recipe.
