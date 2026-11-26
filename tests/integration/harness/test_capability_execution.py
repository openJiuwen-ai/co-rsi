# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable component checks; no POSIX durability or Runner claim is made."""

import asyncio
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark
from corsi.adapters.targets.harness.legacy import SnapshotHarness
from corsi.adapters.workers.workspace.candidate_bridge import edit_candidate
from corsi.contracts.models import FileState, ScopeSpec
from corsi.substrate.evaluation.evaluator import AdapterError, Task
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import (
    CandidateDirectory,
    FileRules,
    SnapshotStore,
    build_snapshot,
)
from tests.support.formal_agent_components_fixtures import ArtifactSink
from tests.support.paths import PROJECT


class FormalAgentComponents(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def candidate(self):
        root = self.root / "candidate"
        (root / "prompts").mkdir(parents=True)
        (root / "prompts/system.md").write_bytes(b"before")
        (root / "readme.txt").write_bytes(b"readonly")
        (root / "secret.txt").write_bytes(b"no_access")
        scope = ScopeGuard(ScopeSpec(("prompts/system.md",), ("readme.txt",), ("secret.txt",)))
        return CandidateDirectory(root, "parent", scope)

    def worker(self, action, *, unknown=False):
        class Worker:
            records = []

            def edit(self, root, instruction, scope):
                if (root / "secret.txt").exists():
                    raise AssertionError("NoAccess data leaked")
                action(root)
                self.records.append(
                    dict(
                        execution_completed=True,
                        committed=True,
                        error=None,
                        usage=UsageStats(llm_calls=1, usage_unknown=unknown),
                    )
                )

        return Worker()

    def test_real_worker_process_edits_through_candidate_capability(self):
        from corsi.adapters.workers.miniagent import MiniAgentWorker
        from tests.support.miniagent_http import provider

        def transform(response):
            message = response["choices"][0]["message"]
            for tool in message.get("tool_calls", []):
                arguments = json.loads(tool["function"]["arguments"])
                arguments["path"] = "prompts/system.md"
                tool["function"]["arguments"] = json.dumps(arguments)

        candidate = self.candidate()
        with provider(editing=True, transform=transform) as (llm, requests):
            worker = MiniAgentWorker(llm, max_turns=3, timeout=30)
            changed = edit_candidate(candidate, worker, "Update the system prompt")
        self.assertEqual(changed, ("prompts/system.md",))
        self.assertEqual(candidate.read_bytes("prompts/system.md"), b"updated")
        self.assertTrue(requests)
        self.assertFalse(worker.records[-1]["usage"].usage_unknown)

    def test_real_target_process_uses_snapshot_prompt(self):
        from corsi.agents.miniagent import materialize
        from tests.support.miniagent_http import provider

        source = materialize(self.root / "source")
        (source / "prompts/system.md").write_text("SNAPSHOT_PROMPT_MARKER")
        store = SnapshotStore(self.root, FileRules(lambda _: True, "test"))
        parent = store.capture(
            source,
            [path.relative_to(source).as_posix() for path in source.rglob("*") if path.is_file()],
        )
        target = SnapshotHarness(self.root, "test-run", {"max_tokens": 128})
        task = Task("one", "content", "train", dict(prompt="Return 42"))
        with (
            provider() as (llm, requests),
            patch.dict(
                os.environ,
                dict(
                    OPENAI_API_KEY=llm["api_key"],
                    OPENAI_BASE_URL=llm["base_url"],
                    MODEL_NAME=llm["model_name"],
                ),
            ),
            patch("corsi.adapters.targets.harness.agent.Archive", ArtifactSink),
        ):
            result = target.execute(parent.snapshot_id, task, timeout=30)
        self.assertEqual(result["output"]["answer"], "42")
        self.assertTrue(
            any("SNAPSHOT_PROMPT_MARKER" in str(request["messages"]) for request in requests)
        )
        self.assertEqual(result["token_usage"]["usage"], dict(input_tokens=4, output_tokens=2))

    def benchmark(self):
        scene = PROJECT / "tests/fixtures/harness/tasks"
        config = ReferenceAnswerBenchmark.normalize_config(
            dict(train="train.jsonl", gate="val.jsonl"), base_dir=scene
        )
        prepared = ReferenceAnswerBenchmark.prepare(config, ArtifactSink(self.root))
        runtime = dict(
            directory=str(self.root),
            conditions=prepared["conditions"],
            private_artifacts=prepared["private_artifacts"],
        )
        return prepared, ReferenceAnswerBenchmark.from_runtime(config, runtime)

    def target_call(self, *, unknown=False, error=None, cancel=False):
        store = SnapshotStore(self.root, FileRules(lambda _: True, "test"))
        parent = store.save(build_snapshot({"prompts/system.md": FileState(b"parent")}))
        child = store.save(
            build_snapshot({"prompts/system.md": FileState(b"candidate")}, parent=parent)
        )
        target = SnapshotHarness(self.root, "test-run", {})
        task = Task("public-task", "content", "train", dict(prompt="question"))
        usage = UsageStats(
            prompt_tokens=3, completion_tokens=2, total_tokens=5, llm_calls=1, usage_unknown=unknown
        )
        observed = {}

        def run(adapter, resources, prompt, working, ctx=None):
            observed["prompt"] = (resources / "prompts/system.md").read_bytes()
            observed["resources"], observed["working"] = resources, Path(working)
            self.assertEqual(prompt, "question")
            self.assertNotEqual(resources, Path(working))
            result = ("42", [], usage, error)
            if cancel:
                exc = asyncio.CancelledError()
                exc.target_result = result
                raise exc
            return result

        with (
            patch.dict(
                os.environ,
                dict(
                    OPENAI_API_KEY="fake-key",
                    OPENAI_BASE_URL="http://fake",
                    MODEL_NAME="fake-model",
                ),
            ),
            patch("corsi.adapters.targets.harness.agent.Archive", ArtifactSink),
            patch("corsi.agents.miniagent.runner.MiniAgentAdapter.run_task", run),
        ):
            try:
                value = target.execute(child.snapshot_id, task, timeout=2)
            except AdapterError as exc:
                value = exc
        self.assertEqual(observed["prompt"], b"candidate")
        self.assertFalse(observed["resources"].exists())
        self.assertFalse(observed["working"].exists())
        return value, child


if __name__ == "__main__":
    unittest.main()
