# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise the shipped runtime and real child processes against local HTTP only."""

import asyncio
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corsi.adapters.shared.backends import create_target
from corsi.agents.miniagent import MiniAgent, materialize
from tests.support.miniagent_http import provider


class BuiltinTests(unittest.TestCase):
    def test_final_answer_cannot_request_an_extra_turn(self):
        def emit_tool_marker_first(response):
            if len(requests) == 1:
                response["choices"][0]["message"]["content"] = "<｜｜DSML｜｜tool_calls>internal"

        for limit in (1, 2):
            with (
                self.subTest(max_turns=limit),
                provider(transform=emit_tool_marker_first) as (config, requests),
            ):
                result = asyncio.run(
                    MiniAgent({"llm": config, "max_turns": limit}).run("Answer")
                )
                self.assertEqual(len(requests), limit)
                self.assertEqual(result.status, "error" if limit == 1 else "finished")
                if limit == 2:
                    self.assertEqual(result.output, "42")

    def test_nonfinite_native_message_metadata_is_a_protocol_error(self):
        with TemporaryDirectory() as temporary:
            source = materialize(Path(temporary) / "source")
            (source / "runtime/agent.py").write_text(
                """async def run(**request):
    return {"stop_reason":"completed", "answer":"42", "turns":1, "usage":[],
            "messages":[{"content":"42", "metadata":float("nan")}]}
""",
                encoding="utf-8",
            )
            response = asyncio.run(MiniAgent({"source_dir": str(source)}).run("Answer"))
            self.assertEqual(response.status, "error")
            self.assertIn("Non-finite JSON", response.error_message)

    def test_malformed_native_result_never_becomes_success(self):
        original = {
            "stop_reason": "completed",
            "answer": "42",
            "messages": [],
            "turns": 1,
            "usage": [],
        }
        for field, value in (
            ("answer", {"text": "42"}),
            ("messages", "invalid"),
            ("turns", True),
            ("stop_reason", None),
        ):
            with self.subTest(field=field), TemporaryDirectory() as temporary:
                source = materialize(Path(temporary) / "source")
                result = {**original, field: value}
                (source / "runtime/agent.py").write_text(
                    "import json\nasync def run(**request):\n    return json.loads("
                    + repr(json.dumps(result))
                    + ")\n",
                    encoding="utf-8",
                )
                response = asyncio.run(MiniAgent({"source_dir": str(source)}).run("Answer"))
                self.assertEqual(response.status, "error")
                self.assertIn("Invalid MiniAgent result protocol", response.error_message)
                self.assertIsInstance(response.output, str)

    def test_conflicting_responses_usage_cannot_certify_target_billing(self):
        from corsi.substrate.metering.external_usage import usage_is_complete

        for canonical in (4, None):

            def conflict(response, *, canonical=canonical):
                response["usage"].update(
                    input_tokens=canonical, prompt_tokens=1, completion_tokens=5
                )

            with (
                self.subTest(input_tokens=canonical),
                provider(transform=conflict) as (config, requests),
                TemporaryDirectory() as temporary,
            ):
                output, steps, usage, error = create_target(
                    {**config, "model_api": "responses"}
                ).run_task(None, "Answer 42", Path(temporary))
            self.assertTrue(error)
            self.assertTrue(usage.usage_unknown)
            self.assertFalse(usage_is_complete(usage))
            self.assertEqual(len(requests), 1)

    def test_chat_requires_valid_consistent_terminal_reason(self):
        for reason in (None, "unknown", "tool_calls"):

            def change(response, *, reason=reason):
                response["choices"][0]["finish_reason"] = reason

            with (
                self.subTest(reason=reason),
                provider(transform=change) as (config, requests),
                TemporaryDirectory() as temporary,
            ):
                output, steps, usage, error = create_target(config).run_task(
                    None, "Answer 42", Path(temporary)
                )
            self.assertIsNotNone(error)
            self.assertTrue(usage.usage_unknown)
            self.assertEqual(usage.total_tokens, 6)
            self.assertEqual(len(requests), 1)

        def contradict(response):
            response["choices"][0]["finish_reason"] = "stop"

        with provider(editing=True, transform=contradict) as (config, requests):
            result = asyncio.run(MiniAgent({"llm": config}).run("Answer"))
        self.assertEqual(result.status, "error")
        self.assertIn("contradicts", result.error_message)

    def test_responses_requires_completed_response_and_output_items(self):
        for status in (None, "queued", "in_progress", "unknown", "partial_item"):

            def change(response, *, status=status):
                if status == "partial_item":
                    response["output"][0]["status"] = "in_progress"
                else:
                    response["status"] = status

            with (
                self.subTest(status=status),
                provider(transform=change) as (config, requests),
                TemporaryDirectory() as temporary,
            ):
                output, steps, usage, error = create_target(
                    {**config, "model_api": "responses"}
                ).run_task(None, "Answer 42", Path(temporary))
            self.assertIsNotNone(error)
            self.assertTrue(usage.usage_unknown)
            self.assertEqual(usage.total_tokens, 6)
            self.assertEqual(len(requests), 1)

    def test_extra_body_cannot_override_role_owned_fields(self):
        for field in (
            "model",
            "messages",
            "input",
            "instructions",
            "max_tokens",
            "max_completion_tokens",
            "max_output_tokens",
            "stream",
            "tools",
            "tool_choice",
            "reasoning",
            "unknown_extension",
        ):
            with self.subTest(field=field), patch("corsi.agents.miniagent._execution.ProcessRun") as process:
                with self.assertRaisesRegex(ValueError, "supported provider extension"):
                    MiniAgent({"llm": {"extra_body": {field: "override"}}})
                process.assert_not_called()

    def test_supported_extra_body_preserves_actual_model_and_budget(self):
        for protocol in ("chat_completions", "responses"):
            with self.subTest(protocol=protocol), provider() as (config, requests):
                result = asyncio.run(
                    MiniAgent(
                        {
                            "llm": {
                                **config,
                                "model_api": protocol,
                                "max_tokens": 37,
                                "extra_body": {
                                    "top_k": 9,
                                    "chat_template_kwargs": {"enable_thinking": False},
                                },
                            }
                        }
                    ).run("Answer 42")
                )
            self.assertEqual(result.status, "finished", result.error_message)
            self.assertEqual(requests[0]["model"], result.usage["model_calls"][0]["model"])
            self.assertEqual(
                requests[0].get("max_output_tokens", requests[0].get("max_tokens")), 37
            )
            self.assertEqual(requests[0]["top_k"], 9)

    def test_web_tools_discover_links_and_return_bounded_text_without_model_calls(self):
        page = "证" * 16001
        for status in (200, 503):
            with self.subTest(status=status), TemporaryDirectory() as folder:
                source = materialize(Path(folder) / "candidate")
                agent = source / "agent.yaml"
                agent.write_text(agent.read_text().replace("tools: [shell]", "tools: [web_search, web_fetch]"))
                documents = []

                def document_response(body):
                    if "query" in body:
                        return 200, {"overall_success": True, "items": [
                            {"title": "Evidence", "url": "https://fixture.invalid/article"},
                        ]}
                    return status, {"overall_success": True, "semanticDocument": page}

                def reply(response):
                    if len(calls) == 1:
                        name, args = "web_search", {"query": "Find evidence"}
                    elif len(calls) == 2:
                        name, args = "web_fetch", {"url": "https://fixture.invalid/article"}
                    else:
                        return
                    response["choices"][0].update(
                        finish_reason="tool_calls",
                        message=dict(role="assistant", content=None, tool_calls=[
                            dict(id=name, type="function", function=dict(
                                name=name, arguments=json.dumps(args),
                            )),
                        ]),
                    )

                with provider(transform=reply, document_requests=documents,
                              document_response=document_response) as (llm, calls):
                    endpoint = llm["base_url"] + "/document"
                    result = asyncio.run(MiniAgent(dict(
                        source_dir=source, max_turns=3, max_calls=3, llm=llm,
                        web=dict(search_url=endpoint, fetch_url=endpoint, api_key="fixture-document-key"),
                    )).run("Find and read a source"))
                self.assertEqual(result.status, "finished", result.error_message)
                self.assertEqual(len(calls), 3)
                self.assertEqual([row["role"] for row in result.audit["records"]], ["primary"] * 3)
                definitions = {row["function"]["name"]: row["function"] for row in calls[0]["tools"]}
                self.assertEqual(set(definitions), {"web_search", "web_fetch", "read_skill"})
                self.assertEqual(set(definitions["web_fetch"]["parameters"]["properties"]), {"url"})
                self.assertEqual(documents[1][0]["url"], "https://fixture.invalid/article")
                self.assertEqual([row[1] for row in documents], ["Bearer fixture-document-key"] * 2)
                results = [row["content"] for row in calls[-1]["messages"] if row["role"] == "tool"]
                self.assertIn("https://fixture.invalid/article", results[0])
                if status == 200:
                    self.assertEqual(len(results[1]), 16000)
                    self.assertTrue(results[1].startswith("证") and results[1].endswith("[Page text truncated]"))
                else:
                    self.assertIn("Tool web_fetch error:", results[1])
                    self.assertIn("502", results[1])
                self.assertNotIn("fixture-document-key", json.dumps(result.trace_events))

    def test_gateway_declines_retries_after_provider_failure(self):
        with provider(failures=1) as (llm, requests):
            result = asyncio.run(MiniAgent({
                "llm": {**llm, "llm_max_retries": 2}, "max_turns": 3,
            }).run("Answer 42"))
        self.assertEqual(result.status, "error")
        self.assertEqual(len(requests), 1)
        self.assertEqual(len(result.audit["records"]), 1)
        self.assertTrue(result.audit["violations"])

    def test_explicit_protocol_overrides_model_name_and_returns_success_events(self):
        from corsi.substrate.metering.external_usage import collect_usage

        for protocol, model, endpoint in (
            ("chat_completions", "gpt-custom", "/chat/completions"),
            ("responses", "custom-name", "/responses"),
        ):
            with self.subTest(protocol=protocol), provider() as (llm, requests):
                result = asyncio.run(
                    MiniAgent({"llm": {**llm, "model_name": model, "model_api": protocol}}).run(
                        "Answer 42"
                    )
                )
            self.assertEqual(
                (result.status, result.output), ("finished", "42"), result.error_message
            )
            self.assertTrue(requests[0]["_test_path"].endswith(endpoint))
            usage = collect_usage(result.usage["model_calls"])
            self.assertEqual(usage.total_tokens, 6)
            self.assertFalse(usage.usage_unknown)
            self.assertTrue(any(event["kind"] == "model_turn" for event in result.trace_events))
            self.assertTrue(result.usage["trace_complete"])

    def test_isolated_native_runtime_executes_shell_tool(self):
        import os

        command = "Write-Output 'NATIVE_SHELL_OK'" if os.name == "nt" else "printf NATIVE_SHELL_OK"
        with provider(shell_command=command) as (llm, requests):
            result = asyncio.run(MiniAgent({"llm": llm, "timeout": 30}).run("Use the shell."))
        self.assertEqual(result.status, "finished", result.error_message)
        self.assertEqual(len(requests), 2)
        tool_result = next(
            message["content"] for message in requests[1]["messages"] if message["role"] == "tool"
        )
        self.assertIn("NATIVE_SHELL_OK", tool_result)
        self.assertEqual(json.loads(tool_result)["exit_code"], 0)

    def test_call_resources_are_isolated(self):
        with TemporaryDirectory() as temporary:
            source = materialize(Path(temporary) / "source")
            original = (source / "prompts/system.md").read_text()
            (source / "runtime/agent.py").write_text(
                """from pathlib import Path
async def run(**request):
    marker = Path(request["workspace_dir"]) / "prompts/system.md"
    original = marker.read_text()
    marker.write_text("modified only in run")
    return {"stop_reason": "completed", "answer": original, "usage": [], "messages": [], "turns": 0}
""",
                encoding="utf-8",
            )
            agent = MiniAgent({"source_dir": str(source)})
            result = asyncio.run(agent.run("q"))
            self.assertEqual(result.output, original)
            self.assertEqual((source / "prompts/system.md").read_text(), original)

    def test_timeout_and_cancellation_clean_up_process(self):
        from unittest.mock import patch

        from corsi.substrate.process.supervision import ProcessRun

        instances = []

        class ObservedProcess(ProcessRun):
            def __init__(self):
                super().__init__()
                instances.append(self)

        with TemporaryDirectory() as temporary:
            source = materialize(Path(temporary) / "source")
            (source / "runtime/agent.py").write_text(
                "import asyncio\nasync def run(**request):\n    await asyncio.sleep(60)\n",
                encoding="utf-8",
            )
            with patch("corsi.agents.miniagent._execution.ProcessRun", ObservedProcess):
                result = asyncio.run(
                    MiniAgent({"source_dir": str(source), "timeout": 0.3}).run("q")
                )
                self.assertEqual(result.status, "error")
                self.assertIn("TimeoutError", result.error_message)

                async def cancel():
                    task = asyncio.create_task(MiniAgent({"source_dir": str(source)}).run("q"))
                    while not instances or instances[-1].communication is None:
                        await asyncio.sleep(0.01)
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task

                # Exclude the already completed timeout process from the readiness check.
                instances.clear()
                asyncio.run(cancel())
                self.assertTrue(instances[-1].state["process_exited"])
                self.assertTrue(instances[-1].state["scope_closed"])


if __name__ == "__main__":
    unittest.main()
