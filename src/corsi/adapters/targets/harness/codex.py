"""Compatibility import for the relocated adapters.targets.harness.codex module."""

import sys
from importlib import import_module

sys.modules[__name__] = import_module("adapters.targets.harness.codex")
