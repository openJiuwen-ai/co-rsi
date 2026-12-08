# Co-RSI

[中文](README.zh.md) | [English](README.md)

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776AB.svg)](pyproject.toml)
[![openJiuwen](https://img.shields.io/badge/openJiuwen-JiuwenAgentOS-0F7B5C.svg)](https://www.openjiuwen.com/)

**Co-RSI (Collaborative Recursive Self-Improvement)** is an open-source openJiuwen engine for JiuwenAgentOS and other AI systems. It coordinates improvements to artifacts, agent harnesses, and models to improve task accuracy, reduce latency and cost, and reuse experience. A common runtime, evaluation protocol, and budget allow different improvement algorithms to be compared on equal terms.

[Engine architecture](#co-rsi-engine-architecture) · [Core features](#core-features) · [Installation](#installation) · [Quick start](#quick-start) · [WorkSwarm](#workswarm)

---

## Co-RSI engine architecture

Artifacts, harnesses, and models can evolve independently or together. A task might refine kernel code or a paper, or tune prompts, skills, and workflows. Cross-layer evolution alternates which object changes while retaining a common version history and evaluation baseline.

Four layers implement this design. A programmable Orchestrator coordinates Auto-Evolve for artifacts, Auto-Harness for execution frameworks, and Continual Learning for models. The evolution engine binds stage strategies, the shared substrate supplies runtime services, and adapter contracts connect external systems.

![Co-RSI collaborative self-improvement architecture](docs/en/images/architecture/architecture-overview.svg)

- **Programmable orchestration.** Within a layer, an algorithm can omit stages, repeat edits, explore branches or evolution trees, rotate modules, and screen candidates. Across layers, the orchestrator changes which object is editable. The design covers fixed schedules, metric-triggered switches, and dynamic routing.
- **Managed substrate.** Operators define policy, the kernel schedules work, and the substrate provides snapshots, lineage, trajectory management, permission checks on actual changes, container isolation, a model credential gateway, checkpoint recovery, and usage accounting.
- **Adapters and recipes.** Target, Benchmark, and Worker connect execution frameworks, evaluators, and editing backends. Trainer is a proposed extension for model training. A recipe binds adapters, editing scope, and six interchangeable operator types for a reproducible experiment.

[Explore the engine architecture](docs/en/explanation/architecture.md)

---

## Core features

- **Independent and collaborative evolution.** Improve artifacts or harness resources individually, or alternate improvements across layers within a shared lineage.
- **Extensible algorithms.** Compare GEPA, ACE, AHE, OPRO, RRSI, and custom orchestrators or operators on the same tasks, splits, and budgets.
- **Isolated validation and separate costs.** Credential-free sandboxes, Scope checks, separate training, validation, and test data, and admission policies reduce leakage and regression risk. Meter Target inference separately from Worker development costs.
- **Recovery and between-round updates.** Reuse completed stage results and continue an interrupted run with `--resume`. Use `corsi hotfix` to adjust operators, workers, and resource limits for the next round.
- **WorkSwarm RSI Lab.** Configure recipes and editing boundaries, track container progress, adopt background runs, and compare baseline and evolution results after checking the initial snapshot, evaluation set, scoring protocol, and model.

---

## Installation

Source installation is recommended. CLI and WorkSwarm use the same Co-RSI checkout.

Prepare Git, uv, Python 3.11–3.13 and a running Docker daemon. On Windows, use PowerShell.

```sh
git clone --branch develop https://github.com/openJiuwen-ai/co-rsi.git co-rsi
cd co-rsi
uv sync --locked
```

See the [installation guide](docs/en/how-to/install.md) for environment checks and configuration previews.

---

## Quick start

This example uses SearchQA question-answering tasks to evolve the LiteAgent harness. Run the same recipe from the CLI or WorkSwarm to see what each candidate changed, whether it was accepted, and how the selected version scored on the final Test set.

| Interface | Start here |
| --- | --- |
| Terminal | [CLI](#cli) |
| Desktop UI | [WorkSwarm](#workswarm) |

### CLI

**1. Configure models.** Create `.env` in the repository root with a model endpoint reachable from containers. You can use the same model for answering and editing.

```dotenv
OPENAI_BASE_URL=<model-service-url>
OPENAI_API_KEY=<api-key>
MODEL_NAME=<target-model>
WORKER_MODEL_NAME=<worker-model>
```

**2. Start evolution.** Run the command below from the repository root. If the run is interrupted, add `--resume` to continue in the same output directory.

```sh
uv run corsi run --config builtin:searchqa/searchqa.yaml --output ./runs/searchqa-evolution --audit-final
```

**3. Follow progress.** Watch preparation, evolution stages and evaluation progress in the terminal. Once the run finishes, open `runs/searchqa-evolution/README.md` for final Test scores, the selected version and attempt decisions. Follow its link to `changes.md` for actual edits.

### WorkSwarm

**1. Install the plugin and connect your project.** [Download and install WorkSwarm](https://www.openjiuwen.com/en/workswarm), then run from the Co-RSI repository root:

```sh
uv run python plugins/rsi-lab/deploy.py
```

Start or restart WorkSwarm, open **Co-RSI** in the sidebar, enter the absolute path to this repository root, and select Connect. For named instances, see the [plugin installation guide](plugins/rsi-lab/README.md#安装和连接). Before the first run, prepare the image using the [runtime instructions](docs/en/how-to/run-in-workswarm.md#prepare-the-runtime).

**2. Select a template.** Under New experiment, select **searchqa → Harness → LiteAgent** and task template `examples/searchqa_harness/searchqa.yaml`. Keep the task template method. Check the Train/Validation/Test counts and maximum attempts in the form before running; enter `32/16/32` to use the same task counts as the CLI example.

**3. Start the run.** Save your model connection settings under API and models. Name the experiment `searchqa-evolution` and set maximum attempts to a positive integer (`0` evaluates only the initial version). Confirm real model calls and select Generate and run.

**4. Follow progress.** Open the run under Experiment records to inspect its status, stages and calls. Once it finishes, read **TEST**, the selected version and attempts.

---

## Read results after the run

For CLI, open `README.md` in the run directory. In WorkSwarm, open the run under Experiment records. Read the final Test score, selected version and attempt decision, then follow `changes.md` to inspect the edits.

This illustrative record shows how the fields fit together:

| Report field | Example | Meaning |
| --- | --- | --- |
| Attempt 1 | Edited `prompts/system.md`; candidate accepted | The change passed the admission decision |
| Selected version | Candidate from attempt 1 | Final Test evaluates this version |
| Final Test | 32/32 tasks completed; Hard 50% | All 32 tasks were scored; 16 matched exactly |
| Actual edits | File differences in `changes.md` | Inspect what the candidate changed |

If an attempt is rejected, check the selected version to identify which version received the final Test score.

![Selected version and Test results](docs/en/images/workswarm/workswarm-result.png)

The [WorkSwarm guide](docs/en/how-to/run-in-workswarm.md) covers progress, comparison and recovery.

---

## Next steps

- [Developing Co-RSI (Chinese)](docs/zh/how-to/develop-corsi.md): add algorithms, benchmarks and harnesses.
- [Full SearchQA experiment](examples/searchqa_harness/README.md): evaluate a baseline and compare evolution results.
- [Use your own question-answering data](docs/en/tutorial/01-first-evolution.md#use-your-own-question-answering-data).
- [More examples](examples/README.md) and [all documentation](docs/README.md).

## Related links

- [openJiuwen website](https://www.openjiuwen.com/en/)
- [WorkSwarm website and downloads](https://www.openjiuwen.com/en/workswarm)
- openJiuwen repositories: [GitCode](https://gitcode.com/openJiuwen) · [GitHub](https://github.com/openJiuwen-ai)
- Co-RSI source repository: [GitCode](https://gitcode.com/openJiuwen/co-rsi) · [GitHub](https://github.com/openJiuwen-ai/co-rsi)

## License

Co-RSI code is licensed under the [Apache License 2.0](LICENSE). See the [third-party notices](Third_Party_Open_Source_Software_Notice.txt) for bundled materials and their terms.

This product serves solely as a workflow orchestration tool and does not embed any AI model capabilities. When users integrate AI models for specific business scenarios, they shall bear full responsibility for compliance obligations under the EU AI Act and other relevant regulatory frameworks.
