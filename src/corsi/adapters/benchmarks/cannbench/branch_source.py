# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read isolated source branches without following links."""

import os
import stat
from pathlib import Path

from corsi.contracts.models import validate_relative_path


def read_branch(root, branch, max_bytes):
    """Open from directory descriptors so branch edits cannot redirect platform reads."""
    files = {}
    remaining = max_bytes
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(root, directory_flags)
    try:
        branch_fd = os.open(branch, directory_flags, dir_fd=root_fd)
        try:
            for folder, dirs, names, descriptor in os.fwalk(".", dir_fd=branch_fd):
                for name in dirs:
                    mode = os.stat(name, dir_fd=descriptor, follow_symlinks=False).st_mode
                    if not stat.S_ISDIR(mode):
                        raise ValueError("Branch contains a non-directory entry")
                for name in names:
                    relative = (Path(folder) / name).as_posix()
                    validate_relative_path(relative)
                    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                    with os.fdopen(os.open(name, flags, dir_fd=descriptor), "rb") as stream:
                        info = os.fstat(stream.fileno())
                        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                            raise ValueError("Branch contains a non-regular or linked file")
                        data = stream.read(remaining + 1)
                    remaining -= len(data)
                    if remaining < 0:
                        raise ValueError("Branch exceeds source size limit")
                    files[relative] = data
        finally:
            os.close(branch_fd)
    finally:
        os.close(root_fd)
    return files

