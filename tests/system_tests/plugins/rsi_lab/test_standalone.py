# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real HTTP and subprocess checks across standalone and packaged plugin boundaries."""

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import pytest

from apps.rsi_lab.agent_client import AgentClient
from apps.rsi_lab.agent_service import Tasks
from apps.rsi_lab.agent_service import make_server as make_agent
from apps.rsi_lab.server import load_api, make_server
from tests.support.paths import PROJECT
from tests.support.rsi_lab import PLUGIN, RecordBuilder, load

pytestmark = pytest.mark.replay_e2e


@contextmanager
def serving(server):
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def request(url, body=None, headers=None):
    req = Request(
        url,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        response = build_opener(ProxyHandler({})).open(req, timeout=10)
    except HTTPError as error:
        response = error
    with response:
        data = response.read()
        return response.status, json.loads(data) if "application/json" in response.headers.get(
            "Content-Type", ""
        ) else data


@pytest.fixture
def root(tmp_path):
    for part in ("src/corsi", "library", "examples"):
        (tmp_path / part).mkdir(parents=True)
    return tmp_path


def test_http_reads_existing_plugin_records_without_conversion(root, monkeypatch):
    server = make_server(root, 0)
    core = server.api.load_core()
    monkeypatch.setattr(core, "_container_index", lambda _root: {})
    monkeypatch.setattr(core, "_docker_bin", lambda: None)
    run = RecordBuilder(root / "local_runs/old-plugin/run")
    run.fact("attempt_started", attempt_id="attempt-1")
    run.call("completed", terminal=True)
    run.call("interrupted")
    run.runtime("run:finished", dict(status="completed", reason="attempt_limit"))
    shutil.copytree(run.directory.parent, root / "local_runs/second-plugin")
    jobs = core.lab_state_dir(root) / "jobs.json"
    original_jobs = {"jobs": {"old-plugin": {"status": "stopped", "experiment": "removed-template.yaml"}}}
    jobs.write_text(json.dumps(original_jobs), encoding="utf-8")
    archive_before = (run.directory / "archive.jsonl").read_bytes()
    # Both entry points load the same shared core, not a reimplementation.
    legacy = load("legacy_parity", PLUGIN / "tools/rsi_lab_api.py")
    assert legacy.load_core() is core
    with serving(server) as base:
        for path, query in (
            ("/api/runs", {}),
            ("/api/run", {"name": "old-plugin"}),
            ("/api/events", {"name": "old-plugin"}),
            ("/api/jobs", {}),
            ("/api/compare", {"names": "old-plugin,second-plugin"}),
        ):
            from urllib.parse import urlencode

            expected = legacy.dispatch("GET", path, query, default_root=str(root))
            status, actual = request(base + path + "?" + urlencode(query))
            assert status == 200 and actual["success"], actual
            # Refresh time is an observation of each request, not archived data.
            for payload in (actual, expected):
                if isinstance(payload.get("sync"), dict):
                    payload["sync"].pop("refreshed_at", None)
            assert actual == expected
        status, detail = request(base + "/api/run?name=old-plugin")
        assert {row["call_id"] for row in detail["calls"]} == {"completed", "interrupted"}
        assert detail["execution"]["status"] == "stopped"
        assert request(base + "/")[1] == (PROJECT / "apps/rsi_lab/frontend/index.html").read_bytes()
        assert b"native fetch" in request(base + "/host-bridge.js")[1]
        for game in ("tank", "kitchen", "tetris", "werewolf"):
            assert request(base + f"/games/{game}.html")[0] == 200
        assert request(base + "/games/player.js")[0] == 200
        assert request(base + "/api/meta")[1]["capabilities"]["assistant"] is False
    assert json.loads(jobs.read_bytes()) == original_jobs
    assert (run.directory / "archive.jsonl").read_bytes() == archive_before


def test_local_http_rejects_cross_origin_root_escape_and_static_escape(root):
    with serving(make_server(root, 0)) as base:
        assert request(base + "/api/meta", headers={"Origin": "https://example.org"})[0] == 403
        assert request(base + "/api/jobs", {"root": str(root.parent)})[0] == 400
        assert request(base + "/%2e%2e/server.py")[0] == 404
        assert request(base + "/api/unknown")[0] == 400


def test_workspace_owner_rejects_second_process(root):
    server = make_server(root, 0)
    try:
        code = "from apps.rsi_lab.server import make_server; import sys; make_server(sys.argv[1], 0)"
        result = subprocess.run(
            [sys.executable, "-c", code, str(root)], cwd=PROJECT, capture_output=True, text=True, timeout=15
        )
        assert result.returncode != 0 and "WorkspaceBusy" in result.stderr
    finally:
        server.server_close()


def test_legacy_completed_job_without_exit_receipt_stays_unknown_without_docker(root, monkeypatch):
    api = load_api()
    core = api.load_core()
    monkeypatch.setattr(core, "_docker_bin", lambda: None)
    result = core.execution_state(root, "old", dict(status="completed", containers={"run": "original-container"}))
    assert result["status"] == "unknown" and result["error"] == "缺少已确认的退出码"


@pytest.fixture
def fake_agent(tmp_path):
    script = tmp_path / "fake_agent.py"
    script.write_text(
        """import json, sys, time
from pathlib import Path
prompt = sys.stdin.read()
with Path("invocations.jsonl").open("a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
print(json.dumps({"type":"thread.started","thread_id":"persistent-fixture-thread"}), flush=True)
if prompt == "slow": time.sleep(30)
Path("result.json").write_text(json.dumps({"prompt":prompt}))
""",
        encoding="utf-8",
    )
    return [sys.executable, str(script)]


def job_directory(root):
    directory = root / "local_runs/.rsi_lab/experiment-assistant" / ("a" * 32)
    (directory / "workspace").mkdir(parents=True)
    (directory / "request.txt").write_text("first", encoding="utf-8")
    return directory


def test_durable_agent_deduplicates_and_resumes_after_client_and_service_restart(root, fake_agent):
    directory = job_directory(root)
    server = make_agent(root, 0, fake_agent)
    with serving(server):
        client = AgentClient(root, server.server_port)
        assert client.ready()
        assert client.launch(directory) == 0
        receipt = json.loads((directory / "agent-session.json").read_text(encoding="utf-8"))
        assert receipt["session_id"] == "persistent-fixture-thread"
        # A new client reattaches a completed request without invoking the model again.
        assert AgentClient(root, server.server_port).launch(directory) == 0
        assert len((directory / "workspace/invocations.jsonl").read_text().splitlines()) == 1
        assert request(f"http://127.0.0.1:{server.server_port}/health")[0] == 403
    server.tasks.db.close()
    restarted = make_agent(root, 0, fake_agent)
    with serving(restarted):
        client = AgentClient(root, restarted.server_port)
        assert client.launch(directory) == 0
        (directory / "request.txt").write_text("revision", encoding="utf-8")
        assert client.launch(directory, action="revise") == 0
        calls = [json.loads(line) for line in (directory / "workspace/invocations.jsonl").read_text().splitlines()]
        assert len(calls) == 2 and "resume" in calls[1] and "persistent-fixture-thread" in calls[1]
    restarted.tasks.db.close()


def test_agent_cancel_waits_for_exit_and_interrupted_tasks_are_not_replayed(root, fake_agent):
    directory = job_directory(root)
    tasks = Tasks(root, fake_agent)
    task = tasks.submit(str(directory), "run", "slow")
    deadline = time.monotonic() + 10
    while tasks.get(task["id"])["status"] == "queued" and time.monotonic() < deadline:
        time.sleep(0.02)
    tasks.cancel(task["id"])
    while tasks.get(task["id"])["code"] is None and time.monotonic() < deadline:
        time.sleep(0.02)
    assert tasks.get(task["id"])["code"] == 130
    assert task["id"] not in tasks.processes
    tasks.db.execute("UPDATE tasks SET status='running',code=NULL")
    tasks.db.commit()
    tasks.db.close()
    cold = Tasks(root, fake_agent)
    assert cold.get(task["id"])["status"] == "interrupted"
    assert cold.submit(str(directory), "run", "slow")["code"] == 1
    with pytest.raises(ValueError, match="未知"):
        cold.submit(str(directory), "revise", "new")
    cold.db.close()


def test_command_line_starts_both_services_and_agent_survives_web_exit(root, fake_agent):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        agent_port = listener.getsockname()[1]
    command = [
        sys.executable,
        "-m",
        "apps.rsi_lab.server",
        "--root",
        str(root),
        "--port",
        "0",
        "--agent-port",
        str(agent_port),
        "--agent-command",
        json.dumps(fake_agent),
    ]
    client = AgentClient(root, agent_port)
    process = subprocess.Popen(
        command,
        cwd=PROJECT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        env=dict(os.environ, PYTHONUTF8="1"),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    lines = []

    def collect():
        lines.extend(iter(process.stdout.readline, ""))

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    try:
        deadline = time.monotonic() + 20
        while not any(line.startswith("RSI Lab: http") for line in lines) and time.monotonic() < deadline:
            if process.poll() is not None:
                break
            time.sleep(0.05)
        ready = next((line for line in lines if line.startswith("RSI Lab: http")), None)
        assert ready, lines
        base = ready.split()[2]
        assert request(base + "/api/meta")[1]["capabilities"]["assistant"]
        process.terminate()
        process.wait(timeout=10)
        assert client.ready()
        directory = job_directory(root)
        assert client.launch(directory) == 0
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        if client.ready():
            client.request("/shutdown", {})
        reader.join(timeout=5)


def test_client_cancellation_matches_shared_dataset_contract(root, fake_agent):
    directory = root / "local_runs/.rsi_lab/dataset-imports" / ("b" * 32)
    (directory / "workspace").mkdir(parents=True)
    (directory / "request.txt").write_text("slow", encoding="utf-8")
    (directory / "status.json").write_text(
        json.dumps(dict(status="running", step="agent", gateway_port=0)), encoding="utf-8"
    )
    server = make_agent(root, 0, fake_agent)
    results = []
    with serving(server):
        client = AgentClient(root, server.server_port)
        thread = threading.Thread(target=lambda: results.append(client.launch(directory)), daemon=True)
        thread.start()
        deadline = time.monotonic() + 10
        while not (directory / "agent-session.json").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert (directory / "agent-session.json").exists()
        api = load_api()
        result = api._dataset_module().cancel(api.load_core(), root, directory.name, native_agent=client.launch)
        assert result["success"] and result["step"] == "cancelling"
        thread.join(timeout=10)
        assert results == [130]
    server.tasks.db.close()


def test_plugin_package_contains_shared_sources_and_installs_idempotently(tmp_path):
    deploy = load("standalone_deploy", PLUGIN / "deploy.py")
    assert deploy.install(PLUGIN, upgrade=True)["status"] == "unchanged"
    destination = tmp_path / "plugin"
    assert deploy.install(destination)["status"] == "installed"
    assert deploy.install(destination, upgrade=True)["status"] == "unchanged"
    assert (destination / "frontend/dist/app.js").read_bytes() == (
        PROJECT / "apps/rsi_lab/frontend/app.js"
    ).read_bytes()
    assert (destination / "frontend/dist/host-bridge.js").read_bytes() == (
        PLUGIN / "frontend/dist/host-bridge.js"
    ).read_bytes()
    assert (destination / "tools/rsi_lab_core.py").read_bytes() == (
        PROJECT / "apps/rsi_lab/tools/rsi_lab_core.py"
    ).read_bytes()
    assert (destination / "tools/rsi_lab_game.py").read_bytes() == (
        PROJECT / "apps/rsi_lab/tools/rsi_lab_game.py"
    ).read_bytes()
    assert (destination / "frontend/dist/games/player.js").read_bytes() == (
        PROJECT / "apps/rsi_lab/frontend/games/player.js"
    ).read_bytes()
    packaged = load("packaged_lab", destination / "tools/rsi_lab_api.py")
    assert Path(packaged.load_core().__file__).parent == destination / "tools"


def test_http_light_bootstrap_and_archive_copy_lifecycle(root, monkeypatch):
    server = make_server(root, 0)
    core = server.api.load_core()
    monkeypatch.setattr(core, "_container_index", lambda _root: {})
    monkeypatch.setattr(core, "_docker_bin", lambda: None)
    run = RecordBuilder(root / "local_runs/imports/old")
    run.fact("run_started")
    stat = (run.directory / "archive.jsonl").stat()
    (run.directory / ".rsi-lab-archive-copy.json").write_text(
        json.dumps(
            {
                "kind": "archive-copy",
                "status": "completed",
                "archive_signature": [stat.st_size, stat.st_mtime_ns],
            }
        ),
        encoding="utf-8",
    )
    with serving(server) as base:
        status, boot = request(f"{base}/api/bootstrap?root={root}&light=1")
        assert status == 200 and boot["success"] and boot["catalog_pending"]
        assert boot["platform_root"] == str(root.resolve())
        assert "settings" in boot and "agent_backends" in boot

        status, runs = request(f"{base}/api/runs")
        assert status == 200 and runs["success"]
        row = next(item for item in runs["runs"] if item["name"] == "imports/old")
        assert row["status"] == "completed" and row["execution"]["source"] == "archive_copy"

        status, detail = request(f"{base}/api/run?name=imports/old")
        assert status == 200 and detail["status"] == "completed"

        run.fact("attempt_started", attempt_id="new-attempt")
        status, refreshed = request(f"{base}/api/runs")
        assert status == 200 and refreshed["success"]
        updated = next(item for item in refreshed["runs"] if item["name"] == "imports/old")
        assert updated["status"] == "unknown"


def test_http_overview_catalog_and_lazy_call_record(root, monkeypatch):
    server = make_server(root, 0)
    core = server.api.load_core()
    monkeypatch.setattr(core, "_container_index", lambda _root: {})
    monkeypatch.setattr(core, "_docker_bin", lambda: None)
    run = RecordBuilder(root / "local_runs/old-plugin/run")
    run.fact("snapshot_recorded", snapshot=dict(snapshot_id="root-snap"))
    run.fact(
        "evaluation_recorded",
        evaluation_id="baseline",
        purpose="val",
        snapshot=dict(snapshot_id="root-snap"),
        metrics=dict(score=0.5),
        metadata=dict(complete=True),
    )
    run.runtime("call:attempt-0:optimize:identity", dict(input="large-payload-" * 50))
    run.call("attempt-0:optimize", terminal=True)
    with serving(server) as base:
        status, boot = request(f"{base}/api/bootstrap?root={root}&refresh=1")
        assert status == 200 and boot["success"] and "experiments" in boot
        status, cached_boot = request(f"{base}/api/bootstrap?root={root}")
        assert status == 200 and cached_boot["catalog_cached"] is True

        def forbidden(*_args, **_kwargs):
            pytest.fail("Overview must use light event summaries, not full detail or container copies")

        with monkeypatch.context() as overview_guard:
            overview_guard.setattr(core, "_read_archive", forbidden)
            overview_guard.setattr(core, "sync_container_run", forbidden)
            status, overview = request(f"{base}/api/overview?root={root}&limit=5")
        assert status == 200 and overview["success"] and overview["total"] == 1
        assert overview["board"][0]["name"] == "old-plugin"
        assert overview["board"][0]["score"] == 0.5

        status, detail = request(f"{base}/api/run?root={root}&name=old-plugin")
        assert status == 200 and detail["success"]
        assert "result" not in detail["calls"][0]

        status, record = request(
            f"{base}/api/call-record?root={root}&name=old-plugin&call_id=attempt-0:optimize&max_bytes=40"
        )
        assert status == 200 and record["success"] and record["has_more"]
        assert len(record["text"]) == 40 and record["next_offset"] == 40


def test_http_experiment_preview_and_validation(root, monkeypatch):
    import yaml

    from tests.support.recipe import offline_recipe

    server = make_server(root, 0)
    core = server.api.load_core()
    monkeypatch.setattr(core, "_container_index", lambda _root: {})
    monkeypatch.setattr(core, "_docker_bin", lambda: None)
    (root / "examples/demo/seed").mkdir(parents=True)
    (root / "examples/demo/seed/solver.py").write_text("def solve():\n    return 1\n", encoding="utf-8")
    (root / "examples/demo/recipe.yaml").write_text(yaml.safe_dump(offline_recipe()), encoding="utf-8")
    (root / "examples/demo/rsi-lab-artifact.yaml").write_text(
        "title: Demo\nrelative_paths: [target.source]\nruntime_image: offline:local\n",
        encoding="utf-8",
    )
    (root / "config").mkdir(parents=True)
    (root / "config/official_cases.json").write_text(
        json.dumps({"configurations": {}, "artifacts": {"demo": "examples/demo/rsi-lab-artifact.yaml"}}),
        encoding="utf-8",
    )
    with serving(server) as base:
        status, boot = request(f"{base}/api/bootstrap?root={root}")
        assert status == 200 and boot["success"]
        assert any(item["path"] == "artifact:demo" for item in boot["experiments"])

        status, preview = request(
            f"{base}/api/experiment",
            body={
                "root": str(root),
                "base": "artifact:demo",
                "name": "demo-preview",
                "optimization_object": "artifact",
                "editable_paths": ["solver.py"],
                "max_attempts": 1,
                "action": "preview-yaml",
            },
        )
        assert status == 200 and preview["preview"] and "max_attempts: 1" in preview["content"]

        status, bad = request(
            f"{base}/api/experiment",
            body={"root": str(root), "base": "artifact:../escape", "name": "bad"},
        )
        assert status >= 400 and not bad["success"]
