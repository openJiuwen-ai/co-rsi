# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Benchmark data/protocol registration, independent of the selected harness."""

from dataclasses import dataclass
from importlib import import_module


@dataclass(frozen=True)
class Benchmark:
    data: str | None
    module: str
    graders: dict
    source: str | None = None
    local_module: str | None = None
    supports_full_pool: bool = False
    task_kind: str = "text"
    primary_metric: str = "correct"
    option_keys: tuple = ()

    def validate(self, config):
        extra = config.get("options", {})
        local = config.get("source") == "local"
        allowed = ("splits",) if local and self.local_module else self.option_keys
        if not isinstance(extra, dict) or set(extra) - set(allowed):
            raise ValueError("Unknown benchmark options")
        if local and self.local_module:
            if config.get("scoring") not in self.graders:
                raise ValueError("Benchmark scoring protocol differs from registration")
            self.local_counts(config)
            return
        if self.source == "local":
            raise ValueError("Benchmark requires source: local and explicit split files")
        if self.source is None:
            if set(config) & {"source", "scoring"}:
                raise ValueError("Benchmark uses its built-in source and scorer")
        elif config.get("source") != self.source or config.get("scoring") not in self.graders:
            raise ValueError("Benchmark source or scoring protocol differs from registration")

    def local_counts(self, config):
        return import_module(self.data).counts_for(config)

    def resolve_input_paths(self, config, base_dir):
        if self.local_module:
            import_module(self.data).resolve_splits(config, base_dir)

    def options(self, config):
        return dict(
            config.get("options", {}),
            **{key: config[key] for key in ("counts", "seed", "scoring") if key in config},
        )

    def adapter(self, options):
        return dict(
            module=self.local_module if "splits" in options else self.module,
            name=self.graders[options.get("scoring")],
            config=dict(manifest="dataset/manifest.json"),
        )

    def definition(self):
        return import_module(self.data).definition()

    def prepare(self, destination, cache, options, *, offline, cancelled):
        data = import_module(self.data)
        if "splits" in options:
            manifest, payloads = data.build_local(
                options["splits"], options["scoring"], cancelled=cancelled,
            )
            if manifest["inputs"] != options["input_checksums"]:
                raise ValueError("Local QA input changed after planning")
            return data.write_local_dataset(destination, manifest, payloads)
        raw = data.sources(cache, offline=offline, cancelled=cancelled)
        return data.write_dataset(destination, raw, **options)

    def data_plan(self, config, *, cancelled=lambda: False):
        if config.get("source") == "local":
            data = import_module(self.data)
            manifest, _ = data.build_local(
                config["options"]["splits"], config["scoring"],
                cancelled=cancelled,
            )
            if {**dict.fromkeys(data.SPLITS, 0), **manifest["counts"]} != config["counts"]:
                raise ValueError("Local QA counts differ from the supplied JSONL files")
            return dict(
                kind="qa_splits", benchmark=config["name"], files={},
                inputs=manifest["inputs"], counts=manifest["counts"],
            )
        return self.definition()


class HelloWorldBenchmark(Benchmark):
    def validate(self, config):
        super().validate(config)
        counts = config.get("counts")
        if counts not in ({"test": 1}, {"train": 0, "val": 0, "test": 1}) or any(
            type(value) is not int for value in counts.values()
        ):
            raise ValueError("Hello World requires exactly one Test task")
        config["counts"] = dict(train=0, val=0, test=1)

    def adapter(self, options):
        return dict(module=self.module, name=self.graders[None], config={})

    def definition(self):
        return dict(benchmark="hello_world", kind="embedded", files={})

    def prepare(self, destination, cache, options, *, offline, cancelled):
        # The Benchmark publishes the task and its private answer during initialization.
        return None


BENCHMARKS = {
    "hello_world": HelloWorldBenchmark(
        None, "corsi.adapters.benchmarks.hello_world", {None: "HelloWorld"}
    ),
    "aime": Benchmark(
        "corsi.adapters.benchmarks.aime.data",
        "corsi.adapters.benchmarks.aime.benchmark",
        {None: "AIME"},
        option_keys=("prompt_protocol",),
        supports_full_pool=True,
    ),
    "searchqa": Benchmark(
        "corsi.adapters.benchmarks.searchqa.data",
        "corsi.adapters.benchmarks.searchqa.benchmark",
        {"skillopt_hard_f1": "SearchQA", "text_em_f1": "SearchQAText"},
        source="skillopt2000",
        local_module="corsi.adapters.benchmarks.searchqa.local",
        supports_full_pool=True,
    ),
}

for _name, _class, _scoring in (
    ("hotpotqa", "HotpotQA", "hotpot_answer_em_f1"),
    ("nq", "NaturalQuestions", "text_em_f1"),
    ("triviaqa", "TriviaQA", "text_em_f1"),
    ("musique", "MuSiQue", "musique_answer_em_f1"),
):
    BENCHMARKS[_name] = Benchmark(
        f"corsi.adapters.benchmarks.{_name}.data",
        f"corsi.adapters.benchmarks.{_name}.benchmark",
        {_scoring: _class},
        source="local",
        local_module=f"corsi.adapters.benchmarks.{_name}.benchmark",
    )


def benchmark(name):
    try:
        return BENCHMARKS[name]
    except (KeyError, TypeError):
        raise ValueError(f"Unknown registered benchmark: {name}") from None


def resolve_input_paths(config, base_dir):
    name = config.get("name")
    if isinstance(name, str) and name in BENCHMARKS:
        BENCHMARKS[name].resolve_input_paths(config, base_dir)
