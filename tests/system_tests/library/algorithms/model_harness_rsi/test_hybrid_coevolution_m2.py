from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import yaml

from corsi.adapters.targets.harness.hybrid_jev import HybridJevAgentTarget
from corsi.contracts.model_rsi import ModelRef
from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import load_recipe
from corsi.substrate.evaluation.evaluator import Task
from corsi.substrate.storage.blob_store import BlobStore
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from corsi.views.records import artifact
from examples.jev_model_rsi.hybrid_support import hybrid_liteagent_llm_server
from examples.jev_model_rsi.prepare_hybrid import prepare_example, prepare_seed


def _broker_options(stack, tmp_path, monkeypatch, image, llm_cfg):
    if not image:
        return {}
    from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
    from tests.support.container_resources import address
    from tests.support.sandbox_broker import SECRET, service

    upstream = address(llm_cfg)
    broker = ExperimentBroker(
        tmp_path / "broker",
        SECRET,
        {
            llm_cfg["model_name"]: dict(llm=upstream, max_calls=10, timeout=10),
        },
        [image],
    )
    monkeypatch.setenv("CORSI_BROKER_JEV_HOST", urlsplit(upstream["base_url"]).hostname)
    monkeypatch.setenv("CORSI_BROKER_URL", stack.enter_context(service(broker)))
    secret = tmp_path / "auth"
    secret.write_text(SECRET)
    monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
    return dict(
        container_image=image,
        model_only_network=True,
        trusted_model_gateway=True,
        reasoning_effort="high",
        jev_bind_host="0.0.0.0",
    )


@pytest.mark.parametrize("transport", ["host", "broker"])
def test_hybrid_jev_agent_target_mounts_live_jev_endpoint_into_liteagent(
    tmp_path: Path,
    monkeypatch,
    transport,
):
    image = os.environ.get("CORSI_TASK_IMAGE") if transport == "broker" else None
    if transport == "broker" and not image:
        pytest.skip("Requires a current LiteAgent Broker Task image")
    ws, blob_dir = prepare_seed(tmp_path)
    seed_ref_bytes = (ws / "model" / "checkpoint_ref.json").read_bytes()
    # Create a JEV checkpoint biased toward index 1 (continue) so before_final triggers a second turn!
    blob_store = BlobStore(blob_dir)
    cont_dir = tmp_path / "cont_weights"
    cont_dir.mkdir()
    (cont_dir / "weights.json").write_text(
        json.dumps(
            dict(
                schema_version=1,
                engine="portable_jev",
                feature_dim=512,
                w=[0.0] * 512,
                option_bias=[-2.5, 2.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            )
        ),
        encoding="utf-8",
    )
    cont_sha, cont_bytes = blob_store.put_directory(cont_dir)
    cont_ref = ModelRef(
        model_id="qwen3.5-4b-jev-continue",
        base_model="Qwen/Qwen3.5-4B",
        format="portable_json_weights",
        blob_sha256=cont_sha,
        blob_size_bytes=cont_bytes,
        lineage_op="sft",
    )
    (ws / "model" / "checkpoint_ref.json").write_bytes(cont_ref.to_bytes())
    # Ensure prompt has VERIFY_ENTITIES so turn 2 returns verified gold
    sys_md = (ws / "prompts" / "system.md").read_text(encoding="utf-8")
    (ws / "prompts" / "system.md").write_text(sys_md + "\nVERIFY_ENTITIES\n", encoding="utf-8")

    run_dir = tmp_path / "run_store"
    store = SnapshotStore(run_dir, FileRules(lambda _: True, "all"), create=True)
    paths = sorted(p.relative_to(ws).as_posix() for p in ws.rglob("*") if p.is_file())
    snap = store.capture(ws, paths)

    (ws / "model" / "checkpoint_ref.json").write_bytes(seed_ref_bytes)
    seed = store.capture(ws, paths)
    answers = {"MultiHop-Q1": "Paris"}
    with ExitStack() as stack:
        llm_cfg, reqs = stack.enter_context(
            hybrid_liteagent_llm_server(
                answer_map=answers,
                host="0.0.0.0" if image else "127.0.0.1",
            )
        )
        container_options = _broker_options(stack, tmp_path, monkeypatch, image, llm_cfg)
        monkeypatch.setenv("TEST_HYBRID_API_KEY", llm_cfg["api_key"])
        monkeypatch.setenv("TEST_HYBRID_BASE_URL", llm_cfg["base_url"])
        monkeypatch.setenv("TEST_HYBRID_MODEL", llm_cfg["model_name"])

        target = HybridJevAgentTarget(
            run_dir,
            "run-hybrid-direct",
            dict(
                backend="liteagent",
                api_key_env="TEST_HYBRID_API_KEY",
                base_url_env="TEST_HYBRID_BASE_URL",
                model_env="TEST_HYBRID_MODEL",
                provider="openai",
                max_tokens=128,
                max_turns=4,
                timeout=20,
                failure_policy="score",
                jev_backend="portable_jev",
                blob_store_dir=str(blob_dir),
                **container_options,
            ),
        )
        task = Task("t-mh-1", "cid-mh-1", "val", {"prompt": "MultiHop-Q1: Who owns Acme?"})
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(target.execute, snap.snapshot_id, task, timeout=20.0)
            second = pool.submit(target.execute, seed.snapshot_id, task, timeout=20.0)
            facts, seed_facts = first.result(), second.result()
        assert facts["status"] == "completed", facts["output"].get("error")
        assert seed_facts["status"] == "completed", seed_facts["output"].get("error")
        assert seed_facts["output"]["answer"] == "<answer>unverified_draft_guess</answer>"
        for result, expected in ((facts, cont_ref), (seed_facts, ModelRef.from_bytes(seed_ref_bytes))):
            assert {
                row["record"]["model_id"]
                for row in result["output"]["trace"]
                if row.get("record", {}).get("kind") == "jev_gate_decision"
            } == {expected.model_id}
        if image:
            from tests.support.container_resources import assert_owned_removed

            assert_owned_removed(facts["output"]["trace"])
            assert_owned_removed(seed_facts["output"]["trace"])

        assert facts["output"]["answer"] == "<answer>Paris</answer>"
        assert facts["output"]["jev_telemetry"]["gate_calls"] >= 1
        assert facts["output"]["jev_telemetry"]["interface_valid"] == 1.0
        # LiteAgent executed >1 LLM turns because jev_gate triggered continue on turn 1!
        assert len(reqs) >= 2
        assert any(
            "System-1 verification gate" in str(m.get("content", "")) for request in reqs for m in request["messages"]
        )


# The three-stage host run and final audit exceed the CI default on two CPUs.
@pytest.mark.parametrize(
    "transport",
    [pytest.param("host", marks=pytest.mark.timeout(210)), "broker"],
)
def test_full_offline_hybrid_coevolution_sequence_h_to_m_to_h_on_searchqa_tasks(
    tmp_path: Path,
    monkeypatch,
    request,
    transport,
):
    image = os.environ.get("CORSI_TASK_IMAGE") if transport == "broker" else None
    if transport == "broker" and not image:
        pytest.skip("Requires a current LiteAgent Broker Task image")
    container_options = (
        dict(
            container_image=image,
            model_only_network=True,
            trusted_model_gateway=True,
            reasoning_effort="high",
            jev_bind_host="0.0.0.0",
        )
        if image
        else {}
    )
    recipe_path, answers = prepare_example(tmp_path, container_options=container_options)
    if transport == "host":
        request.getfixturevalue("local_component_checks")
        recipe = yaml.safe_load(recipe_path.read_text(encoding="utf-8"))
        train = Path(recipe["evaluation"]["benchmark"]["config"]["train"])
        rows = train.read_text(encoding="utf-8").splitlines()
        # The three stages need a single-hop trace and a multi-hop trace.
        train.write_text(
            "".join(f"{row}\n" for row in rows if json.loads(row)["task_id"] in {"train-0", "train-1"}),
            encoding="utf-8",
        )
    with ExitStack() as stack:
        llm_cfg, _reqs = stack.enter_context(
            hybrid_liteagent_llm_server(
                answer_map=answers,
                host="0.0.0.0" if image else "127.0.0.1",
            )
        )
        _broker_options(stack, tmp_path, monkeypatch, image, llm_cfg)
        monkeypatch.setenv("CORSI_EXAMPLE_API_KEY", llm_cfg["api_key"])
        monkeypatch.setenv("CORSI_EXAMPLE_BASE_URL", llm_cfg["base_url"])
        monkeypatch.setenv("CORSI_EXAMPLE_MODEL", llm_cfg["model_name"])

        resolved = load_recipe(recipe_path, validation_timeout=20)
        run_dir = tmp_path / "run_hybrid_m2"
        with create_run(resolved, run_dir=run_dir) as prepared:
            result = prepared.run()
            assert len(result["versions"]) == 3  # root (0.0) -> H1 (0.5) -> M1 (1.0)!
            terminals = prepared._kernel.archive.query(kind="attempt_finished")
            outcomes = {row["event"]["attempt_id"]: row["event"]["status"] for row in terminals}
            parent_evaluations = [row["event"]["evaluation_refs"][0]["evaluation_id"] for row in terminals]
            assert parent_evaluations == [
                "baseline",
                *(f"{attempt}:candidate-val" for attempt in list(outcomes)[:2]),
            ]
            evaluated = prepared._kernel.archive.query(kind="evaluation_recorded", purpose="val")
            assert {row["event"]["evaluation_id"] for row in evaluated} == {
                "baseline",
                *(f"{attempt}:candidate-val" for attempt in outcomes),
            }
            assert list(outcomes.values()) == ["promoted", "promoted", "rejected_gate"]
            assert list(outcomes)[-1].endswith("-stage_harness_final")
            final_id = result["selected_version"]
            audit = prepared.audit(final_id)
            assert audit["complete"] is True
            assert audit["metrics"]["correct"] == pytest.approx(1.0)
            # Confirm TraceToJevDatasetBridge artifact was recorded during stage_model!
            bridge_rec = prepared._kernel.archive.get("attempt-1-c0-stage_model:optimize:artifacts:0")
            assert bridge_rec is not None
            bridge_ref = next(
                ref
                for ref in bridge_rec["event"]["artifacts"]
                if Path(ref["path"]).name == "optimize-trace-bridge.json"
            )
            bridge = artifact(run_dir, bridge_ref)
            assert bridge["fresh_selected"] > 0
