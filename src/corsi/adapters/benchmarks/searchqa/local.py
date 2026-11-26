# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare and score user-supplied searchqa tasks."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.benchmarks.searchqa.data import SPLITS, verify_local_dataset
from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark, _identity
from corsi.adapters.benchmarks.searchqa.benchmark import FRACTION, TOKEN, metrics
from corsi.substrate.configuration import fields, text
from corsi.substrate.json_io import load_json_strict


class SearchQA(ReferenceAnswerBenchmark):
    dataset = "searchqa"
    grader_id = "searchqa:skillopt-hard-f1:79124b37"
    scoring = "skillopt_hard_f1"
    grading_modes = (scoring,)
    metrics = {
        key: dict(FRACTION) for key in ("correct", "hard", "f1", "lite_exact_match", "lite_f1")
    }
    metrics["tokens"] = TOKEN
    failure_scores = {key: 0 for key in metrics}

    @classmethod
    def implementation_dependencies(cls, config):
        return (ReferenceAnswerBenchmark, verify_local_dataset, metrics)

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
        manifest, splits = verify_local_dataset(config["manifest"], cls.scoring)
        # Give the existing reference adapter a private copy of the verified
        # records. ASCII escaping keeps Unicode string content within one line
        # for its reader while preserving the decoded task and frozen input bytes.
        with TemporaryDirectory(prefix="corsi-qa-splits-") as directory:
            paths = dict.fromkeys(SPLITS)
            for split, rows in splits.items():
                path = Path(directory) / f"{split}.jsonl"
                path.write_text(
                    "".join(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n" for row in rows),
                    encoding="ascii",
                )
                paths[split] = path
            result = super().prepare(paths, context)
        provenance = context.write_json(f"private/{cls.dataset}-provenance.json", manifest)
        result["private_artifacts"].append(provenance)
        result["conditions"]["runtime_id"] = _identity(
            dict(
                prepared=result["conditions"]["runtime_id"], provenance_sha256=provenance["sha256"]
            )
        )
        return result

    @classmethod
    def score_answer(cls, answer, expected, grading):
        if grading != cls.scoring:
            raise ValueError("Unexpected SearchQA scoring protocol")
        aliases = load_json_strict(expected)
        if (
            not isinstance(aliases, list)
            or not aliases
            or any(not isinstance(a, str) or not a.strip() for a in aliases)
        ):
            raise ValueError("Invalid private SearchQA aliases")
        lite = metrics(answer, aliases, lite=True)
        if cls.scoring == "text_em_f1":
            return dict(correct=lite["exact_match"], **lite)
        paper = metrics(answer, aliases)
        return dict(
            correct=paper["exact_match"],
            hard=paper["exact_match"],
            f1=paper["f1"],
            lite_exact_match=lite["exact_match"],
            lite_f1=lite["f1"],
        )


class SearchQAText(SearchQA):
    grader_id = "searchqa:flashrsi-text-em-f1-v1"
    scoring = "text_em_f1"
    grading_modes = (scoring,)
    metrics = {key: dict(FRACTION) for key in ("correct", "exact_match", "f1")}
    metrics["tokens"] = TOKEN
    failure_scores = {key: 0 for key in metrics}
