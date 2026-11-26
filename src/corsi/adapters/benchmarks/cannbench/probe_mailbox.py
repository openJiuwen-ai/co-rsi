# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-independent mailbox transport for the CANNBench measurement service."""
import json
import os
import tempfile
from pathlib import Path


class ProfileMailbox:
    def __init__(self, service, state, uid):
        self.service = service
        self.uid = uid
        self.root = state.parent / "profile-api"
        self.root.mkdir(mode=0o700)
        (self.root / "probe.py").write_bytes(Path(__file__).with_name("probe_client.py").read_bytes())
        (self.root / "deadline").write_text(str(service.deadline))
        if uid is not None:
            for path in (self.root, *self.root.iterdir()):
                os.chown(path, uid, uid)

    def instructions(self):
        command = f"python {self.root}/probe.py"
        return self.service.instructions(
            f"Only measurement entry: {command} --case <public_numeric_id> "
            "[--metric <group>] [--steps '{\"stage\":[\"exact_kernel_name\"]}']",
            f"{command} --experiment <id>")

    def __call__(self, directory):
        # Poll only a fixed, regular-file mailbox; never resolve caller-supplied paths.
        for path in sorted(self.root.glob("*.request.json"))[:16]:
            response = path.with_name(path.name.replace(".request.json", ".response.json"))
            if response.exists() or path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_size > 8192:
                value = dict(available=False, reason="request_too_large")
            else:
                try:
                    value = self.service.query(json.loads(path.read_text()))
                except (ValueError, OSError):
                    value = dict(available=False, reason="invalid_request")
            # Publish complete JSON atomically, readable by the isolated Agent
            # even when the platform's production umask is 077.
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.root,
                                                 prefix=".response-", delete=False) as stream:
                    temporary = Path(stream.name)
                    stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False))
                    stream.flush()
                    os.fchmod(stream.fileno(), 0o400)
                    if self.uid is not None:
                        os.fchown(stream.fileno(), self.uid, self.uid)
                os.replace(temporary, response)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
