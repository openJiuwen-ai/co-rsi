# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public C YAML and A searches through real native processes and local HTTP."""

import json
import os
import shutil
import sys
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from corsi.adapters.benchmarks.registry import BENCHMARKS
from corsi.agents.registry import HARNESSES
from corsi.run.experiment_run import execute
from corsi.run.resource_transfer import selected_resources
from tests.support.experiment_configs import configuration, write_single_config
from tests.support.miniagent_http import provider

MARKER = "REUSABLE_METHOD_RULE"


@pytest.fixture
def offline_scene(monkeypatch):
    monkeypatch.setitem(
        HARNESSES,
        "miniagent",
        replace(HARNESSES["miniagent"], target="tests.support.native_methods:LocalMethodTarget"),
    )
    from tests.support.native_methods import LocalMethodBenchmark

    for name in ("searchqa", "hotpotqa"):
        monkeypatch.setitem(BENCHMARKS, name, LocalMethodBenchmark(**vars(BENCHMARKS[name])))
    from tests.support.resource_evolution import synthetic_source_plan

    synthetic_source_plan(monkeypatch)


@pytest.mark.parametrize(
    "method,benchmark",
    [("gepa", "searchqa"), ("gepa", "hotpotqa"), ("ace", "searchqa"), ("opro", "searchqa")],
)
@pytest.mark.usefixtures("local_component_checks")
def test_public_method_modification_final_audit_transfer_and_resume(
    tmp_path, monkeypatch, offline_scene, method, benchmark
):
    monkeypatch.setitem(
        HARNESSES,
        "miniagent",
        replace(
            HARNESSES["miniagent"],
            instruction_file="prompts/alternate.md",
            resources="tests.support.native_methods:materialize_alternate",
        ),
    )
    workers = []
    requests = []

    def reply(response):
        request = requests[-1]
        text = str(request["messages"])
        if request["model"] == "worker-test":
            workers.append(text)
            assert all(
                marker not in text
                for marker in (
                    "VAL_QUESTION_",
                    "TEST_QUESTION_",
                    "GATE_QUESTION_",
                    "SEALED_QUESTION_",
                )
            )
            if "[ACE: reflect]" in text:
                output = dict(
                    reasoning="Train evidence", key_insight="Apply a reusable rule", bullet_tags=[]
                )
            elif "[ACE: curate]" in text:
                output = dict(
                    reasoning="Train evidence",
                    operations=[dict(type="ADD", section="general", content=MARKER)],
                )
            elif "[GEPA: diagnose]" in text or "[OPRO: diagnose]" in text:
                output = dict(
                    summary="Improve format selection",
                    findings=[
                        dict(
                            observation="The answer used the wrong format",
                            hypothesis="The instruction needs format guidance",
                            task_ids=[],
                            paths=["prompts/alternate.md"],
                            components=["instruction"],
                            insufficient_evidence="",
                        )
                    ],
                )
            else:
                output = dict(
                    operations=[
                        dict(
                            op="write",
                            path="prompts/alternate.md",
                            content="Follow the task format. " + MARKER,
                        )
                    ]
                )
            response["choices"][0]["message"]["content"] = json.dumps(output)
        else:
            response["choices"][0]["message"]["content"] = "42" if MARKER in text else "wrong"

    search = (
        dict(num_epochs=1, reflection_minibatch_size=2)
        if method == "gepa"
        else (
            dict(num_epochs=1, batch_size=2, max_reflection_rounds=3, eval_steps=1)
            if method == "ace"
            else dict(candidate_count=2)
        )
    )
    config = tmp_path / "method.yaml"
    config.write_text(
        yaml.safe_dump(
            configuration(
                benchmark=benchmark,
                method=method,
                mode="evolution",
                harness="miniagent",
                dataset="sampled",
                overrides=dict(
                    benchmark=dict(counts=dict(train=2, gate=1, sealed=1)),
                    evolution=dict(modules=dict(instruction=["prompts/alternate.md"])),
                    orchestrator=dict(config=search),
                    **({"loop": {"max_attempts": 1}} if method == "opro" else {}),
                    agent=dict(
                        target=dict(max_turns=1, max_tokens=256),
                        worker=dict(execution="process", container_image=None,
                                    max_tokens=4096, upstream_stream=True),
                    ),
                ),
            )
        )
    )
    if method == "gepa":
        from importlib.resources import files

        template = yaml.safe_load(files("library").joinpath("recipes/gepa.yaml").read_text())
        template["orchestrator"]["config"].update(max_metric_calls=7, reflection_minibatch_size=2)
        (tmp_path / "gepa.yaml").write_text(yaml.safe_dump(template))
        document = yaml.safe_load(config.read_text())
        document["orchestrator"].pop("config", None)
        document["recipe"] = "gepa.yaml"
        config.write_text(yaml.safe_dump(document))
    if method == "ace":
        # Use an explicit template while migrating, then remove it and move
        # the authored document to a directory containing just that YAML.
        from importlib.resources import files

        template_path = tmp_path / "ace-template.yaml"
        template_path.write_bytes(files("library").joinpath("recipes/ace.yaml").read_bytes())
        document = yaml.safe_load(config.read_text())
        document["recipe"] = template_path.name
        write_single_config(config, document)
        template_path.unlink()
        standalone = tmp_path / "standalone"
        standalone.mkdir()
        config = config.rename(standalone / config.name)
        assert list(standalone.iterdir()) == [config]
    else:
        write_single_config(config, yaml.safe_load(config.read_text()))
    root = tmp_path / "experiment"
    with provider(transform=reply) as (llm, recorded):
        requests = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(key, value)
        prepared, code = execute(root, config=config, offline=True, prepare_only=True)
        assert code == 0 and prepared["model_calls"] == 0 and not requests
        baseline_config = tmp_path / "baseline.yaml"
        write_single_config(
            baseline_config,
            configuration(
                benchmark=benchmark,
                method=method,
                mode="baseline",
                harness="miniagent",
                dataset="sampled",
                overrides=dict(
                    benchmark=dict(counts=dict(train=2, gate=1, sealed=1)),
                    agent=dict(target=dict(max_turns=1, max_tokens=256)),
                ),
            ),
        )
        baseline_root = tmp_path / "baseline"
        baseline, code = execute(
            baseline_root, config=baseline_config, offline=True, evaluate_only=True
        )
        assert code == 0 and baseline["metrics"]["correct"] == 0 and not workers
        if method == "ace":
            from corsi.kernel.assembly import PreparedRun
            from corsi.run.experiment import load_experiment
            from corsi.run.experiment_scope import query_experiment_scope
            from library.operators.optimize import ace_playbook_updater

            recipe = yaml.safe_load((root / "input/recipe.yaml").read_text())
            preview = query_experiment_scope(load_experiment(config)["config"], {})["selection"]
            updater = recipe["orchestrator"]["operators"]["optimize"]
            assert preview["operators"]["optimize"] == updater
            assert updater["name"] == "ACEPlaybookUpdater"
            assert updater["config"]["optimization_object"]["paths"] == ["prompts/alternate.md"]
            original = PreparedRun.run

            def interrupt(self):
                def stop(label):
                    if label == "call:committed" and self._kernel.journal.get(
                        "call:attempt-0-reflection-0:diagnose:terminal"
                    ):
                        raise RuntimeError("interrupt after committed reflection")

                self._kernel.checkpoint = stop
                return original(self)

            with monkeypatch.context() as patch:
                patch.setattr(PreparedRun, "run", interrupt)
                with pytest.raises(RuntimeError, match="interrupt after committed reflection"):
                    execute(root, resume=True, audit_final=True)
            counts = len(requests), len(workers)
            assert len(workers) == 1 and "[ACE: reflect]" in workers[0]
            saved = Path.read_bytes

            def changed_source(module):
                source = Path(module.__file__).resolve()

                def read(path):
                    raw = saved(path)
                    return (
                        raw + b"\n# changed during interruption\n"
                        if path.resolve() == source
                        else raw
                    )

                return read

            with monkeypatch.context() as patch:
                patch.setattr(Path, "read_bytes", changed_source(ace_playbook_updater))
                result, code = execute(root, resume=True, audit_final=True)
        else:
            result, code = execute(root, resume=True, audit_final=True)
        report = json.loads((root / "reports/report.json").read_bytes())
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1, dict(
            code=code,
            score=result.get("metrics"),
            failures=[
                row.get("terminal", {}).get("event", {}).get("reason") for row in report["attempts"]
            ],
            workers=len(workers),
        )
        assert report["selected_version"] != report["root_id"] and workers
        assert all(r["stream"] for r in requests if r["model"] == "worker-test")
        if method == "ace":
            assert sum("[ACE: reflect]" in prompt for prompt in workers) == 3
            assert sum("[ACE: curate]" in prompt for prompt in workers) == 1
            assert report["operators"]["optimize"]["name"] == "ACEPlaybookUpdater"
            optimize_requests = []
            for path in (root / "run/executions").glob("*/request.json"):
                request = json.loads(path.read_bytes())
                if request.get("method") == "optimize":
                    optimize_requests.append(request)
            assert len(optimize_requests) == 2  # tally and curate, with no tally model request
            assert {req["operator"]["name"] for req in optimize_requests} == {"ACEPlaybookUpdater"}
            curate = next(
                row for row in report["attempts"] if row["attempt_id"] == "attempt-0-curate"
            )
            terminal = curate["terminal"]["event"]
            assert terminal["parent"]["snapshot_id"] == report["root_id"]
            assert terminal["candidate"]["snapshot_id"] == report["selected_version"]
            optimized = next(
                row["event"]
                for row in curate["records"]
                if row["event"]["kind"] == "stage_result"
                and row["event"].get("stage") == "optimize"
            )
            from corsi.kernel.execution.supervisor import decode

            records = [
                json.loads((root / "run" / ref["path"]).read_text())
                for ref in optimized["artifacts"]
            ]
            (change,) = decode(
                next(decode(row["value"])["diff"] for row in records if "value" in row)
            )
            assert change.path == "prompts/alternate.md" and change.kind == "modified"
            retries = [
                r
                for r in requests
                if r["model"] == "target-test"
                and "REFLECTION FROM THE PREVIOUS ATTEMPT:" in str(r["messages"])
            ]
            assert len(retries) == 4
            trains = [e for e in report["evaluations"] if e["split"] == "train"]
            assert len(trains) == 3 and all(
                e["complete"] and e["valid"] == e["planned"] == 2 for e in trains
            )
        if method == "gepa":
            trains = [e for e in report["evaluations"] if e["split"] == "train"]
            assert len(trains) == 3
            assert len([e for e in trains if ":probe:" in e["evaluation_id"]]) == 1
            assert sum("[GEPA: diagnose]" in prompt for prompt in workers) == 1
            assert sum("[GEPA: optimize]" in prompt for prompt in workers) == 1
            assert report["attempts"][0]["terminal"]["event"]["status"] == "admitted"
            assert report["attempts"][1]["terminal"]["event"]["reason"] == "perfect_minibatch"
            assert report["reason"] == "metric_budget"
            assert sum(e["planned"] for e in report["evaluations"] if e["split"] != "test") == 8
            recipe = yaml.safe_load((root / "input/recipe.yaml").read_text())
            assert recipe["orchestrator"]["config"]["max_metric_calls"] == 7
        assert len([e for e in report["evaluations"] if e["split"] == "test"]) == 1
        before = len(requests)
        restored, code = execute(root, resume=True, audit_final=True)
        assert code == 0 and restored["metrics"] == result["metrics"] and len(requests) == before
        provenance, files, _ = selected_resources(root / "run", ["prompt"])
        assert provenance["selected_version"] == report["selected_version"]
        assert MARKER.encode() in files["prompts/alternate.md"].content
        assert not (root / "input/source/prompts/system.md").exists()
        assert method.upper() in (root / "README.md").read_text()
        if method == "opro":
            assert any("[OPRO: diagnose]" in prompt for prompt in workers)
            assert sum("[OPRO: optimize]" in prompt for prompt in workers) == 2
            assert any(e["split"] == "train" for e in report["evaluations"])
        from tools.verify_experiment_pair import verify

        assert verify(baseline_root, root, require_complete=True)["passed"]
        if method == "gepa":
            transfer = tmp_path / "transfer.yaml"
            transfer_config = yaml.safe_load(config.read_text())
            transfer_config.update(
                mode="transfer",
                training=None,
                transfer_from=str(root / "run"),
                transfer_resources=["prompt"],
                transfer_method="ace",
            )
            transfer_config["loop"]["max_attempts"] = 0
            transfer_config["orchestrator"] = dict(use="evaluation", config={}, operators={})
            transfer.write_text(yaml.safe_dump(transfer_config))
            with pytest.raises(ValueError, match="Transfer source method differs"):
                execute(
                    tmp_path / "mismatched-transfer",
                    config=transfer,
                    offline=True,
                    evaluate_only=True,
                )
            transfer_config["transfer_method"] = "gepa"
            transfer.write_text(yaml.safe_dump(transfer_config))
            worker_count = len(workers)
            migrated, code = execute(
                tmp_path / "transfer", config=transfer, offline=True, evaluate_only=True
            )
            assert (
                code == 0 and migrated["metrics"]["correct"] == 1 and len(workers) == worker_count
            )
            migrated_report = json.loads((tmp_path / "transfer/reports/report.json").read_bytes())
            assert migrated_report["attempts"] == []
            assert [e["split"] for e in migrated_report["evaluations"]] == ["test"]
            recorded_transfer = json.loads(
                (tmp_path / "transfer/input/transfer-provenance.json").read_bytes()
            )
            assert recorded_transfer["source_method"] == "gepa"
            if benchmark == "searchqa":
                from tests.support.experiment_configs import entry

                composed = entry(
                    benchmark=benchmark, method="gepa", mode="transfer", dataset="sampled"
                )
                composed["transfer_from"] = str(root / "run")
                composed["transfer_resources"] = ["prompt"]
                composed["overrides"] = dict(
                    benchmark=dict(counts=dict(train=2, val=1, test=1)),
                    agent=dict(target=dict(max_turns=1, max_tokens=256)),
                )
                selected = tmp_path / "composed-transfer.yaml"
                write_single_config(selected, composed)
                output = tmp_path / "composed-transfer"
                result, code = execute(output, config=selected, offline=True, evaluate_only=True)
                assert (
                    code == 0 and result["metrics"]["correct"] == 1 and len(workers) == worker_count
                )
                report = json.loads((output / "reports/report.json").read_text())
                assert report["reason"] == "evaluation_only" and report["attempts"] == []
                assert report["operators"] == {} and [
                    row["split"] for row in report["evaluations"]
                ] == ["test"]
                frozen = yaml.safe_load((output / "input/recipe.yaml").read_text())
                assert frozen["worker"] is None


@pytest.mark.parametrize("profile", ["process", "container"])
def test_ahe_external_editor_manifest_resource_guard_final_and_resume(
    tmp_path, monkeypatch, offline_scene, profile
):
    log = tmp_path / "editor-calls.jsonl"
    script = """import json,sys
from pathlib import Path
workspace,prompt,log=map(Path,sys.argv[1:])
text=prompt.read_text()
assert all(marker not in text for marker in ('VAL_QUESTION_', 'TEST_QUESTION_', 'GATE_QUESTION_', 'SEALED_QUESTION_'))
with log.open('a') as stream: stream.write('edited\\n')
(workspace/'prompts/system.md').write_text('Use a reusable strategy. REUSABLE_METHOD_RULE')
print('<MANIFEST>'+json.dumps(dict(failure_evidence=['train-0'],root_cause='instruction unclear',
 targeted_fix='reusable correction',changes=[dict(path='prompts/system.md',fix_tasks=['train-0'],risk_tasks=[])]))+'</MANIFEST>')
"""
    image = os.environ.get("CORSI_SANDBOX_TEST_IMAGE")
    if profile == "container" and not image:
        pytest.skip("Select a local image containing the container Python")
    command = "/opt/corsi-env/bin/python" if profile == "container" else sys.executable
    log_path = "{state_dir}/fixture-calls" if profile == "container" else str(log)
    config = tmp_path / "method.yaml"
    write_single_config(
        config,
        configuration(
            benchmark="searchqa",
            method="component",
            mode="evolution",
            harness="miniagent",
            dataset="sampled",
            overrides=dict(
                benchmark=dict(counts=dict(train=1, gate=1, sealed=1)),
                training=None,
                loop=dict(max_attempts=1),
                agent=dict(target=dict(max_turns=1, max_tokens=256)),
                evolution=dict(
                    strategy="ahe",
                    editable_components=["prompt"],
                    readonly_components=[],
                    modules=dict(instruction=["prompts/system.md"]),
                ),
                orchestrator=dict(config=dict(max_steps=1, use_debugger=False), operators=dict(optimize=dict(
                    use="ahe_agentic_mutator",
                    config=dict(timeout=40, agent=dict(
                        backend="command",
                        command=command,
                        args=["-c", script, "{workspace}", "{prompt_file}", log_path],
                    )),
                ))),
            ),
        ),
    )
    requests = []

    def reply(response):
        response["choices"][0]["message"]["content"] = (
            "42" if MARKER in str(requests[-1]["messages"]) else "wrong"
        )

    root = tmp_path / "experiment"
    with ExitStack() as stack:
        llm, recorded = stack.enter_context(provider(transform=reply))
        requests = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(key, value)
        if profile == "container":
            from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
            from tests.support.sandbox_broker import SECRET, service

            assert shutil.which(command) is None
            with pytest.raises(ValueError, match="external Agent executable unavailable"):
                execute(tmp_path / "process", config=config, offline=True, audit_final=True)
            assert not requests
            assert not (tmp_path / "process/run/archive.jsonl").exists()
            document = yaml.safe_load(config.read_bytes())
            document["orchestrator"]["operators"]["optimize"]["config"]["sandbox"] = dict(
                profile="container", image=image, gateway_ref="container-editor"
            )
            config.write_text(yaml.safe_dump(document))
            broker = ExperimentBroker(
                tmp_path / "broker", SECRET,
                {"container-editor": dict(
                    llm=dict(llm, model_name="container-editor"), max_calls=1, timeout=5,
                )},
                [image],
            )
            auth = tmp_path / "broker-auth"
            auth.write_text(SECRET)
            monkeypatch.setenv("CORSI_BROKER_URL", stack.enter_context(service(broker)))
            monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(auth))

        result, code = execute(root, config=config, offline=True, audit_final=True)
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1
        assert (
            result["usage"]["incomplete_usage"] > 0 and result["usage"]["unknown_call_counts"] > 0
        )
        if profile == "container":
            receipts = list((root / "run").glob("executions/*/artifacts/agentic-sandbox.json"))
            assert len(receipts) == 1
            receipt = json.loads(receipts[0].read_bytes())
            assert receipt["execution_id"].endswith(":edit")
            assert receipt["cleanup_confirmed"] and receipt["result"]["exit_code"] == 0
        else:
            assert log.read_text().splitlines() == ["edited"]
        prepared = yaml.safe_load((root / "input/recipe.yaml").read_bytes())
        optimize = prepared["orchestrator"]["operators"]["optimize"]
        assert optimize["config"]["timeout"] == 40
        assert optimize["config"]["agent"]["command"] == command
        assert "命令编辑器：command" in (root / "README.md").read_text()
        count = len(requests)
        execute(root, resume=True, audit_final=True)
        assert len(requests) == count
        if profile == "container":
            assert list((root / "run").glob("executions/*/artifacts/agentic-sandbox.json")) == receipts
        else:
            assert log.read_text().splitlines() == ["edited"]
            assert "用量记录不完整" in (root / "README.md").read_text()


def test_ahe_missing_dependency_is_reported_before_model_calls(
    tmp_path, monkeypatch, offline_scene
):
    config = tmp_path / "method.yaml"
    write_single_config(
        config,
        configuration(
            benchmark="searchqa",
            method="component",
            mode="evolution",
            harness="miniagent",
            dataset="sampled",
            overrides=dict(
                benchmark=dict(counts=dict(train=1, gate=1, sealed=1)),
                training=None,
                loop=dict(max_attempts=None),
                evolution=dict(
                    strategy="ahe",
                    editable_components=["prompt"],
                    readonly_components=[],
                    modules=dict(instruction=["prompts/system.md"]),
                ),
                orchestrator=dict(operators=dict(optimize=dict(
                    use="ahe_agentic_mutator",
                    config=dict(
                        timeout=40,
                        agent=dict(
                            backend="command",
                            command="corsi-nonexistent-agent-for-test",
                            args=["{prompt_file}"],
                        ),
                    ),
                ))),
            ),
        ),
    )
    root = tmp_path / "experiment"
    with provider() as (llm, requests):
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(key, value)
        with pytest.raises(ValueError, match="external Agent executable unavailable"):
            execute(root, config=config, offline=True, audit_final=True)
        assert not requests and not (root / "run/archive.jsonl").exists()
        assert json.loads((root / "logs/last-command.json").read_bytes())["outcome"] == "failed"
        assert "本次执行失败" in (root / "README.md").read_text()


@pytest.mark.parametrize("resource", ["prompt_skill", "new_rail"])
def test_builtin_ahe_edits_two_resources_with_metered_tool_calls_and_resume(
    tmp_path, monkeypatch, offline_scene, resource
):
    workers = []
    requests = []
    if resource == "prompt_skill":
        edits = {
            "prompts/system.md": "Reusable guidance " + MARKER,
            "skills/main/SKILL.md": "---\nname: main\ndescription: Reusable guidance\n---\n" + MARKER,
        }
        categories = ["prompt", "skill"]
    else:
        edits = {
            "rails/learned.py": (
                "from openjiuwen.core.single_agent.rail.base import AgentRail\n"
                "class Rail(AgentRail):\n"
                "    async def before_model_call(self, ctx):\n"
                f"        ctx.inputs.messages.append({{'role': 'user', 'content': {MARKER!r}}})\n"
            ),
            "agent.yaml": yaml.safe_dump(
                dict(
                    prompts=dict(system="prompts/system.md"),
                    tools=["shell"],
                    skills=["main"],
                    rails=["learned"],
                    sub_agents=[],
                )
            ),
        }
        categories = ["code", "config"]
    manifest = dict(
        failure_evidence=["train-0"],
        root_cause="missing reusable guidance",
        targeted_fix="instruction and skill guidance",
        changes=[dict(path=p, fix_tasks=["train-0"], risk_tasks=[]) for p in edits],
    )

    def reply(response):
        request = requests[-1]
        text = str(request["messages"])
        choice = response["choices"][0]
        if request["model"] == "worker-test":
            workers.append(request)
            assert all(
                marker not in text
                for marker in (
                    "VAL_QUESTION_",
                    "TEST_QUESTION_",
                    "GATE_QUESTION_",
                    "SEALED_QUESTION_",
                )
            )
            assert "worker-test" == request["model"]
            if not any(m["role"] == "tool" for m in request["messages"]):
                choice["message"] = dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="write-" + str(i),
                            type="function",
                            function=dict(
                                name="write_file",
                                arguments=json.dumps(dict(path=p, content=content)),
                            ),
                        )
                        for i, (p, content) in enumerate(edits.items())
                    ],
                )
                choice["finish_reason"] = "tool_calls"
            else:
                choice["message"]["content"] = "<MANIFEST>" + json.dumps(manifest) + "</MANIFEST>"
        else:
            choice["message"]["content"] = "42" if MARKER in text else "wrong"

    config = tmp_path / "builtin-ahe.yaml"
    config.write_text(
        yaml.safe_dump(
            configuration(
                benchmark="searchqa",
                method="ahe",
                mode="evolution",
                harness="miniagent",
                dataset="sampled",
                overrides=dict(
                    benchmark=dict(counts=dict(train=1, gate=1, sealed=1)),
                    agent=dict(
                        target=dict(max_turns=1, max_tokens=256),
                        worker=dict(
                            execution="process",
                            container_image=None,
                            max_turns=1,
                            max_tokens=4096,
                            upstream_stream=True,
                            **(
                                dict(edit_max_turns=4, edit_timeout=80)
                                if resource == "new_rail"
                                else {}
                            ),
                        ),
                    ),
                    loop=dict(max_attempts=1),
                    orchestrator=dict(config=dict(max_steps=1, use_debugger=False)),
                ),
            )
        )
    )
    if resource == "prompt_skill":
        document = yaml.safe_load(config.read_text())
        document["orchestrator"]["operators"] = {"filter": {"use": "syntax_check"}}
        config.write_text(yaml.safe_dump(document))
    root = tmp_path / "builtin-ahe"
    write_single_config(config, yaml.safe_load(config.read_text()))
    with provider(transform=reply) as (llm, recorded):
        requests = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(key, value)
        result, code = execute(root, config=config, offline=True, audit_final=True)
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1
        assert len(workers) == 2
        recipe = yaml.safe_load((root / "input/recipe.yaml").read_bytes())
        worker = recipe["worker"]["client"]["config"]
        assert worker["backend"] == "miniagent"
        assert worker["max_turns"] == 1
        assert (worker["edit_max_turns"], worker["edit_timeout"]) == (
            (4, 80) if resource == "new_rail" else (30, 1200)
        )
        # The regular AHE controller stops at its target score.
        # This records two Train grades, one Test grade and two editor turns.
        assert result["usage"]["incomplete_usage"] == result["usage"]["unmetered"] == 3
        assert result["usage"]["known_calls"] == len(requests) == 5
        assert result["usage"]["unknown_call_counts"] == 3
        report = json.loads((root / "reports/report.json").read_bytes())
        assert report["operators"]["filter"]["name"] == (
            "SyntaxCheck" if resource == "prompt_skill" else "HarnessGuard"
        )
        assert report["fixed_operator_stages"] == ["gate"]
        _, files, _ = selected_resources(root / "run", categories)
        for path, content in edits.items():
            assert files[path].content == content.encode()
        groups = json.loads((root / "reports/evolution.json").read_text())["cost_groups"]
        assert groups["worker_optimize"]["known_calls"] == 2
        assert sum(g["known_calls"] for g in groups.values()) == report["usage"]["known_calls"]
        assert not list((root / "run").rglob("artifacts/agentic-usage.json"))
        count = len(requests)
        restored, code = execute(root, resume=True, audit_final=True)
        assert code == 0 and restored["metrics"] == result["metrics"] and len(requests) == count
        if resource == "new_rail":
            frozen = json.loads((root / "reports/experiment.json").read_bytes())["experiment"][
                "config"
            ]
            frozen.update(
                mode="transfer", transfer_from=str(root / "run"), transfer_resources=categories
            )
            frozen["orchestrator"] = dict(use="evaluation", config={}, operators={})
            frozen["loop"]["max_attempts"] = 0
            path = tmp_path / "rail-transfer.yaml"
            write_single_config(path, frozen)
            transferred = tmp_path / "rail-transfer"
            measured, code = execute(transferred, config=path, offline=True, evaluate_only=True)
            assert code == 0 and measured["metrics"]["correct"] == 1
            assert len(workers) == 2
            assert (transferred / "input/source/rails/learned.py").read_bytes() == edits[
                "rails/learned.py"
            ].encode()


@pytest.mark.parametrize("method", ["gepa", "ace", "ahe", "opro"])
def test_zero_attempt_method_runs_only_frozen_test(tmp_path, monkeypatch, offline_scene, method):
    document = configuration(
        method=method,
        mode="evolution",
        dataset="sampled",
        overrides={
            "benchmark": {"counts": {"train": 1, "val": 1, "test": 1}},
            "loop": {"max_attempts": 0},
        },
    )
    # The selected evaluation mode never loads an unused Worker.
    document["agent"]["worker"] = {"backend": "absent-worker"}
    document["recipe"] = (
        "absent-method.yaml"  # The legacy converter discards this unused reference.
    )
    path = tmp_path / "evaluation.yaml"
    write_single_config(path, document)
    root = tmp_path / "evaluation"
    with provider() as (llm, calls):
        for key, value in {
            "OPENAI_API_KEY": llm["api_key"],
            "OPENAI_BASE_URL": llm["base_url"],
            "MODEL_NAME": "target-test",
            "WORKER_MODEL_NAME": "worker-test",
        }.items():
            monkeypatch.setenv(key, value)
        result, code = execute(root, config=path, offline=True, evaluate_only=True)
        assert code == 0 and result["final_complete"]
    report = json.loads((root / "reports/report.json").read_bytes())
    frozen = yaml.safe_load((root / "input/recipe.yaml").read_text())
    assert report["reason"] == "evaluation_only"
    assert report["attempts"] == [] and report["operators"] == {}
    assert [row["split"] for row in report["evaluations"]] == ["test"]
    assert frozen["worker"] is None and frozen["orchestrator"]["operators"] == {}
    assert [call["model"] for call in calls] == ["target-test"]
