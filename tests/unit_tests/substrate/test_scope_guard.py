# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""S_03 matching, diagnostics and snapshot/edit/commit integration."""

import warnings
from dataclasses import FrozenInstanceError

import pytest

from corsi.contracts.models import FileAccess, FileChange, FileState, ScopeSpec
from corsi.substrate.storage.scope_guard import (
    RuleMatch,
    ScopeConfigurationError,
    ScopeGuard,
    ScopeWarning,
)
from corsi.substrate.storage.snapshot_store import (
    FileRules,
    ScopeViolation,
    SnapshotError,
    SnapshotStore,
    build_snapshot,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("pattern", "path", "matches"),
    [
        ("src/operator.py", "src/operator.py", True),
        ("src/operator.py", "src/Operator.py", False),
        ("src/operator.py", "other/src/operator.py", False),
        ("src/*.py", "src/a.py", True),
        ("src/*.py", "src/.hidden.py", True),
        ("src/*.py", "src/sub/a.py", False),
        ("src/*.py", "src/a.py.backup", False),
        ("src/*.py", "src/a.PY", False),
        ("src/a*b.py", "src/ab.py", True),
        ("src/a*b.py", "src/a-long-b.py", True),
        ("src/**", "src/a.py", True),
        ("src/**", "src/sub/deep/a.py", True),
        ("src/**", "src", False),
        ("src/**", "src2/a.py", False),
        ("src/**/*.py", "src/a.py", True),
        ("src/**/*.py", "src/sub/a.py", True),
        ("src/**/*.py", "src/sub/deep/a.py", True),
        ("src/**/*.py", "src/sub/a.txt", False),
        ("**/config.py", "config.py", True),
        ("**/config.py", "a/b/config.py", True),
        ("**", "file", True),
        ("**", "a/b/file", True),
        ("src/**/tests/*.py", "src/tests/a.py", True),
        ("src/**/tests/*.py", "src/a/tests/b.py", True),
        ("src/**/tests/*.py", "src/tests/deep/b.py", False),
        ("**/**/a.py", "a.py", True),
    ],
)
def test_path_segment_matching(pattern, path, matches):
    scope = ScopeGuard(ScopeSpec((pattern,)))
    expected = FileAccess.EDITABLE if matches else FileAccess.HIDDEN
    assert scope.resolve(path) == expected


@pytest.mark.parametrize(
    "pattern",
    [
        "",
        "/absolute",
        "../outside",
        "src/../file",
        "src/./file",
        "src//file",
        "src/",
        "C:/file",
        "src\\file",
        "src/\x00file",
        "!src/**",
        "src/?.py",
        "src/[ab].py",
        "src/{a,b}.py",
        "src/(a|b).py",
        "src/a+.py",
        "^src/a.py$",
        "src/a**b.py",
        "src/***.py",
        "src/**suffix",
        None,
        7,
    ],
)
@pytest.mark.parametrize("category", ["editable_globs", "readonly_globs", "no_access_globs"])
def test_invalid_rules_fail_before_use_and_identify_the_rule(pattern, category):
    kwargs = {"editable_globs": (), category: (pattern,)}
    with pytest.raises(ScopeConfigurationError) as error:
        ScopeGuard(ScopeSpec(**kwargs))
    assert repr(pattern) in str(error.value)


def test_fixed_priority_does_not_depend_on_specificity_depth_or_rule_order():
    first = ScopeGuard(
        ScopeSpec(
            ("src/**", "src/config/settings.py"),
            ("src/config/**", "docs/**"),
            ("src/config/private.py", "secrets/**"),
        )
    )
    reordered = ScopeGuard(
        ScopeSpec(
            tuple(reversed(first.spec.editable_globs)),
            tuple(reversed(first.spec.readonly_globs)),
            tuple(reversed(first.spec.no_access_globs)),
        )
    )
    expected = {
        "src/a.py": FileAccess.EDITABLE,
        "src/config/settings.py": FileAccess.READONLY,
        "src/config/private.py": FileAccess.NO_ACCESS,
        "docs/reference.md": FileAccess.READONLY,
        "secrets/key": FileAccess.NO_ACCESS,
        "other.txt": FileAccess.HIDDEN,
    }
    for path, access in expected.items():
        assert first.resolve(path) == reordered.resolve(path) == access
        assert first.matching_rules(path) == reordered.matching_rules(path)


def test_broad_no_access_rule_overrides_narrow_editable_and_readonly_rules():
    scope = ScopeGuard(ScopeSpec(("src/config.py",), ("src/config.py",), ("src/**",)))
    assert scope.resolve("src/config.py") == FileAccess.NO_ACCESS
    assert scope.matching_rules("src/config.py") == (
        RuleMatch(FileAccess.NO_ACCESS, "src/**"),
        RuleMatch(FileAccess.READONLY, "src/config.py"),
        RuleMatch(FileAccess.EDITABLE, "src/config.py"),
    )


@pytest.mark.parametrize("kind", ["added", "modified", "deleted"])
def test_all_editable_change_types_are_allowed(kind):
    scope = ScopeGuard(ScopeSpec(("future/**",)))
    assert scope.violations((FileChange("future/new.py", kind),)) == ()


def test_all_violations_include_change_access_and_every_matching_rule():
    scope = ScopeGuard(ScopeSpec(("src/**",), ("src/config/**",), ("src/config/key",)))
    diff = (
        FileChange("src/new.py", "added"),
        FileChange("src/config/settings.py", "modified"),
        FileChange("src/config/key", "deleted"),
        FileChange("outside.py", "added"),
    )
    violations = scope.violations(diff)
    assert [(item.path, item.kind, item.access) for item in violations] == [
        ("src/config/settings.py", "modified", FileAccess.READONLY),
        ("src/config/key", "deleted", FileAccess.NO_ACCESS),
        ("outside.py", "added", FileAccess.HIDDEN),
    ]
    assert violations[0].matched_rules == (
        RuleMatch(FileAccess.READONLY, "src/config/**"),
        RuleMatch(FileAccess.EDITABLE, "src/**"),
    )
    assert violations[1].matched_rules[0] == RuleMatch(FileAccess.NO_ACCESS, "src/config/key")
    assert violations[2].matched_rules == ()


def test_rename_checks_both_paths_and_preserves_change_types():
    scope = ScopeGuard(ScopeSpec(("src/**",), ("reference.txt",)))
    violations = scope.violations(
        (FileChange("reference.txt", "deleted"), FileChange("outside.txt", "added"))
    )
    assert [(item.path, item.kind) for item in violations] == [
        ("reference.txt", "deleted"),
        ("outside.txt", "added"),
    ]


def test_rule_inputs_and_compiled_scope_are_immutable():
    editable = ["src/**"]
    spec = ScopeSpec(editable)
    guard = ScopeGuard(spec)
    editable.append("secret/**")
    assert spec.editable_globs == ("src/**",)
    assert guard.resolve("secret/key") == FileAccess.HIDDEN
    with pytest.raises(FrozenInstanceError):
        spec.editable_globs = ("**",)
    with pytest.raises(FrozenInstanceError):
        guard.spec = ScopeSpec(("**",))
    with pytest.raises(FrozenInstanceError):
        guard._rules = ()


def test_valid_duplicates_overlap_unmatched_rules_and_readonly_scope_do_not_warn():
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ScopeWarning)
        scope = ScopeGuard(ScopeSpec(("src/**", "src/**", "future/**"), ("src/**",)))
        assert scope.visible_paths(("src/a.py",)) == ("src/a.py",)
        assert len(scope.matching_rules("src/a.py")) == 2
        readonly = ScopeGuard(ScopeSpec((), ("docs/**",)))
        assert readonly.visible_paths(("docs/reference.md",)) == ("docs/reference.md",)
    assert captured == []


def test_empty_config_and_empty_view_produce_one_combined_warning():
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ScopeWarning)
        scope = ScopeGuard(ScopeSpec(()))
        assert scope.visible_paths(("src/a.py",)) == ()
        assert scope.visible_paths(("src/a.py",)) == ()
    assert len(captured) == 1
    assert captured[0].category is ScopeWarning
    assert "invisible and unmodifiable" in str(captured[0].message)
    assert "views are empty" in str(captured[0].message)
    assert scope.resolve("src/a.py") == FileAccess.HIDDEN


def test_nonempty_rules_warn_only_when_preparing_zero_visible_existing_files():
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ScopeWarning)
        scope = ScopeGuard(ScopeSpec(("future/**",), no_access_globs=("src/**",)))
        assert scope.visible_paths(()) == ()
        assert captured == []
        assert scope.visible_paths(("src/a.py",)) == ()
    assert len(captured) == 1
    assert "none of the existing managed files" in str(captured[0].message)


@pytest.fixture
def store(tmp_path):
    return SnapshotStore(tmp_path / "store", FileRules(lambda path: True, "all selected files"))


@pytest.fixture
def parent(store):
    return store.save(
        build_snapshot(
            {
                "src/operator.py": FileState(b"original"),
                "src/config/settings.py": FileState(b"readonly config"),
                "src/config/key": FileState(b"NO_ACCESS-CONTENT-MUST-NOT-LEAK"),
                "docs/reference.md": FileState(b"independent readonly"),
                "hidden": FileState(b"HIDDEN-CONTENT-MUST-NOT-LEAK"),
            }
        )
    )


@pytest.fixture
def scope():
    return ScopeGuard(ScopeSpec(("src/**",), ("src/config/**", "docs/**"), ("src/config/key",)))


def test_real_views_editing_and_submission_use_the_same_immutable_scope(store, parent, scope):
    with store.edit(parent, scope) as workspace:
        assert workspace.scope is scope
        parent_view = store.view(parent, workspace.scope)
        assert set(parent_view.files) == set(workspace.list_paths())
        assert "src/config/key" not in parent_view.files
        assert "hidden" not in parent_view.files
        assert not (workspace.path / "src/config/settings.py").stat().st_mode & 0o222
        assert not (workspace.path / "docs/reference.md").stat().st_mode & 0o222
        with pytest.raises(FrozenInstanceError):
            workspace.scope = ScopeGuard(ScopeSpec(("**",)))
        workspace.write_bytes("src/new.py", b"new")
        workspace.write_bytes("src/operator.py", b"updated")
        result = store.create_candidate(parent, workspace)
        candidate_view = store.view(result.snapshot, workspace.scope)
        assert "src/new.py" in candidate_view.files
        assert "src/config/key" not in candidate_view.files
    assert result.snapshot.files["src/config/key"] == parent.files["src/config/key"]
    assert store.load(parent.snapshot_id) == parent


def test_one_violation_rejects_entire_candidate_and_returns_safe_complete_report(
    store, parent, scope
):
    with store.edit(parent, scope) as workspace:
        workspace.write_bytes("src/legal.py", b"legitimate")
        reference = workspace.path / "docs/reference.md"
        reference.chmod(0o644)
        reference.unlink()
        (workspace.path / "src/config/key").write_bytes(b"attempted override")
        (workspace.path / "unauthorized").write_bytes(b"not managed by Scope")
        with pytest.raises(ScopeViolation) as error:
            store.create_candidate(parent, workspace)
    report = error.value
    assert report.paths == ("docs/reference.md", "src/config/key", "unauthorized")
    assert {item.kind for item in report.violations} == {"added", "deleted"}
    assert {item.access for item in report.violations} == {
        FileAccess.READONLY,
        FileAccess.NO_ACCESS,
        FileAccess.HIDDEN,
    }
    assert "no matching rule" in str(report)
    assert "docs/**" in str(report)
    assert "src/config/key" in str(report)
    assert "NO_ACCESS-CONTENT" not in str(report) + repr(report.violations)
    assert "HIDDEN-CONTENT" not in str(report) + repr(report.violations)
    assert store.load(parent.snapshot_id) == parent
    assert len(list(store.directory.glob("*.json"))) == 1


def test_scope_switch_applies_to_new_workspace_without_changing_existing_attempt(
    store, parent, scope
):
    with store.edit(parent, scope) as current:
        next_scope = ScopeGuard(ScopeSpec(("docs/**",), ("src/**",), ("src/config/key",)))
        with pytest.raises(ScopeViolation):
            current.write_bytes("docs/reference.md", b"not yet authorized")
        assert store.create_candidate(parent, current).no_change
    with store.edit(parent, next_scope) as following:
        following.write_bytes("docs/reference.md", b"new attempt")
        with pytest.raises(ScopeViolation):
            following.write_bytes("src/operator.py", b"now readonly")
        assert store.create_candidate(parent, following).snapshot is not None
    assert store.load(parent.snapshot_id) == parent


def test_workspace_parent_cannot_be_substituted_at_submission(store, parent, scope):
    other = build_snapshot({"src/operator.py": FileState(b"another parent")})
    with store.edit(parent, scope) as workspace:
        with pytest.raises(SnapshotError, match="different parent"):
            store.create_candidate(other, workspace)


def test_empty_configuration_warning_does_not_block_edit_or_create_duplicate_warnings(
    store, parent
):
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ScopeWarning)
        scope = ScopeGuard(ScopeSpec(()))
        assert not store.view(parent, scope).files
        with store.edit(parent, scope) as workspace:
            assert not workspace.list_paths()
            assert store.create_candidate(parent, workspace).no_change
    assert len(captured) == 1


def test_unmatched_editable_rule_can_authorize_a_future_new_file(store, parent):
    scope = ScopeGuard(ScopeSpec(("future/**",)))
    with pytest.warns(ScopeWarning, match="view is empty"):
        with store.edit(parent, scope) as workspace:
            workspace.write_bytes("future/new.py", b"new file")
            result = store.create_candidate(parent, workspace)
    assert result.diff == (FileChange("future/new.py", "added"),)
    assert set(result.snapshot.files) == set(parent.files) | {"future/new.py"}


def test_complete_target_materialization_keeps_files_hidden_from_operators(store, parent, scope):
    assert "src/config/key" not in store.view(parent, scope).files
    with store.materialize(parent) as root:
        assert (root / "src/config/key").read_bytes() == parent.files["src/config/key"].content


def test_invalid_diff_paths_and_kinds_are_not_silently_dropped(scope):
    with pytest.raises(ValueError, match="path"):
        scope.violations((FileChange("../escape", "added"),))
    with pytest.raises(ValueError, match="kind"):
        scope.violations((FileChange("src/a.py", "renamed"),))
