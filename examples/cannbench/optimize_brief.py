# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Command-line entry point for evolving a CANNBench brief."""

if __package__:
    from .src import optimize_brief as _impl
else:
    from src import optimize_brief as _impl

OBJECTIVE_TEMPLATE = _impl.OBJECTIVE_TEMPLATE
OPERATORS = _impl.OPERATORS
_parser = _impl._parser
build_recipe = _impl.build_recipe
implementation = _impl.implementation
main = _impl.main

if __name__ == "__main__":
    raise SystemExit(main())
