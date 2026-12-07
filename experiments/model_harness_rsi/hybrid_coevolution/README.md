# Hybrid Harness <-> Model Co-Evolution Ablation (`LiteAgent` + `4B JEV`)

Controlled ablation suite (`G0`–`G4`) comparing single-layer evolution against cross-layer `H <-> M` co-evolution (`sequence` and `dag` composite orchestration) on `SearchQA` (`32/16/32`) with zero-shot `HotpotQA` (`32` test) OOD evaluation.

## Groups

- `G0`: Seed baseline (`evaluation` only, `max_attempts=0`).
- `G1`: `Only-H` (Harness components + `middleware/jev_gate*` editable, 4B JEV weights frozen).
- `G2`: `Only-M` (4B JEV weights/recipe editable via `TraceToJevDatasetBridge` + LoRA/TIES, Harness frozen).
- `G3`: `Co-RSI (Sequence)` (`composite` `mode=sequence`, alternating `stage_harness` -> `stage_model`).
- `G4`: `Co-RSI (DAG)` (`composite` `mode=dag`, adaptive switching on `stall_rounds`, `jev_ece`, `timr_rate`).

## 1. Dry-run Recipe & Workspace Validation (Offline, No API Key Required)

```bash
PYTHONPATH=src:. .venv/bin/python experiments/model_harness_rsi/hybrid_coevolution/prepare_hybrid_workspace.py \
  --work-dir /tmp/hybrid_m3_validate \
  --mock-datasets-for-validation \
  --validate-recipes
```

## 2. Full Preparation & Live Execution (After Setting `CORSI_MODEL_ENV_FILE`)

1. Configure your OpenAI-compatible credentials in `~/projects/model.env` (or export `CORSI_MODEL_ENV_FILE`):

```bash
OPENAI_API_KEY=...
OPENAI_BASE_URL=https://your-provider.example/v1
MODEL_NAME=...
WORKER_MODEL_NAME=...
```

2. Prepare datasets, unified seed workspace, and `G0`–`G4` recipes:

```bash
PYTHONPATH=src:. .venv/bin/python experiments/model_harness_rsi/hybrid_coevolution/prepare_hybrid_workspace.py \
  --work-dir ./local_runs/hybrid_coevolution_m3 \
  --base-model /root/projects/Co-RSI/models/Qwen3.5-4B \
  --pool-path /root/projects/Co-RSI/benchmarks/jev_fast_val/datasets/train_pool.jsonl \
  --validate-recipes
```

3. Run all five groups and generate `ablation_summary.json` / `ablation_summary.md`:

```bash
CORSI_MODEL_ENV_FILE=~/projects/model.env \
PYTHONPATH=src:. .venv/bin/python experiments/model_harness_rsi/hybrid_coevolution/run_ablation.py \
  --work-dir ./local_runs/hybrid_coevolution_m3 \
  --groups G0 G1 G2 G3 G4
```

For a fresh `--benchmark local_corpus_hotpotqa` workspace, pass
`--hotpotqa-splits-dir DIR` or place the source files in `<cache-root>/hotpotqa/`.
Supply HotpotQA records in `train.jsonl`, `val.jsonl`, and `test.jsonl` with the
requested split sizes. Preparation preserves their membership and order and works offline.
An existing prepared raw dataset or final manifest can be reused without these source files.
If `_raw_hotpotqa/` contains files but lacks `manifest.json`, move the directory aside before retrying.
