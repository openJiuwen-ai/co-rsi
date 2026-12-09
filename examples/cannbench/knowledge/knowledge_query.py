# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read-only search of the curated 950DT Ascend C card catalogue."""

import argparse
import json
import re
import sys
from pathlib import Path


def read(root, name):
    """Read a UTF-8 document strictly inside the prepared bundle."""
    if not isinstance(name, str) or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("Expected a bundle-relative knowledge path")
    root = Path(root).resolve()
    path = (root / name).resolve()
    if root not in path.parents:
        raise ValueError("Expected a bundle-relative knowledge path")
    if path.suffix.lower() not in {".md", ".json", ".yaml", ".yml", ".ini", ".csv", ".txt"}:
        raise ValueError("Expected a reading resource")
    return path.read_bytes().decode("utf-8")


def search(root, query, limit=8):
    if not isinstance(query, str):
        raise ValueError("query must be a string")
    root = Path(root)
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    terms = re.findall(r"[\w]+", query.lower())
    if not terms:
        raise ValueError("Provide an API identifier or mechanism")
    rows = []
    for row in json.loads((root / "knowledge-catalog.json").read_text(encoding="utf-8")):
        title = str(row["title"]).lower()
        body = read(root, row["path"]).lower()
        score = sum(
            8 * (term in title) + 2 * (term in row["path"].lower()) + (term in body)
            for term in terms
        )
        if score:
            rows.append(dict(row, score=score))
    rows.sort(key=lambda row: (-row["score"], row["path"]))
    return dict(
        target="Ascend950DT",
        backend="Ascend C",
        results=rows[:limit],
        matches=len(rows),
        note=(
            "Read full cards and verify SDK/DT applicability. 950 family and agnostic "
            "are not DT measurements. Zero matches does not prove absence."
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.limit <= 50:
        parser.error("limit must be between 1 and 50")
    sys.stdout.write(json.dumps(search(args.root, args.query, args.limit), ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
