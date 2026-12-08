# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run the Werewolf preview CLI and consume its published scores and replays."""

import json
import sys

from examples.werewolf_arena.arena import paired
from examples.werewolf_arena.cli import main
from examples.werewolf_arena.game import LANES


def test_full_preview_batch_and_paired_score(tmp_path, monkeypatch, capsys):
    output = tmp_path / "preview"
    monkeypatch.delenv("CORSI_MODEL_ENV", raising=False)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "werewolf",
            "evaluate",
            "--output",
            str(output),
            "--seed",
            "42",
            "--games",
            "6",
        ],
    )
    main()
    scores = json.loads(capsys.readouterr().out)
    replays = sorted(output.glob("game-*/replay.json"))
    assert len(replays) == 6
    for replay in replays:
        record = json.loads(replay.read_text())
        assert len(record["roles"]) == 6
        assert "witch" not in record["roles"]
        assert record["winner"] in ("wolf", "village", "draw")
        assert record["mode"] == "preview"
    for lane in LANES:
        score = scores[lane["id"]]
        assert score["counts"] == {"wolf": 2, "village": 4}
        assert score["complete"]
        assert not paired(score, score)["promoted"]
        assert score["faults"] == 0
