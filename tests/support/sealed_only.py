# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Preparation fixture exercising real assembly without invented Gate tasks."""

from corsi.substrate.configuration import fields
from tests.support.recipe_components import Benchmark


class SplitBenchmark(Benchmark):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.compatibility import SPLITS

        value = fields(config, dict(splits=["test"]))
        value["splits"] = [SPLITS.get(split, split) for split in value["splits"]]
        return value

    @classmethod
    def prepare(cls, config, context):
        public = context.write_json("public/input.json", {"value": 1})
        private = context.write_json("private/answer.json", {"answer": 1})
        return dict(
            schema_version=1,
            tasks=[
                dict(
                    task_id=split,
                    content_id="content-" + split,
                    split=split,
                    public_input={"data": public},
                )
                for split in config["splits"]
            ],
            public_artifacts=[public],
            private_artifacts=[private],
            conditions=dict(
                grader_id=cls.grader_id,
                runtime_id=cls.runtime_id,
                metrics=cls.metrics,
                failure_scores=None,
                execution={},
                grading={"answer": private},
            ),
        )
