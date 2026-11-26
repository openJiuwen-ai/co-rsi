# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Two explicit SearchQA protocols, compatible with the local FlashRSI paths.

Formulas follow FlashRSI metrics.py and its SkillOpt experiment evaluator.
Provenance and upstream notices are packaged with the SearchQA scenario.
"""

import re
import string
import unicodedata
from collections import Counter
from pathlib import Path

from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark, _identity
from corsi.adapters.benchmarks.searchqa.data import verify_dataset
from corsi.substrate.configuration import fields, text
from corsi.substrate.json_io import load_json_strict


def normalize(value, *, lite=False):
    value = unicodedata.normalize("NFKC", value).casefold() if lite else value.lower()
    value = "".join(
        char
        for char in value
        if char not in string.punctuation
        and (not lite or not unicodedata.category(char).startswith("P"))
    )
    if lite:
        return " ".join(word for word in value.split() if word not in {"a", "an", "the"})
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", value).split())


def metrics(prediction, answers, *, lite=False):
    if not answers:
        raise ValueError("SearchQA requires reference answers")
    if lite and not prediction.strip():
        return dict(exact_match=0.0, f1=0.0)
    if not lite:
        tags = re.findall(r"<answer>(.*?)</answer>", prediction, re.I | re.S)
        lines = [line.strip() for line in prediction.splitlines() if line.strip()]
        prediction = tags[-1].strip() if tags else lines[-1] if lines else prediction.strip()
    predicted = normalize(prediction, lite=lite)
    references = [normalize(answer, lite=lite) for answer in answers]
    f1 = []
    for reference in references:
        p, r = predicted.split(), reference.split()
        overlap = sum((Counter(p) & Counter(r)).values())
        f1.append(float(p == r) if not p or not r else 2 * overlap / (len(p) + len(r)))
    return dict(exact_match=float(predicted in references), f1=max(f1))


FRACTION = dict(unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True)
TOKEN = dict(unit="token", direction="minimize", aggregation="mean")


class SearchQA(ReferenceAnswerBenchmark):
    grader_id = "searchqa:skillopt-hard-f1:79124b37"
    scoring = "skillopt_hard_f1"
    grading_modes = (scoring,)
    metrics = {
        key: dict(FRACTION) for key in ("correct", "hard", "f1", "lite_exact_match", "lite_f1")
    }
    metrics["tokens"] = TOKEN
    failure_scores = {key: 0 for key in metrics}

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
        if manifest["scoring"] != cls.scoring:
            raise ValueError("SearchQA scorer differs from frozen dataset protocol")
        from corsi.compatibility import dataset_paths

        paths = dataset_paths(config["manifest"])
        result = super().prepare(paths, context)
        provenance = context.write_json("private/searchqa-provenance.json", manifest)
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
