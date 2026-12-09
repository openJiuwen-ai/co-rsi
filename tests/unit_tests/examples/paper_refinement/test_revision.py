# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Paper task behavior with the managed artifact operators."""

import shutil
import subprocess

import pytest

from corsi.contracts.models import FileChange, SurfaceSpec, SurfaceView
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import CandidateDirectory, ScopeViolation
from examples.paper_refinement.src.checks import check_artifact
from tests.unit_tests.examples.paper_refinement.revision_cases import CONCL, case_files, located, mutate

KNOWLEDGE = "context/KNOWLEDGE.md"
SURFACE = ScopeGuard(SurfaceSpec(("main.tex", "sections/*.tex"), ("context/**", "evidence/**", "refs.bib"), ()))


OLD, NEW = "$1.3\\times$ speedup", "$1.8\\times$ speedup"


pytestmark = pytest.mark.unit


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "cand"
    for path, data in case_files().items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(data)
    return CandidateDirectory(root, "parent", SURFACE)


def test_legal_local_revision_passes_l0(workspace):  # PAPER-V01
    parent = case_files()
    model, _ = mutate(workspace, located(CONCL), [dict(op="replace", path=CONCL, old_text=OLD, new_text=NEW)])
    files = {p: workspace.read_bytes(p) for p in parent}
    assert [p for p in parent if files[p] != parent[p]] == [CONCL]
    d = check_artifact(
        SurfaceView("p", parent),
        SurfaceView("c", files),
        (FileChange(CONCL, "modified"),),
        None,
        None,
        compile_latex=False,
    )
    assert d.accepted, d.reason
    # prompt scope: located section + abstract carrier + intro/conclusion; evidence only as a summary
    assert [f["path"] for f in model.data["files"]] == [
        CONCL,
        "main.tex",
        "sections/introduction.tex",
    ]
    assert model.data["acceptance_checks"] == ["conclusion speedup matches abstract"]
    assert "Allowed numbers" in model.data["evidence_whitelist"]
    assert set(model.data["section_guides"]) == {CONCL, "main.tex", "sections/introduction.tex"}
    assert any("zhang2024prune" in w for w in model.data["l0_warnings"])
    assert model.data["findings"][0]["paths"] == [CONCL]


def test_paper_candidate_cannot_write_readonly_knowledge(workspace):
    original = workspace.read_bytes(KNOWLEDGE)
    assert workspace.access(KNOWLEDGE) == "readonly"
    with pytest.raises(ScopeViolation) as caught:
        workspace.write_bytes(KNOWLEDGE, b"changed")
    assert caught.value.paths == (KNOWLEDGE,)
    assert workspace.read_bytes(KNOWLEDGE) == original


def _image_ready():
    from pathlib import Path

    docker = shutil.which("docker")
    if docker is None:
        return False
    return (
        subprocess.run(
            [str(Path(docker).absolute()), "image", "inspect", "paper-tex:min"],
            capture_output=True,
        ).returncode
        == 0
    )


@pytest.mark.skipif(not _image_ready(), reason="paper-tex:min docker image not built")
def test_legal_local_revision_compiles(workspace, tmp_path):  # PAPER-V01 (docker)
    parent = case_files()
    mutate(workspace, located(CONCL), [dict(op="replace", path=CONCL, old_text=OLD, new_text=NEW)])
    files = {p: workspace.read_bytes(p) for p in parent}
    d = check_artifact(
        SurfaceView("p", parent),
        SurfaceView("c", files),
        (FileChange(CONCL, "modified"),),
        None,
        None,
        cache_dir=tmp_path / "c",
    )
    assert d.accepted, d.reason
