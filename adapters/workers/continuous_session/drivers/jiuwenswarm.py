"""Archived native session driver import."""

import sys
from importlib import import_module

sys.modules[__name__] = import_module("adapters.workers.jiuwenswarm.session")
