# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Benchmark fixture for exercising prepared split requirements."""

from corsi.substrate.configuration import fields
from tests.support.recipe_components import Benchmark


def configure(recipe_config, *, attempts, splits):
    recipe_config["loop"]["max_attempts"] = attempts
    recipe_config["evaluation"]["benchmark"] = dict(
        module=__name__, name="SplitBenchmark", metering="none", config=dict(splits=splits)
    )
    return recipe_config


class SplitBenchmark(Benchmark):
    @classmethod
    def resolve_config(cls, config, *, base_dir):
        from corsi.compatibility import SPLITS

        value = fields(config, dict(splits=["test"]))
        value["splits"] = [SPLITS.get(split, split) for split in value["splits"]]
        return value

    @classmethod
    def prepare(cls, config, context):
        from tests.support.benchmark import prepare_benchmark

        public = context.write_json("public/input.json", {"value": 1})
        private = context.write_json("private/answer.json", {"answer": 1})
        return prepare_benchmark(
            cls,
            [
                dict(
                    task_id=split,
                    content_id="content-" + split,
                    split=split,
                    public_input={"data": public},
                )
                for split in config["splits"]
            ],
            public=[public],
            private=[private],
            grading={"answer": private},
        )
