# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Command-line entry point for tuning a fixed CANNBench operator."""

if __package__:
    from .src import optimize_operator as _impl
else:
    from src import optimize_operator as _impl

DEFAULT_MIN_RELATIVE_GAIN = _impl.DEFAULT_MIN_RELATIVE_GAIN
build_recipe = _impl.build_recipe
export_product = _impl.export_product
main = _impl.main
prepare_seed = _impl.prepare_seed

if __name__ == "__main__":
    raise SystemExit(main())
