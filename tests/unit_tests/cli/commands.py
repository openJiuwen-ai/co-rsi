# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Invoke the CLI and inspect archived output in subprocess and in-process tests."""

import io
import json
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tests.support.paths import PROJECT


def command(*args, entry="inprocess"):
    argv = list(map(str, args))
    if entry == "inprocess":
        from corsi.cli import main

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return subprocess.CompletedProcess(argv, code, out.getvalue(), err.getvalue())
    prefix = (
        [sys.executable, "-m", "corsi"]
        if entry == "module"
        else [str(Path(sys.executable).parent / "corsi")]
    )
    return subprocess.run(prefix + argv, cwd=PROJECT, capture_output=True, text=True, timeout=30)



def checked(*args, code=0, **kwargs):
    result = command(*args, **kwargs)
    assert result.returncode == code, result.stdout + result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else None



def contents(directory):
    return {
        str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*") if p.is_file()
    }
