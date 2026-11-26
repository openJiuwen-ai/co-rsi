# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import base64
import io
import tarfile

import pytest

from corsi.substrate.sandbox.payload import decode_files, pack_files, relative_path, unpack_files


@pytest.mark.parametrize(
    "name", ["/etc/passwd", "../escape", "a/../b", "C:/data", "a\\b", "a//b", "./file", "file\x00"]
)
def test_rejects_nonportable_and_escaping_paths(name):
    with pytest.raises(ValueError):
        relative_path(name)


def test_round_trip_regular_files_without_host_extraction():
    files = {"source/main.py": base64.b64encode(b"print(1)").decode()}
    result = unpack_files(pack_files(files), "task")
    assert decode_files(result) == {"task/source/main.py": b"print(1)"}


@pytest.mark.parametrize("kind", [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.CHRTYPE])
def test_rejects_result_links_and_special_files(kind):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        member = tarfile.TarInfo("task/result")
        member.type, member.linkname = kind, "/etc/passwd"
        archive.addfile(member)
    with pytest.raises(ValueError, match="regular"):
        unpack_files(stream.getvalue(), "task")


def test_rejects_foreign_archive_root():
    with pytest.raises(ValueError, match="escaped"):
        unpack_files(pack_files({"file": ""}), "other")
