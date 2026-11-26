# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""FlashRSI-compatible AIME final-integer protocol under common contracts."""

from pathlib import Path

from corsi.adapters.benchmarks.aime.data import extract_answer, verify_dataset
from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark, _identity
from corsi.substrate.configuration import fields, text


class AIME(ReferenceAnswerBenchmark):
    grader_id = "aime:final-integer-v1"
    grading_modes = ("aime",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {}, required=("manifest",))
        text(result["manifest"], "manifest")
        path = Path(result["manifest"])
        result["manifest"] = str((path if path.is_absolute() else Path(base_dir) / path).resolve())
        return result

    @classmethod
    def input_resources(cls, config):
        return [dict(field="manifest", path=config["manifest"], kind="file")]

    @classmethod
    def prepare(cls, config, context):
        manifest = verify_dataset(config["manifest"])
        from corsi.compatibility import dataset_paths

        paths = dataset_paths(config["manifest"])
        prepared = super().prepare(paths, context)
        provenance = context.write_json("private/aime-provenance.json", manifest)
        prepared["private_artifacts"].append(provenance)
        prepared["conditions"]["runtime_id"] = _identity(
            dict(
                prepared=prepared["conditions"]["runtime_id"],
                provenance_sha256=provenance["sha256"],
            )
        )
        return prepared

    @staticmethod
    def matches(answer, expected, grading):
        if grading != "aime":
            raise ValueError("Unexpected AIME grading protocol")
        return extract_answer(answer) == expected
