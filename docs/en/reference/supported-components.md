# Supported components

SkillOpt follows the upstream default patch path with cosine edit budgets and optimizer memory. Fast updates require strict Validation improvement; slow guidance is injected into the current training version by default, with an optional Validation gate. Delivery selects the Validation-best snapshot. Current/best versions, epoch step memory and optimizer memory survive recovery. The retired `skillopt_fast` strategy is no longer accepted; new experiments use `skillopt`. [SkillOpt recipe and protocol](../../../library/algorithms/skillopt/README.md)

Check each recipe for its required dataset, model protocol, runtime image and hardware. SearchQA uses a QA dataset and model endpoint. AIME uses a pinned math problem pool with LiteAgent or JiuwenSwarm. [AIME example](../../../examples/aime_harness/README.md) Paper refinement requires the document build environment. CANNBench uses its designated measurement platform.

SWE-bench evaluates repository patches with the official scorer on Linux and Docker. The research recipes in the source repository include pinned SWE-bench Lite cases, JiuwenSwarm baselines, and paired DSH trace experiments. [SWE-bench setup and recipes](../../../experiments/swebench/README.md)

AppWorld uses `benchmark.use: appworld` and the dedicated `appworld` Target for interactive Python tool sessions, backed by LiteAgent. It requires Linux/WSL or an outer Docker container, a separate `appworld==0.1.3.post1` environment and downloaded official data. A separate official scoring process evaluates the exported database state and supplies task completion and assertion pass rates. [Setup and validation scope](../../../examples/appworld/README.md)

Use `resource_guard` in a Recipe to check Scope, required resources, changed Python source, and duplicate candidate contents. A Harness Target binds its resource checks to the Filter. Plain text and code work without a Harness. The AHE Recipe uses `ahe_manifest_filter` to check its change declaration after the shared checks pass. [Operator catalog](operator-catalog.md)


Select `evaluation.benchmark.use: jev` to score JEV choice tasks from HarnessJevBench and DataJevBench. The portable JEV example exercises model evolution on CPU. A Recipe can bind a JEV decision target, LiteAgent with per-candidate JEV decisions, or a causal chat model. The composite orchestrator combines scoped stages in a sequence, DAG, or agent router. LLaMA-Factory and verl training require their respective environments. [JEV example](../../../examples/jev_model_rsi/README.md)

The LiteAgent and portable JEV joint example runs three stages with Docker and a local Chat Completions stub. [Joint example](../../../examples/jev_model_rsi/README.md#liteagent-与-jev-联合演进)

## User interfaces

| Interface | Requirements | Guide |
| --- | --- | --- |
| Standalone RSI Lab web interface | Python environment; Docker and case resources for execution; local Codex CLI for optional assistant features | [Browser guide](../how-to/run-in-browser.md) |
| CLI | Python environment and the selected recipe dependencies | [CLI commands](../tutorial/01-first-evolution.md#cli-commands-and-reports) |
| Optional WorkSwarm adapter | WorkSwarm, the assembled plugin and a platform checkout | [Plugin guide](../how-to/run-in-workswarm.md) |

The browser and plugin share the page and business APIs. Only one service manages a workspace at a time.
