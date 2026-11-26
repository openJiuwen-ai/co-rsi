# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""ACE derivation is Train-only and retains original task/output/private integrity."""

import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import pytest

from corsi.adapters.benchmarks.ace_reflection import PREFIX, ACEReflectionBenchmark, implementation
from corsi.substrate.evaluation.evaluator import AdapterError, Task


@pytest.fixture
def scene(tmp_path):
    directory = tmp_path / "runtime"
    directory.mkdir()

    def write_json(name, value):
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False))
        return dict(path=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    paths = {}
    for split in ("train", "val", "test"):
        path = tmp_path / (split + ".jsonl")
        path.write_text(
            json.dumps(
                dict(
                    task_id=split,
                    group=split,
                    prompt="Original question " + split + " 中文",
                    expected="42",
                )
            )
            + "\n"
        )
        paths[split] = str(path)
    config = ACEReflectionBenchmark.normalize_config(
        dict(
            benchmark=dict(
                module="corsi.adapters.benchmarks.reference_answer",
                name="ReferenceAnswerBenchmark",
                config=paths,
            )
        ),
        base_dir=tmp_path,
    )
    prepared = ACEReflectionBenchmark.prepare(config, SimpleNamespace(write_json=write_json))
    runtime = dict(prepared, directory=str(directory))
    grader = ACEReflectionBenchmark.from_runtime(config, runtime)
    return grader, {t["task_id"]: Task(**t) for t in prepared["tasks"]}


def reflected(task):
    public = dict(task.public_input)
    public["prompt"] = PREFIX + "Check evidence carefully.\n" + public["prompt"]
    identity = hashlib.sha256(json.dumps(public, sort_keys=True).encode()).hexdigest()
    return replace(task, public_input=public, content_id=identity)


def answer(task):
    return dict(
        status="completed",
        output=dict(
            task_id=task.task_id,
            content_id=task.content_id,
            repetition=task.repetition,
            answer="42",
            external_usage_complete=True,
            usage=dict(prompt_tokens=4, completion_tokens=2, total_tokens=6),
        ),
    )


def test_original_and_unicode_reflected_train_use_same_private_answer(scene):
    grader, tasks = scene
    for task in tasks.values():
        assert grader.grade(task, answer(task), timeout=1)["scores"]["correct"] == 1
    task = replace(reflected(tasks["train"]), repetition=2)
    evidence = answer(task)
    before = deepcopy(evidence)
    result = grader.grade(task, evidence, timeout=1)
    assert result["scores"] == dict(correct=1, tokens=6)
    assert evidence == before and task.content_id != tasks["train"].content_id


def test_current_ace_retry_tasks_retain_identity_and_private_grading_integrity(scene):
    from library.orchestrators.ace.orchestrator import _retry_tasks

    grader, tasks = scene
    before_tasks = deepcopy(tasks)
    before_files = {
        path.relative_to(grader.directory).as_posix(): path.read_bytes()
        for path in grader.directory.rglob("*")
        if path.is_file()
    }
    retries = _retry_tasks(
        SimpleNamespace(tasks=tuple(tasks.values())),
        ["train"],
        "Check supplied evidence carefully.",
    )
    for task in retries:
        original = tasks[task.task_id]
        assert task.content_id == original.content_id
        if task.split == "train":
            assert (
                task.public_input["prompt"]
                == PREFIX + "Check supplied evidence carefully.\n" + original.public_input["prompt"]
            )
        else:
            assert task == original
        evidence = answer(task)
        before_output = deepcopy(evidence)
        assert grader.grade(task, evidence, timeout=1)["scores"]["correct"] == 1
        assert evidence == before_output
    assert tasks == before_tasks
    assert before_files == {
        path.relative_to(grader.directory).as_posix(): path.read_bytes()
        for path in grader.directory.rglob("*")
        if path.is_file()
    }


@pytest.mark.parametrize(
    "module,name",
    [
        ("aime", "AIME"),
        ("searchqa", "SearchQA"),
        ("hotpotqa", "HotpotQA"),
        ("nq", "NaturalQuestions"),
        ("triviaqa", "TriviaQA"),
        ("musique", "MuSiQue"),
    ],
)
def test_reflected_scoring_preserves_each_existing_benchmark_protocol(scene, module, name):
    grader, tasks = scene
    cls = implementation(dict(module=f"corsi.adapters.benchmarks.{module}.benchmark", name=name, config={}))
    path = grader.directory / grader.inner.answers["path"]
    answers = json.loads(path.read_text())
    for row in answers.values():
        row.update(
            grading="aime" if module == "aime" else cls.scoring,
            expected="42" if module == "aime" else json.dumps(["42"]),
        )
    path.write_text(json.dumps(answers))
    reference = dict(grader.inner.answers, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    grader.inner = cls(grader.directory, grader.runtime_id, reference)
    original = tasks["train"]
    retry = reflected(original)
    first = grader.grade(original, answer(original), timeout=1)["scores"]
    second = grader.grade(retry, answer(retry), timeout=1)["scores"]
    assert first == second and second["correct"] == 1


@pytest.mark.parametrize(
    "case",
    [
        "val",
        "test",
        "hash",
        "changed_question",
        "extra_field",
        "output_original_id",
        "output_task",
        "output_repetition",
        "unknown_task",
        "original_input",
        "origins_tampered",
        "answers_tampered",
    ],
)
def test_invalid_identity_or_derivation_is_fatal(scene, case):
    grader, tasks = scene
    task = reflected(tasks[case] if case in ("val", "test") else tasks["train"])
    if case == "hash":
        task = replace(task, content_id="wrong")
    elif case == "changed_question":
        task = replace(task, public_input=dict(prompt=PREFIX + "reflection\nA different question"))
    elif case == "extra_field":
        task = replace(task, public_input=dict(task.public_input, injected="value"))
    elif case == "unknown_task":
        task = replace(task, task_id="unknown")
    elif case == "original_input":
        task = replace(tasks["train"], public_input=dict(prompt="modified"))
    elif case in ("origins_tampered", "answers_tampered"):
        reference = grader.origins if case == "origins_tampered" else grader.inner.answers
        (grader.directory / reference["path"]).write_text("{}")
    evidence = answer(task)
    if case == "output_original_id":
        evidence["output"]["content_id"] = tasks["train"].content_id
    elif case == "output_task":
        evidence["output"]["task_id"] = "other"
    elif case == "output_repetition":
        evidence["output"]["repetition"] += 1
    with pytest.raises(AdapterError) as failure:
        grader.grade(task, evidence, timeout=1)
    assert failure.value.fatal
