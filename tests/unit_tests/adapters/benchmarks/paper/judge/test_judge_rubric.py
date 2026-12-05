# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""L1 dual-rubric scoring: upstream parity, parsing, aggregation, cache, report validation."""

import copy
import hashlib
import json
import os

import pytest

from adapters.benchmarks.paper.judge import rubric
from adapters.benchmarks.paper.judge.cache import JudgeCache
from adapters.benchmarks.paper.judge.client import JudgeOutputError
from adapters.benchmarks.paper.judge.rubric import (
    DEFAULT_SETTINGS,
    FakeRubricJudge,
    aggregate_dimension,
    parse_review,
    rubric_conditions,
    validate_rubric_report,
)

pytestmark = pytest.mark.unit


def _dim_reviews(name, scores):
    return [
        {
            name: {
                "score": s,
                "justification": f"j{s}",
                "strengths": [],
                "weaknesses": [],
                "cited_sections": [f"sec{s}"],
            }
        }
        for s in scores
    ]


def _run(client, doc="x" * 500, cache=None, families=("general", "experiment")):
    return rubric.score(
        client,
        run_id="run",
        split="gate",
        task_id="t",
        snapshot_id="s1",
        doc=doc,
        conditions=rubric_conditions(client),
        cache=cache or JudgeCache(None),
        families=families,
        backoff_s=0,
    )


# ---------------------------------------------------------------- upstream parity


def test_prompts_verbatim():
    d = os.path.join(os.path.dirname(rubric.__file__), "prompts")
    for name, prefix in (
        ("paper_scoring_rubric.md", "487d6a63"),
        ("paper_scoring_experiment_rigor.md", "4ba81dd6"),
    ):
        with open(os.path.join(d, name), "rb") as f:
            assert hashlib.sha256(f.read()).hexdigest().startswith(prefix), name


def test_defaults_match_upstream():
    s = DEFAULT_SETTINGS
    assert (s["rubric_samples"], s["temperature"], s["max_validation_retries"]) == (5, 0.1, 3)
    assert (s["dispersion_range"], s["dispersion_mad"]) == (3, 1.0)
    rubric._check_weights(s)


def test_mean_range_mad_around_mean():
    a = aggregate_dimension(_dim_reviews("clarity", [5, 5, 6, 7, 9]), "clarity")
    assert a["mean"] == pytest.approx(6.4)
    assert a["score_range"] == 4
    assert a["mad"] == pytest.approx(1.4)  # median(|x-6.4|) = median(1.4,1.4,.4,.6,2.6)
    assert a["flagged_dispersion"]
    assert a["representative_justification"] == "j6"


def test_flag_thresholds():
    assert not aggregate_dimension(_dim_reviews("clarity", [6, 6, 6, 7, 7]), "clarity")[
        "flagged_dispersion"
    ]
    mad_only = aggregate_dimension(_dim_reviews("clarity", [4, 6, 4, 6, 5]), "clarity")
    assert (
        mad_only["score_range"] == 2
        and mad_only["mad"] == pytest.approx(1.0)
        and mad_only["flagged_dispersion"]
    )
    range_only = aggregate_dimension(_dim_reviews("clarity", [6, 6, 6, 6, 9]), "clarity")
    assert range_only["mad"] < 1.0 and range_only["flagged_dispersion"]


# ---------------------------------------------------------------- parsing


def _good(**over):
    item = {"score": 7, "justification": "ok", **over}
    return {d: dict(item) for d in rubric.GENERAL_DIMENSIONS}


def test_parse_valid_and_fenced():
    r = parse_review("```json\n" + json.dumps(_good(score=7.0)) + "\n```", "general")
    assert r["soundness"]["score"] == 7 and r["soundness"]["strengths"] == []


@pytest.mark.parametrize(
    "bad",
    [
        _good(score=11),
        _good(score="7"),
        _good(score=7.5),
        _good(score=True),
        _good(justification=" "),
    ],
)
def test_parse_strict(bad):
    with pytest.raises(JudgeOutputError):
        parse_review(json.dumps(bad), "general")


def test_parse_missing_dimension_and_free_text():
    missing = _good()
    del missing["overall"]
    for text in (json.dumps(missing), "the paper deserves a 7"):
        with pytest.raises(JudgeOutputError):
            parse_review(text, "general")


def test_schema_in_system_prompt():
    assert '"question_alignment"' in rubric.system_prompt("experiment")
    assert '"question_alignment"' not in rubric.system_prompt("general")
    assert "untrusted evidence" in rubric.system_prompt("general")


# ---------------------------------------------------------------- score


def test_constant_composite():
    r = _run(FakeRubricJudge("constant"))
    assert r["status"] == "scored" and len(r["calls"]) == 10
    assert r["general"]["score"] == pytest.approx(6.0)
    assert r["experiment"]["score"] == pytest.approx(6.0)
    assert r["composite_score"] == pytest.approx(6.0)
    assert r["dispersion_flags"] == []
    assert [c["cache_hit"] for c in r["calls"]] == [False] * 10


def test_general_only_light_variant():
    r = _run(FakeRubricJudge("constant"), families=("general",))
    assert len(r["calls"]) == 5 and r["experiment"] is None and r["composite_score"] is None
    assert r["general"]["score"] == pytest.approx(6.0)


def test_length_policy_prefers_longer():
    assert (
        _run(FakeRubricJudge("length"), doc="x" * 9000)["composite_score"]
        > _run(FakeRubricJudge("length"), doc="x" * 1500)["composite_score"]
    )


def test_noisy_flags_dispersion():
    r = _run(FakeRubricJudge("noisy", seed=1))
    assert r["status"] == "scored" and r["dispersion_flags"]
    assert all(
        f.startswith(("general_dispersion:", "experiment_dispersion:"))
        for f in r["dispersion_flags"]
    )


def test_repair_hint_recovers():
    j = FakeRubricJudge("repair")
    r = _run(j)
    assert r["status"] == "scored"
    assert all(c["attempts"] == 2 for c in r["calls"])
    assert j.calls == 20


@pytest.mark.parametrize("policy", ["invalid", "timeout"])
def test_invalid_and_timeout_bounded(policy):
    j = FakeRubricJudge(policy)
    r = _run(j)
    assert r["status"] == "invalid" and r["composite_score"] is None
    assert all(c["status"] == policy and c["attempts"] == 4 for c in r["calls"])
    assert j.calls == 40


def test_resume_reuses_cache(tmp_path):
    r1 = _run(FakeRubricJudge("constant"), cache=JudgeCache(tmp_path))
    j = FakeRubricJudge("constant")
    r2 = _run(j, cache=JudgeCache(tmp_path))
    assert j.calls == 0
    assert [c["cache_hit"] for c in r2["calls"]] == [True] * 10
    assert r1["composite_score"] == r2["composite_score"]
    r3 = _run(j, doc="y" * 500, cache=JudgeCache(tmp_path))
    assert [c["cache_hit"] for c in r3["calls"]] == [False] * 10


def test_report_reuses_one_sample_written_by_direct_call(tmp_path):
    judge = FakeRubricJudge("constant")
    cache = JudgeCache(tmp_path)
    inputs = rubric.RubricCalls("x" * 500, "t", rubric_conditions(judge), cache)
    direct = rubric.run_sample(judge, inputs, family="general", index=2)
    assert direct["status"] == "ok"

    report = _run(judge, cache=cache, families=("general",))
    assert [call["cache_hit"] for call in report["calls"]] == [False, False, True, False, False]
    assert report["calls"][2]["review"] == direct["review"]
    assert judge.calls == 5


def test_failed_samples_not_cached(tmp_path):
    _run(FakeRubricJudge("invalid"), cache=JudgeCache(tmp_path))
    j = FakeRubricJudge("invalid")
    _run(j, cache=JudgeCache(tmp_path))
    assert j.calls == 40


@pytest.mark.parametrize(
    "tamper",
    [
        lambda x: x.update(composite_score=x["composite_score"] + 0.5),
        lambda x: x.update(dispersion_flags=[]),
        lambda x: x["calls"][0]["review"]["clarity"].update(score=10),
        lambda x: x["calls"].pop(),
        lambda x: x.update(split="test"),
        lambda x: x["calls"][0]["usage"].update(input_tokens=-1),
        lambda x: x.update(families=["general"]),
    ],
)
def test_validator_catches_tampering(tamper):
    r = copy.deepcopy(_run(FakeRubricJudge("noisy", seed=2)))
    assert r["dispersion_flags"]
    tamper(r)
    with pytest.raises(ValueError):
        validate_rubric_report(r)
