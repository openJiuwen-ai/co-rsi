# Install

Install Git, uv, Python 3.11–3.13 and Docker. In the source checkout run `uv sync --locked`, then `uv run corsi --help`. For a released wheel install it with `python -m pip install PATH_TO_WHEEL` and use the matching runtime image. Set OPENAI_BASE_URL, OPENAI_API_KEY and MODEL_NAME in .env. Evolution also uses WORKER_MODEL_NAME. Run `corsi doctor --experiment builtin:searchqa/searchqa.yaml` to check readiness.

## Install from source

```sh
git clone --branch develop https://github.com/openJiuwen-ai/co-rsi.git co-rsi
cd co-rsi
uv sync --locked
uv run corsi --help
```

## Check SearchQA

Start Docker and prepare the model settings in the command directory. Preview the role bindings and inspect failed readiness checks before starting the baseline.

```sh
uv run corsi agent plan --config builtin:searchqa/searchqa.yaml
uv run corsi doctor --experiment builtin:searchqa/searchqa.yaml
```

Continue with [the first evolution](../tutorial/01-first-evolution.md).
