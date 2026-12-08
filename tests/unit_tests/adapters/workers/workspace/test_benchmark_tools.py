"""Stage tool admission and native transport, without an external model."""

import json
import os
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from corsi.adapters.workers.agentic.benchmark_tools import ToolSession, native_arguments, serve
from corsi.adapters.workers.agentic.tool_relay import exchange
from corsi.contracts.benchmark_tools import ToolContext, ToolResult, ToolSpec


def session(tmp_path):
    records = []
    tool = SimpleNamespace(
        spec=ToolSpec("sample", "Return a public marker", {"type": "object"}, {"type": "object"}),
        invoke=lambda arguments, *, context: ToolResult("validation_failed", {"marker": context.call_id}),
    )
    available = {"sample": tool, "other": tool}
    context = ToolContext(
        "owning-call",
        tmp_path,
        time.monotonic() + 20,
        lambda name, value: records.append((name, value)),
        None,
        {},
        tmp_path,
        4096,
    )
    return ToolSession(available, ["sample"], context), records


def test_authorized_tool_and_validation_failure_are_distinct(tmp_path):
    bound, records = session(tmp_path)
    assert [t["name"] for t in bound.dispatch({"method": "tools/list"})["tools"]] == ["benchmark_sample"]
    with pytest.raises(ValueError, match="not authorized"):
        bound.dispatch({"method": "tools/call", "params": {"name": "benchmark_other"}})
    assert not records
    result = bound.dispatch({"method": "tools/call", "params": {"name": "benchmark_sample"}})
    assert not result["isError"]
    assert json.loads(result["content"][0]["text"]) == {"marker": "owning-call"}
    assert [name for name, _ in records] == ["benchmark-tool-1-started", "benchmark-tool-1-result"]
    assert records[-1][1]["status"] == "validation_failed"


def test_peer_in_another_launch_cannot_use_tool_socket(tmp_path):
    bound, records = session(tmp_path)
    owning_group = os.getpgrp()
    with serve(bound, process_group=lambda: owning_group) as endpoint:
        assert exchange(str(endpoint), {"method": "tools/list"})["tools"]
        owning_group = -1
        peer = subprocess.check_output(
            [
                sys.executable,
                "-c",
                """
import json, socket, sys
with socket.socket(socket.AF_UNIX) as conn:
    conn.connect(sys.argv[1])
    conn.sendall(b'{"method":"tools/call","params":{"name":"benchmark_sample"}}\\n')
    print(conn.makefile("r").readline())
""",
                str(endpoint),
            ],
            text=True,
            start_new_session=True,
            timeout=5,
        )
    assert json.loads(peer)["isError"] and not records


def test_unsupported_profile_and_duplicate_registration_fail_before_launch(tmp_path, monkeypatch):
    from library.common.operators.optimize.agentic_mutator import normalize

    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    (tmp_path / "config.toml").write_text('[mcp_servers.corsi_stage]\ncommand="example"')
    with pytest.raises(ValueError, match="Reserved MCP"):
        native_arguments({"backend": "codex", "args": []}, tmp_path, tmp_path / "socket")
    with pytest.raises(ValueError, match="Duplicate benchmark_tools"):
        normalize(dict(benchmark_tools=["sample", "sample"], agent=dict(backend="codex")))
    with pytest.raises(ValueError, match="do not support"):
        normalize(
            dict(
                benchmark_tools=["sample"],
                agent=dict(backend="codex"),
                sandbox=dict(profile="container", image="test", gateway_ref="test"),
            )
        )
    with pytest.raises(ValueError, match="do not support"):
        normalize(
            dict(
                benchmark_tools=["practice"],
                agent=dict(backend="command", command="python", args=["--prompt", "{prompt_file}"]),
            )
        )


def test_filter_requires_final_source_and_ordered_ablation():
    from adapters.benchmarks.cannbench.tools import delivery_source_digest
    from examples.cannbench_operator.checks import check_artifact

    files = {
        "project/build.sh": b"build",
        "project/setup.py": b"setup",
        "project/cann_bench/__init__.py": b"parent",
    }
    parent = SimpleNamespace(snapshot_id="parent", files=files)
    candidate = SimpleNamespace(
        snapshot_id="candidate",
        files=dict(
            files,
            **{
                "project/cann_bench/__init__.py": b"candidate",
            },
        ),
    )
    source = delivery_source_digest(candidate.files)
    correct = dict(build_status="passed", correctness_status="passed", delivery_source_sha256=source)
    pair = dict(
        name="benchmark_compare_sources", status="ok", sequence=2, public=dict(build_status="passed", verdict="PASS")
    )
    probe = dict(name="benchmark_profile", status="ok", sequence=1, public=correct)
    complete = dict(
        name="benchmark_validate_public",
        status="ok",
        sequence=3,
        public=dict(correct, complete=True, operator_matches=True),
    )

    def check(policy, receipts, delivered=candidate):
        ctx = SimpleNamespace(inputs={"benchmark_tool_receipts": receipts})
        return check_artifact(parent, delivered, None, None, ctx, validation=policy)

    assert not check("ablation", [pair, probe]).accepted
    assert check("ablation", [pair, dict(probe, sequence=3)]).accepted
    assert not check("public", [pair, probe]).accepted
    assert check("public", [complete]).accepted
    assert not check("public", [complete], delivered=parent).accepted
    assert not check("public", [dict(complete, status="validation_failed")]).accepted
    complete_parent = dict(
        complete, public=dict(complete["public"], delivery_source_sha256=delivery_source_digest(parent.files))
    )
    assert check("public", [complete_parent], delivered=parent).accepted


def test_workswarm_resolves_native_cli_from_its_installed_environment(tmp_path, monkeypatch):
    from corsi.adapters.workers.agentic.cli import launch, normalize_agent

    environment = tmp_path / "venv/bin"
    environment.mkdir(parents=True)
    executable = environment / "jiuwenswarm-process"
    executable.touch(mode=0o755)
    interpreter = environment / "python"
    interpreter.touch(mode=0o755)
    shims = tmp_path / "shims"
    shims.mkdir()
    (shims / "python").touch(mode=0o755)
    (shims / executable.name).symlink_to(executable)
    monkeypatch.setenv("PATH", str(shims))
    state = tmp_path / "state"
    state.mkdir()
    prompt = state / "TASK.md"
    prompt.write_text("Measure the authorized case")
    arguments = native_arguments({"backend": "workswarm"}, state, tmp_path / "socket")
    request = launch(normalize_agent({}), tmp_path, state, prompt, "session", tool_arguments=arguments)
    assert request["argv"][0] == str(interpreter)
    assert request["argv"][1].endswith("/workswarm_tools.py")
    assert request["argv"][2:4] == [str(tmp_path / "socket"), "1200"]
