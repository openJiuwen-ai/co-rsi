import importlib.util
import json
from types import SimpleNamespace

import pytest

from tests.support.paths import PROJECT as ROOT


def load_game_reader():
    spec = importlib.util.spec_from_file_location("game_reader_test", ROOT / "plugins/rsi-lab/tools/rsi_lab_game.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_independent_showcase_is_preferred_to_newer_scored_replay(tmp_path):
    reader = load_game_reader()
    snapshot = "a" * 64
    for name, purpose in [("old-showcase", "showcase"), ("new-test", "evaluation")]:
        folder = tmp_path / "game-rollouts" / snapshot / name
        folder.mkdir(parents=True)
        (folder / "manifest.json").write_text(
            json.dumps(
                dict(
                    schema_version=1,
                    complete=True,
                    snapshot_id=snapshot,
                    game_id="kitchen",
                    seed=23,
                    purpose=purpose,
                    split=None if purpose == "showcase" else "test",
                )
            )
        )
    metadata = reader.status(tmp_path, dict(result=dict(selected_version=snapshot)))
    assert metadata["purpose"] == "showcase" and metadata["split"] is None
    assert reader.find(tmp_path, snapshot)[0].parent.name == "old-showcase"
    missing = reader.status(tmp_path, dict(group_selected_version="b" * 64))
    assert missing["ready"] is False and missing["snapshot_id"] == "b" * 64


def test_replay_checks_digest_and_rejects_a_changed_selected_version(tmp_path):
    import hashlib

    reader = load_game_reader()
    snapshot = "a" * 64
    folder = tmp_path / "game-rollouts" / snapshot / "match"
    folder.mkdir(parents=True)
    data = b"<html>trusted replay</html>"
    (folder / "replay.html").write_bytes(data)
    (folder / "manifest.json").write_text(
        json.dumps(
            dict(
                schema_version=1,
                game_id="tank",
                snapshot_id=snapshot,
                complete=True,
                files={"replay.html": dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())},
            )
        )
    )

    class Error(RuntimeError):
        def __init__(self, code, message):
            self.code = code

    core = SimpleNamespace(
        LabError=Error,
        describe_run=lambda *a: dict(
            run_dir=str(tmp_path), game_replay=dict(snapshot_id=snapshot, ready=True, game_id="tank")
        ),
    )
    assert reader.replay(core, tmp_path, "run", snapshot)["html"] == data.decode()
    with pytest.raises(Error) as changed:
        reader.replay(core, tmp_path, "run", "b" * 64)
    assert changed.value.code == "GAME_VERSION_CHANGED"
    (folder / "replay.html").write_text("changed")
    with pytest.raises(Error) as corrupt:
        reader.replay(core, tmp_path, "run", snapshot)
    assert corrupt.value.code == "GAME_REPLAY_INVALID"
