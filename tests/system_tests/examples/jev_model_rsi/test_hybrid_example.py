"""Run the official LiteAgent and JEV example through all three stages."""

import json
import os
from contextlib import ExitStack
from pathlib import Path

import pytest

from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import load_recipe
from examples.jev_model_rsi.prepare_hybrid import prepare_example
from tests.support.jev_hybrid import hybrid_broker_options, hybrid_liteagent_llm_server


@pytest.mark.parametrize("transport", ["host", "broker"])
def test_full_offline_hybrid_coevolution_sequence_h_to_m_to_h_on_searchqa_tasks(
    tmp_path: Path, monkeypatch, transport,
):
    image = os.environ.get("CORSI_TASK_IMAGE") if transport == "broker" else None
    if transport == "broker" and not image:
        pytest.skip("Requires a current LiteAgent Broker Task image")
    container_options = dict(
        container_image=image, model_only_network=True, trusted_model_gateway=True,
        reasoning_effort="high", jev_bind_host="0.0.0.0",
    ) if image else {}
    recipe_path = prepare_example(tmp_path, container_options=container_options)
    answers = {}
    for split in ("train", "val", "test"):
        for line in (tmp_path / "datasets" / f"{split}.jsonl").read_text().splitlines():
            row = json.loads(line)
            answers[row["prompt"]] = json.loads(row["expected"])[0]
    with ExitStack() as stack:
        llm_cfg, _reqs = stack.enter_context(hybrid_liteagent_llm_server(
            answer_map=answers, host="0.0.0.0" if image else "127.0.0.1",
        ))
        hybrid_broker_options(stack, tmp_path, monkeypatch, image, llm_cfg)
        monkeypatch.setenv("CORSI_EXAMPLE_API_KEY", llm_cfg["api_key"])
        monkeypatch.setenv("CORSI_EXAMPLE_BASE_URL", llm_cfg["base_url"])
        monkeypatch.setenv("CORSI_EXAMPLE_MODEL", llm_cfg["model_name"])

        resolved = load_recipe(recipe_path, validation_timeout=20)
        run_dir = tmp_path / "run_hybrid_m2"
        with create_run(resolved, run_dir=run_dir) as prepared:
            result = prepared.run()
            assert len(result["versions"]) == 3  # root (0.0) -> H1 (0.5) -> M1 (1.0)!
            outcomes = {
                row["event"]["attempt_id"]: row["event"]["status"]
                for row in prepared._kernel.archive.query(kind="attempt_finished")
            }
            assert list(outcomes.values()) == ["promoted", "promoted", "rejected_gate"]
            assert list(outcomes)[-1].endswith("-stage_harness_final")
            final_id = result["selected_version"]
            audit = prepared.audit(final_id)
            assert audit["complete"] is True
            assert audit["metrics"]["correct"] == pytest.approx(1.0)
            # Confirm TraceToJevDatasetBridge artifact was recorded during stage_model!
            bridge_rec = prepared._kernel.archive.get(
                "attempt-1-c0-stage_model:optimize:artifacts:0"
            )
            assert bridge_rec is not None
            artifact_names = [Path(ref["path"]).name for ref in bridge_rec["event"]["artifacts"]]
            assert "optimize-trace-bridge.json" in artifact_names
