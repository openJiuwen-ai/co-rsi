"""Compatibility import for the relocated adapters.targets.cannbench.cannforge module."""

import sys
from importlib import import_module

sys.modules[__name__] = import_module("adapters.targets.cannbench.cannforge")
