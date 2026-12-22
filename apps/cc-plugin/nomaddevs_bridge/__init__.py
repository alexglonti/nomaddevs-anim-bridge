"""nomaddevs Anim Bridge core: a small, fixed-tool MCP server over localhost HTTP.

This package is shared by every app bridge (iClone, Character Creator,
Blender). The copy under ``shared/nomaddevs_bridge`` is the source of truth;
``scripts/sync_shared.py`` copies it into each app folder.

It uses the Python standard library only and runs on Python 3.8+.
"""

__version__ = "0.1.0"

from .toolset import Tool, ToolError, ToolSet  # noqa: F401
from .protocol import Protocol  # noqa: F401
from .httpd import BridgeServer  # noqa: F401
