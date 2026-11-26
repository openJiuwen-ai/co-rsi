# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare and score user-supplied hotpotqa tasks."""

import json
import re
import string
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.benchmarks.hotpotqa.data import SCORING, SPLITS, verify_local_dataset
from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark, _identity
from corsi.substrate.configuration import fields, text
from corsi.substrate.json_io import load_json_strict


def _normalize(value):
    value = value.lower().translate(str.maketrans("", "", string.punctuation))
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", value).split())


def _answer_metrics(prediction, answers):
    predicted = _normalize(prediction)
    em, f1 = [], []
    for answer in answers:
        reference = _normalize(answer)
        em.append(float(predicted == reference))
        p, r = predicted.split(), reference.split()
        overlap = sum((Counter(p) & Counter(r)).values())
        if (
            (predicted in {"yes", "no", "noanswer"} or reference in {"yes", "no", "noanswer"})
            and predicted != reference
        ):
            f1.append(0.0)
        else:
            f1.append(2 * overlap / (len(p) + len(r)) if overlap else 0.0)
    return dict(exact_match=max(em), f1=max(f1))


FRACTION = dict(unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True)
TOKEN = dict(unit="token", direction="minimize", aggregation="mean")


class HotpotQA(ReferenceAnswerBenchmark):
    dataset = "hotpotqa"
    scoring = SCORING
    grading_modes = (scoring,)
    grader_id = "hotpotqa:context-answer-em-f1:36358534:v1"
    metrics = {key: dict(FRACTION) for key in ("correct", "exact_match", "f1")}
    metrics["tokens"] = TOKEN
    failure_scores = dict.fromkeys(metrics, 0)

    @classmethod
    def implementation_dependencies(cls, config):
        return (ReferenceAnswerBenchmark, verify_local_dataset, _answer_metrics)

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
            raise ValueError("Unexpected QA scoring protocol")
        aliases = load_json_strict(expected)
        if (
            not isinstance(aliases, list)
            or not aliases
            or any(not isinstance(a, str) or not a.strip() for a in aliases)
        ):
            raise ValueError("Invalid private QA aliases")
        if len(aliases) != 1:
            raise ValueError("HotpotQA has one native answer")
        scores = _answer_metrics(answer, aliases)
        return dict(correct=scores["exact_match"], **scores)
