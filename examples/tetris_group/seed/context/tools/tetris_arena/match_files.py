"""Serialize and publish Tetris training records."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(
        "utf-8"
    )


def digest(value):
    return hashlib.sha256(value).hexdigest()


def publish(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(content)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write(path, value):
    publish(path, encode(value))
