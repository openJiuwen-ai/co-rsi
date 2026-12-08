from __future__ import annotations

import json
import sys

from corsi.contracts.model_rsi import ModelRef, TrainRecipeConfig


def test_llamafactory_cli_receives_checkpoint_and_publishes_weights(tmp_path):
    from corsi.adapters.trainers import LLaMAFactoryTrainerAdapter

    launcher = tmp_path / "llamafactory"
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys, yaml\n"
        "from pathlib import Path\n"
        "assert sys.argv[1] == 'train'\n"
        "config = yaml.safe_load(Path(sys.argv[2]).read_text())\n"
        "assert config['max_steps'] == 12 and config['resume_from_checkpoint'].endswith('checkpoint-10')\n"
        "assert config['per_device_train_batch_size'] == 4\n"
        "assert config['gradient_accumulation_steps'] == 2\n"
        "assert os.environ['CUDA_VISIBLE_DEVICES'] == '2'\n"
        "data = json.loads((Path(config['dataset_dir']) / 'train_clean.json').read_text())\n"
        "assert data == [{'instruction': 'question', 'output': 'answer'}]\n"
        "out = Path(config['output_dir'])\n"
        "(out / 'adapter_model.safetensors').write_bytes(b'test weights')\n"
        "(out / 'trainer_state.json').write_text(json.dumps(dict(global_step=12)))\n"
    )
    launcher.chmod(0o755)
    adapter = LLaMAFactoryTrainerAdapter(
        blob_store_dir=str(tmp_path / "blobs"),
        cli_executable=str(launcher),
        devices=[2],
    )
    parent = ModelRef(model_id="base", base_model="local-model")
    config = TrainRecipeConfig(
        method="causal_sft",
        finetune_type="lora",
        max_steps=12,
        global_batch_size=8,
        extra_knobs={"gradient_accumulation_steps": 2},
    )
    records = [{"instruction": "question", "output": "answer"}]
    import hashlib

    dataset = hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    fingerprint = config.job_fingerprint(
        parent_identities=("local-model@main",),
        dataset_sha256=dataset,
    )
    output = adapter.checkpoint_root / fingerprint / "lf_workspace" / "output"
    for step in (9, 10):
        (output / f"checkpoint-{step}").mkdir(parents=True)
    result = adapter.train(
        parent_ref=parent,
        records=records,
        recipe_config=config,
        output_model_id="trained",
    )
    assert result.resumed_from_step == 10 and result.completed_steps == 12
    assert result.compute_usage.train_steps == 2
    assert result.model_ref.format == "peft_lora"
    blob = adapter.blob_store.resolve(result.model_ref.blob_sha256, verify=True)
    assert (blob / "adapter_model.safetensors").read_bytes() == b"test weights"
