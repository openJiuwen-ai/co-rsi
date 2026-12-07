from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from tests.support.paths import PROJECT


def test_prepare_hybrid_workspace_bfcl_v3_validates_all_recipes(tmp_path: Path) -> None:
    ws_dir = tmp_path / "ws_bfcl"
    proc = subprocess.run(
        [
            sys.executable,
            str(PROJECT / "experiments" / "model_harness_rsi" / "hybrid_coevolution" / "prepare_hybrid_workspace.py"),
            "--work-dir",
            str(ws_dir),
            "--benchmark",
            "bfcl_v3_multi_turn",
            "--strategy",
            "p2",
            "--mock-datasets-for-validation",
            "--validate-recipes",
        ],
        cwd=PROJECT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    manifest = json.loads((ws_dir / "ablation_manifest.json").read_text(encoding="utf-8"))
    assert manifest["benchmark"] == "bfcl_v3_multi_turn"
    assert "G4_ROUTER" in manifest["recipes"]

