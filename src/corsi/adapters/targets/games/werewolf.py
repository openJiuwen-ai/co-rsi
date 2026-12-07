"""Compatibility import for the relocated adapters.targets.games.werewolf module."""

import sys
from importlib import import_module

sys.modules[__name__] = import_module("adapters.targets.games.werewolf")
