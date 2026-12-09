"""Compatibility import for CANN execution transport."""
import sys
from importlib import import_module

sys.modules[__name__] = import_module("adapters.targets.cannbench.client")
