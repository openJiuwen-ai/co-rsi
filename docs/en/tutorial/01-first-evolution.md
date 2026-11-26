# Evaluate and evolve your first agent

Use the SearchQA recipe for both runs. Install Git, uv, Python 3.11–3.13 and Docker. From the checkout, install the QA dependencies. Set OPENAI_BASE_URL, OPENAI_API_KEY, MODEL_NAME and WORKER_MODEL_NAME in .env. The model endpoint must be reachable from the container.

```sh
uv sync --locked
uv run corsi agent plan --config builtin:searchqa/searchqa.yaml
uv run corsi evaluate --config builtin:searchqa/searchqa.yaml --output runs/searchqa-baseline
uv run corsi run --config builtin:searchqa/searchqa.yaml --output runs/searchqa-evolution --audit-final
uv run corsi report --output runs/searchqa-evolution --compare runs/searchqa-baseline
```

Read the baseline README for completed Test tasks, Hard score and usage. In the evolution report, inspect one attempt, its changes and Validation decision. Check selected_version and final_complete before comparing Test scores. A rejected candidate can leave the initial version selected. Total evolution usage includes the search itself.
