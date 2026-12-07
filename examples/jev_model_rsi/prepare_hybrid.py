"""Prepare the wheel-installed LiteAgent and portable JEV joint evolution example."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

import yaml

from corsi.agents.liteagent import RESOURCES as LITEAGENT_RESOURCES
from corsi.agents.liteagent import materialize as materialize_liteagent
from corsi.contracts.model_rsi import ModelRef
from corsi.substrate.storage.blob_store import BlobStore

COMPONENT_MODULE = "examples.jev_model_rsi.hybrid_support"


def prepare_seed(root: Path) -> tuple[Path, Path]:
    ws = root / "workspace_seed"
    materialize_liteagent(ws, LITEAGENT_RESOURCES)

    # Enable jev_gate middleware & config
    agent_cfg = yaml.safe_load((ws / "agent.yaml").read_text(encoding="utf-8"))
    agent_cfg["rails"] = ["jev_gate"]
    (ws / "agent.yaml").write_text(yaml.safe_dump(agent_cfg, sort_keys=False), encoding="utf-8")
    (ws / "middleware" / "jev_gate_config.yaml").write_text(
        "confidence_threshold: 0.50\nmax_continues: 2\ntimeout_s: 1.0\n",
        encoding="utf-8",
    )

    # Create portable JEV seed weights initially biased toward index 0 (accept early)
    blob_dir = root / "shared_blobs"
    blob_store = BlobStore(blob_dir)
    init_dir = root / "init_jev_weights"
    init_dir.mkdir(parents=True, exist_ok=True)
    (init_dir / "weights.json").write_text(
        json.dumps(
            dict(
                schema_version=1,
                engine="portable_jev",
                feature_dim=512,
                w=[0.0] * 512,
                option_bias=[0.4, -0.4, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            )
        ),
        encoding="utf-8",
    )
    seed_sha, seed_bytes = blob_store.put_directory(init_dir)
    seed_ref = ModelRef(
        model_id="qwen3.5-4b-jev-seed",
        base_model="Qwen/Qwen3.5-4B",
        format="portable_json_weights",
        blob_sha256=seed_sha,
        blob_size_bytes=seed_bytes,
        lineage_op="seed",
    )
    (ws / "model").mkdir(parents=True, exist_ok=True)
    (ws / "recipe").mkdir(parents=True, exist_ok=True)
    (ws / "data_pool").mkdir(parents=True, exist_ok=True)

    (ws / "model" / "checkpoint_ref.json").write_bytes(seed_ref.to_bytes())
    (ws / "recipe" / "data_mixture.yaml").write_text(
        yaml.safe_dump({"weights": {"jev_before_final": 4.0, "tier1_anchor": 0.5}}),
        encoding="utf-8",
    )
    (ws / "recipe" / "synthesis_requests.yaml").write_text("requests: []\n", encoding="utf-8")
    (ws / "recipe" / "train_stage.yaml").write_text(
        yaml.safe_dump(
            dict(
                method="jev_ce_sft",
                finetune_type="full",
                learning_rate=2.0,
                global_batch_size=2,
                num_epochs=8.0,
                save_every_steps=2,
                early_stop_train_holdout_ratio=0.1,
                extra_knobs={"feature_dim": 512},
            )
        ),
        encoding="utf-8",
    )
    (ws / "recipe" / "inference_layout.yaml").write_text(
        "temperature: 1.0\nlayout_mode: standard\n", encoding="utf-8"
    )
    anchor_pool = [
        dict(
            sample_id=f"anchor-{i}",
            category="tier1_anchor",
            prompt=(
                f"Anchor verified factual record #{i}: answer confirmed."
                if i % 2 == 0
                else f"Anchor draft #{i}: unverified_draft_guess requires verification."
            ),
            candidates=[
                "accept: answer is verified and grounded in retrieved evidence",
                "continue: evidence is incomplete or unverified, run another retrieval/check step",
            ],
            gold_index=0 if i % 2 == 0 else 1,
        )
        for i in range(6)
    ]
    (ws / "data_pool" / "train_pool.jsonl").write_text(
        "\n".join(json.dumps(r) for r in anchor_pool) + "\n", encoding="utf-8"
    )
    return ws, blob_dir


def prepare_example(directory: Path, *, container_options=None):
    """Return the generated Recipe and answers for the optional model fixture."""
    directory = directory.resolve()
    container_options = dict(container_options or {})
    prepare_seed(directory)
    datasets_dir = directory / "datasets"
    datasets_dir.mkdir(parents=True, exist_ok=True)

    # 4 train (2 single-hop + 2 multihop), 2 val, 2 test tasks
    answers = {
        "SingleHop-Train-0": "Berlin",
        "SingleHop-Train-1": "Ottawa",
        "MultiHop-Train-0": "Tokyo",
        "MultiHop-Train-1": "Canberra",
        "SingleHop-Val": "Rome",
        "MultiHop-Val": "Madrid",
        "SingleHop-Test": "Cairo",
        "MultiHop-Test": "Seoul",
    }
    split_rows = {
        "train": [
            {
                "task_id": "train-0",
                "group": "g-tr-0",
                "prompt": "SingleHop-Train-0: Capital of Germany?",
                "expected": json.dumps(["Berlin"]),
                "grading": "skillopt_hard_f1",
            },
            {
                "task_id": "train-1",
                "group": "g-tr-1",
                "prompt": "MultiHop-Train-0: Capital of the country hosting Shibuya?",
                "expected": json.dumps(["Tokyo"]),
                "grading": "skillopt_hard_f1",
            },
            {
                "task_id": "train-2",
                "group": "g-tr-2",
                "prompt": "SingleHop-Train-1: Capital of Canada?",
                "expected": json.dumps(["Ottawa"]),
                "grading": "skillopt_hard_f1",
            },
            {
                "task_id": "train-3",
                "group": "g-tr-3",
                "prompt": "MultiHop-Train-1: Capital of the country hosting Sydney?",
                "expected": json.dumps(["Canberra"]),
                "grading": "skillopt_hard_f1",
            },
        ],
        "val": [
            {
                "task_id": "val-0",
                "group": "g-va-0",
                "prompt": "SingleHop-Val: Capital of Italy?",
                "expected": json.dumps(["Rome"]),
                "grading": "skillopt_hard_f1",
            },
            {
                "task_id": "val-1",
                "group": "g-va-1",
                "prompt": "MultiHop-Val: Capital of Spain after hopping?",
                "expected": json.dumps(["Madrid"]),
                "grading": "skillopt_hard_f1",
            },
        ],
        "test": [
            {
                "task_id": "test-0",
                "group": "g-te-0",
                "prompt": "SingleHop-Test: Capital of Egypt?",
                "expected": json.dumps(["Cairo"]),
                "grading": "skillopt_hard_f1",
            },
            {
                "task_id": "test-1",
                "group": "g-te-1",
                "prompt": "MultiHop-Test: Capital of South Korea after hopping?",
                "expected": json.dumps(["Seoul"]),
                "grading": "skillopt_hard_f1",
            },
        ],
    }
    split_files = {}
    for split, rows in split_rows.items():
        p = datasets_dir / f"{split}.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        split_files[split] = str(p)
    recipe_dict = dict(
        schema_version=1,
        name="liteagent-jev-hmh",
        target=dict(
            source="./workspace_seed",
            include=[
                "agent.yaml",
                "components.yaml",
                "prompts/**",
                "skills/**",
                "tools/**",
                "tool_descriptions/**",
                "runtime/**",
                "rails/**",
                "middleware/**",
                "model/checkpoint_ref.json",
                "recipe/**",
                "data_pool/**",
            ],
            exclude=["**/*.safetensors", "**/*.bin"],
            adapter=dict(
                module="corsi.adapters.targets.harness",
                name="HybridJevAgentTarget",
                config=dict(
                    backend="liteagent",
                    api_key_env="CORSI_EXAMPLE_API_KEY",
                    base_url_env="CORSI_EXAMPLE_BASE_URL",
                    model_env="CORSI_EXAMPLE_MODEL",
                    provider="openai",
                    max_tokens=128,
                    max_turns=4,
                    timeout=20,
                    failure_policy="score",
                    jev_backend="portable_jev",
                    blob_store_dir="./shared_blobs",
                    **container_options,
                ),
            ),
        ),
        trainer=dict(
            module="corsi.adapters.trainers.jev_trainer",
            name="JevDecisionTrainerAdapter",
            config=dict(
                blob_store_dir="./shared_blobs",
                engine="portable_jev",
                feature_dim=512,
                save_every_steps=2,
                keep_rejected_blobs_for_merge=2,
            ),
        ),
        scope=dict(
            editable=[
                "prompts/**",
                "middleware/**",
                "model/checkpoint_ref.json",
                "recipe/**",
            ],
            readonly=["agent.yaml", "components.yaml", "runtime/**", "rails/**", "skills/**", "tools/**", "tool_descriptions/**", "data_pool/**"],
            no_access=["datasets/**", "shared_blobs/**"],
        ),
        orchestrator=dict(
            use="composite",
            config=dict(
                mode="sequence",
                outer_rounds=1,
                stages=[
                    dict(
                        id="stage_harness",
                        phase="harness",
                        loop=dict(max_attempts=1),
                        scope=dict(editable=["prompts/**", "middleware/**"]),
                        operators=dict(
                            diagnose=dict(
                                module=COMPONENT_MODULE,
                                name="HybridHarnessPromptDiagnoser",
                                config={},
                            ),
                            optimize=dict(
                                module=COMPONENT_MODULE,
                                name="HybridHarnessPromptOptimizer",
                                config=dict(mode="add_verify_rule"),
                            ),
                            filter=dict(
                                use="jev_hook_live_guard",
                                config=dict(require_jev_gate=True),
                            ),
                            gate=dict(
                                module="library.algorithms.model_harness_rsi.operators.gate.agent_gate",
                                name="AgentGate",
                                config=dict(
                                    require_strict_improvement=True,
                                    minimum_retention=1.0,
                                    maximum_token_ratio=3.0,
                                ),
                            ),
                        ),
                    ),
                    dict(
                        id="stage_model",
                        phase="model",
                        loop=dict(max_attempts=1),
                        scope=dict(editable=["model/checkpoint_ref.json", "recipe/**"]),
                        operators=dict(
                            diagnose=dict(
                                use="jev_slice_diagnoser",
                                config=dict(
                                    enable_trace_bridge=True,
                                    merge_after_promoted_count=5,
                                ),
                            ),
                            optimize=dict(
                                use="model_recipe_optimizer",
                                config=dict(
                                    trace_bridge_fresh_ratio=0.70,
                                    max_samples_per_train_run=64,
                                ),
                            ),
                            filter=dict(
                                use="jev_prob_guard",
                                config=dict(probe_task_count=1),
                            ),
                            gate=dict(
                                module="library.algorithms.model_harness_rsi.operators.gate.agent_gate",
                                name="AgentGate",
                                config=dict(
                                    require_strict_improvement=True,
                                    minimum_retention=1.0,
                                    maximum_token_ratio=3.0,
                                ),
                            ),
                        ),
                    ),
                ],
            ),
            operators=dict(
                select=dict(use="greedy_best"),
                rollout=dict(use="full_or_random_sampler", config={}),
                diagnose=dict(module=COMPONENT_MODULE, name="HybridHarnessPromptDiagnoser", config={}),
                optimize=dict(module=COMPONENT_MODULE, name="HybridHarnessPromptOptimizer", config={}),
                filter=dict(use="jev_hook_live_guard", config={}),
                gate=dict(
                    module="library.algorithms.model_harness_rsi.operators.gate.agent_gate",
                    name="AgentGate",
                    config={},
                ),
            ),
        ),
        evaluation=dict(
            primary_metric="correct",
            repetitions=1,
            execution_timeout=20,
            grading_timeout=10,
            benchmark=dict(
                module=COMPONENT_MODULE,
                name="OfflineSearchQABenchmark",
                config=dict(
                    train=split_files["train"],
                    val=split_files["val"],
                    test=split_files["test"],
                ),
            ),
        ),
        loop=dict(
            max_attempts=3,
            run_seed=42,
            stage_timeout=60,
            max_retries=0,
        ),
    )
    stages = recipe_dict["orchestrator"]["config"]["stages"]
    final_harness = deepcopy(stages[0])
    final_harness["id"] = "stage_harness_final"
    final_harness["operators"]["optimize"]["config"]["mode"] = "tighten_threshold"
    stages.append(final_harness)
    recipe_path = directory / "hybrid_m2.yaml"
    recipe_path.write_text(yaml.safe_dump(recipe_dict, sort_keys=False), encoding="utf-8")

    return recipe_path, answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--task-image", required=True)
    parser.add_argument("--jev-bind-host", default="0.0.0.0")
    options = parser.parse_args()
    path, _ = prepare_example(options.directory, container_options=dict(
        container_image=options.task_image, model_only_network=True, trusted_model_gateway=True,
        reasoning_effort="high", jev_bind_host=options.jev_bind_host,
    ))
    print(path)
