# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Owned synthetic process fixture; not a JiuwenSwarm Agent or model backend."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

request = json.load(sys.stdin)
mode = request["mode"]
if mode == "crash":
    sys.stdout.write("{broken protocol\n")  # noqa: TID251 -- fault-injection protocol
    sys.stdout.flush()
    raise SystemExit(7)
child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(300)"],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
Path(request["pid_file"]).write_text(json.dumps({"parent": os.getpid(), "child": child.pid}), encoding="utf-8")
sys.stdout.write(json.dumps({"ready": True}) + "\n")  # noqa: TID251 -- fault-injection protocol
sys.stdout.flush()
if mode == "exit_tree":
    raise SystemExit(0)
time.sleep(300)
