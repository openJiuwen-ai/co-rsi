"""Synthetic SearchQA tasks, model endpoint, and operators for the public joint example."""

from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from corsi.adapters.benchmarks.pinned_data import digest, encode
from corsi.contracts.benchmark import prepared_benchmark
from corsi.substrate.json_io import load_json_strict
from adapters.benchmarks.searchqa.benchmark import SearchQA, _split_tasks
from corsi.contracts.interfaces import DiagnoseContext, DiagnoseOperator, OptimizeContext, OptimizeOperator
from corsi.contracts.models import DiagnosisReport, ScopeView
from corsi.substrate.configuration import fields, text


class OfflineSearchQABenchmark(SearchQA):
    """Unpinned SearchQA-scoring benchmark for offline integration tests."""

    grader_id = "offline-searchqa:skillopt-hard-f1:v1"

    @classmethod
    def implementation_dependencies(cls, config):
        return (SearchQA, _split_tasks)

    @classmethod
    def resolve_config(cls, config, *, base_dir):
        from corsi.compatibility import SPLITS, aliases

        config = aliases(config, SPLITS)
        result = fields(config, {"test": None}, required=("train", "val"))
        for split in ("train", "val", "test"):
            value = result[split]
            if value is None and split == "test":
                continue
            text(value, split)
            path = Path(value)
            if not path.is_absolute():
                path = Path(base_dir) / path
            result[split] = str(path.resolve())
        return result

    @classmethod
    def input_resources(cls, config):
        return [
            dict(field=split, path=config[split], kind="file")
            for split in ("train", "val", "test")
            if config[split] is not None
        ]

    @classmethod
    def prepare(cls, config, context):
        splits = {}
        for split, path in config.items():
            if path:
                lines = Path(path).read_text(encoding="utf-8").splitlines()
                splits[split] = [load_json_strict(line) for line in lines if line.strip()]
        tasks, answers = _split_tasks(splits, cls.grading_modes)
        private = context.write_json("private/harness-answers.json", answers)
        runtime_id = digest(encode(dict(tasks=tasks, answers_sha256=private["sha256"])))
        private_artifacts = [private]
        return prepared_benchmark(
            tasks=tasks,
            public_artifacts=[],
            private_artifacts=private_artifacts,
            grader_id=cls.grader_id,
            runtime_id=runtime_id,
            metrics=cls.metrics,
            primary_metric="correct",
            execution={},
            grading=dict(answers=private),
        )


@contextmanager
def hybrid_liteagent_llm_server(*, answer_map: dict[str, str], host: str = "127.0.0.1"):
    """Mock OpenAI Chat Completions server reflecting system prompt & jev_gate `continue` turns."""
    requests_log: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
            requests_log.append(body)
            messages = body.get("messages") or []
            system_text = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
            user_text = next((m.get("content", "") for m in messages if m.get("role") == "user"), "")
            has_verify_rule = "VERIFY_ENTITIES" in system_text
            has_jev_continue = any(
                m.get("role") == "user" and "System-1 verification gate" in str(m.get("content", ""))
                for m in messages
            )

            gold = "unknown"
            is_multihop = False
            for q_key, ans in answer_map.items():
                if q_key in user_text:
                    gold = ans
                    is_multihop = "multihop" in q_key.lower()
                    break

            if is_multihop:
                # Multi-hop questions require BOTH `VERIFY_ENTITIES` in Harness AND `jev_gate` continue from M1!
                if has_verify_rule and has_jev_continue:
                    content = f"<answer>{gold}</answer>"
                else:
                    content = "<answer>unverified_draft_guess</answer>"
            else:
                # Single-hop questions succeed once Harness has `VERIFY_ENTITIES`.
                if has_verify_rule:
                    content = f"<answer>{gold}</answer>"
                else:
                    content = "<answer>unverified_draft_guess</answer>"

            payload = json.dumps(
                {
                    "id": "hybrid-m2-mock",
                    "object": "chat.completion",
                    "created": 1,
                    "model": "hybrid-m2-mock",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": content},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 6, "total_tokens": 18},
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer((host, 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    try:
        yield (
            {
                "api_key": "offline-m2-key",
                "base_url": f"http://127.0.0.1:{server.server_port}/v1",
                "model_name": "hybrid-m2-mock",
            },
            requests_log,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


class HybridHarnessPromptDiagnoser(DiagnoseOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config: dict, *, base_dir=None) -> dict:
        return fields(config, {})

    def diagnose(self, parent: ScopeView, rollout: dict, ctx: DiagnoseContext) -> DiagnosisReport:
        failed = [
            item["task_id"]
            for item in rollout.get("items") or ()
            if float((item.get("scores") or {}).get("correct", 0.0)) < 0.5
        ]
        return DiagnosisReport(
            parent_snapshot_id=parent.snapshot_id,
            summary=f"Harness diagnosis found {len(failed)} unverified answers: {failed}",
        )


class HybridHarnessPromptOptimizer(OptimizeOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config: dict, *, base_dir=None) -> dict:
        return fields(config, dict(mode="add_verify_rule"))

    def __init__(self, *, mode: str = "add_verify_rule") -> None:
        self.mode = mode

    def optimize(self, workspace, diagnosis: DiagnosisReport, ctx: OptimizeContext) -> None:
        assert workspace.access("prompts/system.md") == "editable"
        current = workspace.read_bytes("prompts/system.md").decode("utf-8")
        if self.mode == "add_verify_rule":
            if "VERIFY_ENTITIES" not in current:
                workspace.write_bytes(
                    "prompts/system.md",
                    (current.rstrip() + "\n\nRule VERIFY_ENTITIES: verify multi-hop entities before <answer>.\n").encode("utf-8"),
                )
        elif self.mode == "tighten_threshold":
            if workspace.access("middleware/jev_gate_config.yaml") == "editable":
                workspace.write_bytes(
                    "middleware/jev_gate_config.yaml",
                    b"confidence_threshold: 0.51\nmax_continues: 2\ntimeout_s: 1.0\n",
                )
