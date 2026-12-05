# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""latex.build: cache by tree+image digest, timeouts not cached, sandboxed docker argv; real docker if available."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from examples.paper_refinement import _paper_latex as latex

LOG = (
    "LaTeX Warning: Reference `fig:x' on page 1 undefined on input line 3.\n"
    "Package natbib Warning: Citation `a,b' on page 2 undefined on input line 9.\n"
    "! Missing $ inserted.\nOutput written on main.pdf (4 pages, 1234 bytes).\n"
)


pytestmark = pytest.mark.unit


class Runner:
    def __init__(self, code=0, timed_out=False, security='["name=seccomp,profile=builtin"]'):
        self.code, self.timed_out, self.security, self.runs = code, timed_out, security, []

    def __call__(self, argv, *, timeout):
        if argv[1] == "image":
            return dict(code=0, stdout="sha256:img\n", stderr="", timed_out=False)
        if argv[1] == "info":
            return dict(code=0, stdout=self.security, stderr="", timed_out=False)
        self.runs.append(argv)
        source = (
            argv[argv.index("--mount") + 1]
            .removeprefix("type=bind,source=")
            .removesuffix(",target=/work")
        )
        work = Path(source)
        (work / "main.log").write_text(LOG)
        (work / "chktex.txt").write_text("Warning 24 in main.tex line 1\n\n")
        if self.code == 0 and not self.timed_out:
            (work / "main.pdf").write_bytes(b"%PDF-1.5")
        return dict(code=self.code, stdout="", stderr="", timed_out=self.timed_out)


@pytest.fixture
def src(tmp_path):
    d = tmp_path / "src"
    d.mkdir()
    (d / "main.tex").write_text("x")
    return d


def test_parse_log():
    assert latex.parse_log(LOG) == {
        "pages": 4,
        "errors": ["! Missing $ inserted."],
        "undefined_refs": ["fig:x"],
        "undefined_citations": ["a", "b"],
    }


def test_docker_argv_is_sandboxed(tmp_path):
    argv = latex.docker_argv("img", tmp_path, "main.tex", user="1000:1000")
    for flag in (
        ["--network", "none"],
        ["--cap-drop", "ALL"],
        ["--security-opt", "no-new-privileges"],
    ):
        i = argv.index(flag[0])
        assert argv[i: i + 2] == flag
    assert "-no-shell-escape" in argv[-1] and "--rm" in argv
    assert argv[argv.index("--user") + 1] == "1000:1000"


def test_container_user_follows_docker_mode(src, tmp_path):
    rootful, rootless = Runner(), Runner(security='["name=seccomp","name=rootless"]')
    latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "a", runner=rootful)
    latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "b", runner=rootless)

    def user(argv):
        return argv[argv.index("--user") + 1]

    expected = "0:0" if os.name == "nt" else f"{os.getuid()}:{os.getgid()}"
    assert user(rootful.runs[0]) == expected and user(rootless.runs[0]) == "0:0"


def test_build_caches_and_does_not_touch_source(src, tmp_path):
    r = Runner()
    first = latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "c", runner=r)
    assert (
        first.ok
        and not first.cached
        and first.pages == 4
        and Path(first.pdf_path).read_bytes() == b"%PDF-1.5"
    )
    assert first.chktex_warnings == [
        "Warning 24 in main.tex line 1"
    ] and first.undefined_citations == ["a", "b"]
    assert sorted(p.name for p in src.iterdir()) == ["main.tex"]
    again = latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "c", runner=r)
    assert again.cached and again.key == first.key and len(r.runs) == 1
    (src / "main.tex").write_text("y")
    assert not latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "c", runner=r).cached


def test_failures_and_timeouts(src, tmp_path):
    bad = latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "c", runner=Runner(code=12))
    assert not bad.ok and bad.pdf_path is None and bad.errors == ["! Missing $ inserted."]
    r = Runner(timed_out=True)
    slow = latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "t", runner=r)
    assert slow.timed_out and not slow.ok
    latex.build(src, image="img", timeout=5, cache_dir=tmp_path / "t", runner=r)
    assert len(r.runs) == 2  # timeouts are not pinned in the cache


def test_missing_image_is_a_clear_error(src, tmp_path):
    def runner(argv, *, timeout):
        return dict(code=1, stdout="", stderr="no such image", timed_out=False)

    with pytest.raises(RuntimeError, match="containers/paper"):
        latex.build(src, image="nope", timeout=5, cache_dir=tmp_path, runner=runner)


def _image_ready():
    from pathlib import Path

    docker = shutil.which("docker")
    if docker is None:
        return False
    return subprocess.run(
        [str(Path(docker).absolute()), "image", "inspect", "paper-tex:min"],
        capture_output=True,
    ).returncode == 0


@pytest.mark.skipif(not _image_ready(), reason="paper-tex:min docker image not built")
def test_real_docker_build(src, tmp_path):  # PAPER-V01 / V04 docker half
    (src / "main.tex").write_text(
        "\\documentclass{article}\\begin{document}Hi \\cite{ghost} \\ref{nope}."
        "\\bibliographystyle{plain}\\bibliography{refs}\\end{document}\n"
    )
    (src / "refs.bib").write_text(
        "@article{real, title={T}, author={A}, journal={J}, year={2020}}\n"
    )
    r = latex.build(src, image="paper-tex:min", timeout=120, cache_dir=tmp_path / "c")
    assert (
        r.ok
        and r.pages == 1
        and r.undefined_citations == ["ghost"]
        and r.undefined_refs == ["nope"]
    ), r.log_tail
    (src / "main.tex").write_text(
        "\\documentclass{article}\\begin{document}\\badmacro\\end{document}\n"
    )
    r = latex.build(src, image="paper-tex:min", timeout=120, cache_dir=tmp_path / "c")
    assert not r.ok and any("Undefined control sequence" in e for e in r.errors)
    (src / "main.tex").write_text(
        "\\documentclass{article}\\begin{document}\\immediate\\write18{touch pwned}"
        "ok\\end{document}\n"
    )
    r = latex.build(src, image="paper-tex:min", timeout=120, cache_dir=tmp_path / "c")
    assert r.ok and "runsystem(touch pwned)...disabled" in r.log_tail, r.log_tail
