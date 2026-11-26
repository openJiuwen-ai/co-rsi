# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare and score user-supplied triviaqa tasks."""

import json
import string
import unicodedata
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.benchmarks.triviaqa.data import SCORING, SPLITS, verify_local_dataset
from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark, _identity
from corsi.substrate.configuration import fields, text
from corsi.substrate.json_io import load_json_strict


def _normalize(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    value = "".join(
        char for char in value
        if char not in string.punctuation and not unicodedata.category(char).startswith("P")
    )
    return " ".join(word for word in value.split() if word not in {"a", "an", "the"})


def _answer_metrics(prediction, answers):
    if not prediction.strip():
        return dict(exact_match=0.0, f1=0.0)
    predicted = _normalize(prediction)
    references = [_normalize(answer) for answer in answers]
    f1 = []
    for reference in references:
        p, r = predicted.split(), reference.split()
        overlap = sum((Counter(p) & Counter(r)).values())
        f1.append(float(p == r) if not p or not r else 2 * overlap / (len(p) + len(r)))
    return dict(exact_match=float(predicted in references), f1=max(f1))


FRACTION = dict(unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True)
TOKEN = dict(unit="token", direction="minimize", aggregation="mean")


class TriviaQA(ReferenceAnswerBenchmark):
    dataset = "triviaqa"
    scoring = SCORING
    grading_modes = (scoring,)
    grader_id = "triviaqa:mrqa-flashrsi-text-em-f1:v1"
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
        scores = _answer_metrics(answer, aliases)
        return dict(correct=scores["exact_match"], **scores)
