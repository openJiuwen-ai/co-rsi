# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explain deterministic grading without rewriting the authoritative ledger."""

import json

from corsi.views.reading_view import reading_directory, scoped_reading
from corsi.substrate.storage._archive_storage import read_regular
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


def deterministic(binding):
    from corsi.compatibility import reference

    binding = reference(binding)
    if (binding.get("module"), binding.get("name")) == (
        "corsi.adapters.benchmarks.ace_reflection",
        "ACEReflectionBenchmark",
    ):
        return deterministic(binding.get("config", {}).get("benchmark", {}))
    return (binding.get("module"), binding.get("name")) in {
        ("corsi.adapters.benchmarks.reference_answer", "ReferenceAnswerBenchmark"),
        ("corsi.adapters.benchmarks.aime.benchmark", "AIME"),
        ("corsi.adapters.benchmarks.searchqa.benchmark", "SearchQA"),
        ("corsi.adapters.benchmarks.searchqa.local", "SearchQA"),
        ("corsi.adapters.benchmarks.searchqa.local", "SearchQAText"),
        ("corsi.adapters.benchmarks.searchqa.benchmark", "SearchQAText"),
        ("corsi.adapters.benchmarks.context_qa.hotpotqa", "HotpotQA"),
        ("corsi.adapters.benchmarks.hotpotqa.benchmark", "HotpotQA"),
        ("corsi.adapters.benchmarks.context_qa.nq", "NaturalQuestions"),
        ("corsi.adapters.benchmarks.nq.benchmark", "NaturalQuestions"),
        ("corsi.adapters.benchmarks.context_qa.triviaqa", "TriviaQA"),
        ("corsi.adapters.benchmarks.triviaqa.benchmark", "TriviaQA"),
        ("corsi.adapters.benchmarks.context_qa.musique", "MuSiQue"),
        ("corsi.adapters.benchmarks.musique.benchmark", "MuSiQue"),
        ("corsi.adapters.benchmarks.fixed_dataset.benchmark", "FixedSearchQA"),
        ("corsi.adapters.benchmarks.fixed_dataset.benchmark", "FixedHotpotQA"),
        ("corsi.adapters.benchmarks.fixed_dataset.benchmark", "FixedNaturalQuestions"),
        ("corsi.adapters.benchmarks.fixed_dataset.benchmark", "FixedTriviaQA"),
        ("corsi.adapters.benchmarks.fixed_dataset.benchmark", "FixedMuSiQue"),
    }


def explain(usage, facts, binding):
    selected = [
        f
        for f in facts
        if deterministic(binding)
        and f.get("metering") == "none"
        and f.get("context", {}).get("purpose") == "grading_usage"
    ]
    return dict(
        deterministic_grading_records=len(selected),
        incomplete_usage=max(
            0, usage.get("incomplete_usage", 0) - sum(not f["usage"]["complete"] for f in selected)
        ),
        unknown_call_counts=max(
            0,
            usage.get("unknown_call_counts", 0)
            - sum(f.get("call_count") is None for f in selected),
        ),
        incomplete_cost=max(0, usage.get("incomplete_cost", 0) - len(selected)),
    )


def committed_facts(archive, sequence):
    """The reading projection must not outrun the report's committed prefix."""
    return [
        json.loads(read_regular(archive.directory, artifact["path"]))
        for row in archive.query(kind="usage_recorded")
        if sequence is None or row["sequence"] <= sequence
        for artifact in row["event"]["artifacts"]
    ]


@scoped_reading
def interpretation(directory, report):
    directory = reading_directory(directory, sequence=report.get("sequence"))
    store = SnapshotStore(directory, FileRules(lambda _: True, "usage reading"), create=False)
    archive = Archive(
        directory, report["run_id"], snapshots={report["run_id"]: store}, read_only=True
    )
    for row in archive.query(kind="runtime_recorded"):
        event = row["event"]
        if event.get("metadata", {}).get("key") == "recipe:identity":
            identity = json.loads(read_regular(directory, event["artifacts"][0]["path"]))
            binding = identity["config"]["evaluation"]["benchmark"]
            return explain(
                report["usage"], committed_facts(archive, report.get("sequence")), binding
            )
    raise ValueError("No committed scoring identity for usage explanation")
