# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Command-line entry point for grading an existing operator project."""

if __package__:
    from .src import grade_project as _impl
else:
    from src import grade_project as _impl

main = _impl.main

if __name__ == "__main__":
    main()
