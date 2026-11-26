# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""PaperSnapshotTarget: the paper is the artifact, so "executing" a snapshot only hands its identity to the
benchmark. Nothing is run; the benchmark reads the snapshot itself."""

import re
import time

from corsi.substrate.configuration import fields, text
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

_INCLUDE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
_COMMENT = re.compile(r"(?<!\\)%.*")
_TITLE = re.compile(r"\\title\{([^}]*)\}")
_BIB = re.compile(r"(?m)^\s*\\(?:bibliographystyle|bibliography)\{[^}]*\}\s*$")


def load_files(directory, snapshot_id) -> dict:
    """path -> bytes of a stored snapshot (read-only)."""
    store = SnapshotStore(directory, FileRules(lambda _: True, "paper-artifact"), create=False)
    return {p: s.content for p, s in store.load(snapshot_id).files.items()}


def _resolve(name: str) -> str:
    name = name.strip()
    return name if name.endswith(".tex") else name + ".tex"


def includes(files: dict, main: str = "main.tex") -> list:
    """Section files pulled in by ``main`` via \\input / \\include, in document order."""
    tex = _COMMENT.sub("", files.get(main, b"").decode("utf-8", "replace"))
    return [p for p in (_resolve(m) for m in _INCLUDE.findall(tex)) if p in files]


def assemble(files: dict, main: str = "main.tex", depth: int = 4) -> str:
    """Flattened paper text for the Judge: title + document body, \\input expanded, no preamble or bib
    commands (so no file names survive). Comments are stripped later by blind(fmt="latex")."""

    def expand(path, level):
        tex = files.get(path, b"").decode("utf-8", "replace")
        if level >= depth:
            return tex
        return _INCLUDE.sub(lambda m: expand(_resolve(m.group(1)), level + 1), tex)

    raw = files.get(main, b"").decode("utf-8", "replace")
    title = _TITLE.search(raw)
    body = raw
    if "\\begin{document}" in body:
        body = body.split("\\begin{document}", 1)[1].split("\\end{document}", 1)[0]
    body = _INCLUDE.sub(lambda m: expand(_resolve(m.group(1)), 1), body)
    body = _BIB.sub("", body.replace("\\maketitle", ""))
    head = f"\\title{{{title.group(1)}}}\n" if title else ""
    return head + body.strip() + "\n"


class PaperSnapshotTarget:
    execution_timeout = 30
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {"main": "main.tex"})
        text(result["main"], "main")
        return result

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls(runtime["directory"], **config)

    def __init__(self, directory, main="main.tex"):
        self.directory, self.main = directory, main

    def execute(self, snapshot_id, task, *, timeout):
        started = time.perf_counter()
        try:
            files = load_files(self.directory, snapshot_id)
        except Exception as exc:  # noqa: BLE001 - reported as a failed execution
            return dict(
                status="failed",
                output=None,
                elapsed=time.perf_counter() - started,
                reason=f"{type(exc).__name__}: {exc}",
            )
        if self.main not in files:
            return dict(
                status="failed",
                output=None,
                elapsed=time.perf_counter() - started,
                reason=f"snapshot lacks {self.main}",
            )
        evidence = dict(
            snapshot_id=snapshot_id,
            task_id=task.task_id,
            content_id=task.content_id,
            repetition=task.repetition,
        )
        return dict(status="completed", output=evidence, elapsed=time.perf_counter() - started)
