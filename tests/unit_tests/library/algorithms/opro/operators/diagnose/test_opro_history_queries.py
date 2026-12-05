# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The managed OPRO service exposes only comparable proposals."""

from types import SimpleNamespace

from corsi.kernel.state.history import HistoryService


def test_opro_history_never_dispatches_other_queries(monkeypatch):
    kernel = SimpleNamespace(
        journal={},
        archive=SimpleNamespace(history=lambda: []),
        operators={
            "diagnose": dict(
                module="library.algorithms.opro.operators.diagnose.opro_history_diagnoser",
                name="OPROHistoryDiagnoser",
                config=dict(optimization_object=dict(paths=["prompts/custom.md"])),
            )
        },
    )
    history = HistoryService(kernel, proposal_paths=["prompts/custom.md"])
    calls = []
    monkeypatch.setattr(
        history, "_proposals", lambda request: calls.append(request) or "Train evidence"
    )
    for kind in ("evaluation", "list", "experience", "artifact", "candidates"):
        assert "error" in history.query(dict(kind=kind, evaluation_id="PRIVATE_GATE"))
    assert "error" in history.query(dict(kind="proposals", paths=["runtime/agent.py"]))
    assert "error" in history.query(dict(kind="proposals", paths=["prompts/system.md"]))
    assert not calls
    request = dict(kind="proposals", paths=["prompts/custom.md"], compare_to="train")
    assert history.query(request)["content"] == "Train evidence"
    assert calls == [request]
