"""The fixed tool list of the iClone bridge."""

import importlib
import os

MODULES = ("scene", "transform", "camera", "timeline", "motion", "bones", "face", "render")


def build_toolset(reload_modules=False, include_scratch=False):
    from awn_bridge import ToolSet
    toolset = ToolSet()
    names = list(MODULES)
    if include_scratch and os.path.isfile(os.path.join(os.path.dirname(__file__), "_scratch.py")):
        names.append("_scratch")  # local experiments, never committed
    if reload_modules:
        for helper in ("rl", "ikmath"):
            importlib.reload(importlib.import_module("ic_tools." + helper))
    for name in names:
        module = importlib.import_module("ic_tools." + name)
        if reload_modules:
            module = importlib.reload(module)
        module.register(toolset)
    return toolset
