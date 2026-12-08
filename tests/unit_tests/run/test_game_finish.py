from contextlib import nullcontext
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("is_game", [False, True])
def test_completed_game_requires_final_test_without_cli_flag(monkeypatch, tmp_path, is_game):
    from corsi.run import game_finish, native_methods, run_format
    from corsi.run.command import _recipe
    from corsi.views import reporting

    calls = []
    result = dict(selected_version="a" * 64, reason="attempt_limit", versions=["a" * 64])
    run = SimpleNamespace(
        directory=tmp_path,
        orchestrator_use="default",
        run=lambda: result,
        audit=lambda selected: calls.append(selected) or dict(complete=True),
    )
    monkeypatch.setattr(run_format, "resume_run", lambda *a, **kw: nullcontext(run))
    monkeypatch.setattr(native_methods, "completed", lambda *a, **kw: True)
    monkeypatch.setattr(game_finish, "selected_game", lambda *a: is_game)
    monkeypatch.setattr(game_finish, "showcase", lambda *a: dict(purpose="showcase"))
    monkeypatch.setattr(reporting, "read_report", lambda *a: dict(usage={}))
    args = SimpleNamespace(command="run", resume=True, offline=True, audit_final=False, recipe=None)
    value, code = _recipe(args, tmp_path, lambda: False)
    assert code == 0
    assert bool(calls) == is_game
    assert ("final_audit" in value) == is_game


def test_showcase_never_hides_uncertain_cleanup(monkeypatch, tmp_path):
    import importlib

    from corsi.run.game_finish import showcase

    module = importlib.import_module("corsi.run.game_showcase")
    from corsi.substrate.evaluation.evaluator import ExecutionUncertain

    def uncertain(*args, **kwargs):
        raise ExecutionUncertain("scope still active")

    monkeypatch.setattr(module, "create", uncertain)
    with pytest.raises(ExecutionUncertain):
        showcase(tmp_path, "a" * 64)
