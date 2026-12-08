# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Component state identity derived for a hotfix revision."""


def test_builtin_persistent_paths_are_isolated_without_changing_old_binding(tmp_path):
    from corsi.kernel.hotfix import state_binding

    original = dict(
        module="library.common.operators.optimize.continuous_session_mutator",
        name="ContinuousSessionMutator",
        config=dict(session=dict(directory="old-session", scope_id="original", model="model")),
    )
    revised = state_binding(original, tmp_path / "optimize" / "2", 2)
    assert original["config"]["session"]["directory"] == "old-session"
    assert revised["config"]["session"]["directory"] != "old-session"
    assert revised["config"]["session"]["scope_id"] != "original"
    assert state_binding(original, tmp_path, 0) == original
    unrelated = dict(
        module="tests.support.hotfix_components",
        name="RememberingOptimize",
        config=dict(session={"directory": "custom"}, history_directory="custom-history"),
    )
    assert state_binding(unrelated, tmp_path, 2) == unrelated
