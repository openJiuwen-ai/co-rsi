# Evaluate and evolve your first agent

Start with the standalone [browser interface](../how-to/run-in-browser.md). This page also retains CLI commands for scripting and report inspection.

## Start in the browser

After source installation, run from the checkout:

```sh
uv run corsi-lab --no-agent
```

Open <http://127.0.0.1:8080>, save model settings and select SearchQA, Harness and LiteAgent. Build the runtime image using the [web guide](../how-to/run-in-browser.md#prepare-the-runtime). Run a zero-attempt baseline and a one-attempt evolution with separate names and the same model and split sizes. Read Test completion and the selected version under Experiment records, then compare both runs.

Manual forms do not require the assistant. To enable Agent features, configure the local Codex CLI and restart without `--no-agent`.

## CLI commands and reports

Use the SearchQA recipe for both runs. Install Git, uv, Python 3.11–3.13 and Docker. From the checkout, install the project dependencies. Set OPENAI_BASE_URL, OPENAI_API_KEY, MODEL_NAME and WORKER_MODEL_NAME in .env. The model endpoint must be reachable from the container.

```sh
uv sync --locked
uv run corsi agent plan --config builtin:searchqa/searchqa.yaml
uv run corsi evaluate --config builtin:searchqa/searchqa.yaml --output runs/searchqa-baseline
uv run corsi run --config builtin:searchqa/searchqa.yaml --output runs/searchqa-evolution --audit-final
uv run corsi report --output runs/searchqa-evolution --compare runs/searchqa-baseline
```

Read the baseline README for completed Test tasks, Hard score and usage. In the evolution report, inspect one attempt, its changes and Validation decision. Check selected_version and final_complete before comparing Test scores. A rejected candidate can leave the initial version selected. Total evolution usage includes the search itself.

## Use your own question-answering data

Replace the entire `benchmark` section in an existing experiment configuration. For a baseline or a transfer evaluation with a frozen candidate, you can supply just the test split. For evolution, supply training, validation, and test splits. Local OPRO can run with training and test splits alone.

```yaml
benchmark:
  name: musique
  source: local
  scoring: musique_answer_em_f1
  options:
    splits:
      test: data/musique-test.jsonl
```

Split paths are relative to the YAML file that declares them. Put one question on each line of the JSONL file. Co-RSI registers tasks in file order. To send questions to the model one at a time, set evaluation concurrency to 1. Co-RSI derives task counts from the files and checks any explicit `counts` during preparation. The training sampler defaults to `seed: 0`.

| Benchmark | Fields per record | Scoring protocol |
| --- | --- | --- |
| `musique` | MuSiQue-Ans fields `id`, `question`, `answerable: true`, `answer`, `answer_aliases`, and `paragraphs`. Each paragraph supplies `title` and `paragraph_text`. | `musique_answer_em_f1` |
| `hotpotqa` | `_id` or `id`, plus `question`, `answer`, and `context`. Supply context as an array of title/sentence-list pairs or as parallel `title` and `sentences` arrays of equal length. | `hotpot_answer_em_f1` |
| `nq`, `triviaqa` | MRQA v2 fields `qid`, `question`, and `answers`, with the passage in `context`. | `text_em_f1` |
| `searchqa` | `id`, `input`, and `answers`. Preserve the full SkillOpt instructions, context, and question delimiters in the input. | `skillopt_hard_f1` or `text_em_f1` |

For example, a MuSiQue record looks like this:

```json
{"id":"q-2","question":"Which city hosted the event?","answerable":true,"answer":"London","answer_aliases":["City of London"],"paragraphs":[{"title":"Event","paragraph_text":"The event took place in London."}]}
```

For evaluation, set `loop.max_attempts: 0`, `training: null`, and `orchestrator: {use: evaluation, operators: {}}`. Keep your chosen harness and other run settings, then run:

```sh
corsi evaluate --config my-evaluation.yaml --output runs/my-evaluation
```

The run's `input/dataset/manifest.json` records the input SHA-256 hashes, task order within each split, scoring protocol, and hashes of the prepared files. Target receives only the public question. Reference answers and aliases stay in private scoring files, so treat the run directory as containing private answers. Training feedback uses scoring and execution evidence.

If resume reports an adapter implementation digest mismatch, use the Co-RSI version and original inputs that created the run.
