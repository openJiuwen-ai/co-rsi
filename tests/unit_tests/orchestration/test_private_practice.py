import json
from types import SimpleNamespace


def test_runtime_propagates_custom_holdouts_to_private_practice():
    from corsi.orchestration.runtime import OrchestrationRuntime

    runtime = object.__new__(OrchestrationRuntime)
    runtime._kernel = SimpleNamespace(
        config=dict(primary_metric=None, run_seed=0),
        archive=SimpleNamespace(run_id="run"),
        tasks=[
            SimpleNamespace(split=split, public_input=dict(seed=seed))
            for split, seed in [("train", 17), ("val", 401), ("test", 503)]
        ],
    )
    context = runtime.context("attempt-0")
    assert json.loads(context.config["forbidden_practice_seeds"]) == [401, 503]
