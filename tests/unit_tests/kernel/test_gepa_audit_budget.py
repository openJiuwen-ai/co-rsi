# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Search metric allowances never consume the selected version's final audit."""

from pathlib import Path

from corsi.contracts.benchmark import Task
from corsi.contracts.models import FileState, ScopeSpec, Stage
from corsi.kernel.runtime import Kernel
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from tests.unit_tests.kernel.runtime_scenarios import Benchmark as BaseBenchmark
from tests.unit_tests.kernel.runtime_scenarios import Operators as BaseOperators
from tests.support.benchmark import evaluation_prepared


class Operators(BaseOperators):
    def __init__(self, log, optimization_object=None):
        super().__init__(log)


class Target:
    metering = "none"
    execution_timeout = 5

    def execute(self, snapshot_id, task, *, timeout):
        return dict(output=0.5, elapsed=0.01, status="completed")


class Benchmark(BaseBenchmark):
    def grade(self, task, output, *, timeout):
        # Imperfect scores exercise every epoch batch, independent of model luck.
        return dict(scores=dict(score=output["payload"]), artifacts=[])


def local_evaluation(self, stage, task, output, snapshot_id, timeout, execution_id, **kwargs):
    """Substitute only local Target/grader calls; persist real evaluator facts."""
    self.last_execution = None
    return (
        self.target.execute(snapshot_id, task, timeout=timeout)
        if stage == "execute"
        else self.benchmark.grade(task, output, timeout=timeout)
    )


def make_kernel(directory, *, use="population"):
    directory = Path(directory)
    store = SnapshotStore(directory, FileRules(lambda _: True, "all"))
    root = store.save(build_snapshot({"main.py": FileState(b"pass\n")}))
    archive = Archive(directory / "run", "run", snapshots={"run": store})

    def spec(name, **config):
        return dict(module=__name__, name=name, config=config, retry_safe=True)

    operators = {stage.value: spec("Operators", log=str(directory / "ops.log")) for stage in Stage}
    operators["optimize"]["config"]["optimization_object"] = dict(
        kind="instruction", paths=["main.py"]
    )
    operators["rollout"] = dict(
        module="library.algorithms.gepa.operators.rollout.gepa_minibatch_sampler",
        name="GEPAMinibatchSampler",
        config={},
        retry_safe=True,
    )
    tasks = tuple(
        Task(f"{split}-{i}", f"{split}-{i}", split, dict(input=i))
        for split, count in (("train", 100), ("val", 50), ("test", 300))
        for i in range(count)
    )
    kernel = Kernel(
        archive,
        store,
        operators,
        spec("Target"),
        dict(
            spec("Benchmark", log=str(directory / "eval.log")),
            prepared=evaluation_prepared(Benchmark, tasks),
            runtime=dict(directory=str(archive.directory), run_id="run", root_id=root.snapshot_id),
        ),
        tasks,
        surface=ScopeSpec(("main.py",)),
        implementation_id="gepa-audit-budget-v1",
        primary_metric="score",
        max_attempts=34,
        orchestrator=dict(use=use, config=dict(num_epochs=1, reflection_minibatch_size=3)),
    )
    return kernel, root


def test_population_freezes_its_derived_algorithm_threshold(tmp_path):
    kernel, _ = make_kernel(tmp_path, use="population")
    assert kernel.config["effective_max_metric_calls"] == 1954
    assert "flashrsi_gepa" not in kernel.config
