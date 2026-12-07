"""Compatibility import for the relocated adapters.workers.continuous_session.drivers.jiuwenswarm module."""

import sys
from importlib import import_module

sys.modules[__name__] = import_module("adapters.workers.continuous_session.drivers.jiuwenswarm")
