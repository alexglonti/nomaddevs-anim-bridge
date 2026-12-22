"""Starts and stops the Blender bridge."""

import importlib

from . import nomaddevs_bridge, pump

PORT = 8768
SERVER_NAME = "nomaddevs-anim-bridge-blender"
INSTRUCTIONS = (
    "Tools for the Blender file that is open on this computer. Lengths are metres and angles are degrees. "
    "Read first (get_scene_info, list_objects, get_mesh_stats, check_rig, check_skin_weights, list_materials), "
    "then change. No tool saves or opens a .blend file. Tools that write files need confirm=true and never overwrite."
)

_state = {"server": None}


def build_toolset():
    """Import the tool modules and let each register its tools."""
    from . import bl_tools
    toolset = nomaddevs_bridge.ToolSet()
    for name in bl_tools.MODULES:
        importlib.import_module("%s.%s" % (bl_tools.__name__, name)).register(toolset)
    return toolset


def start():
    """Start the bridge and return its URL. Call on the main thread."""
    if _state["server"] is not None:
        return _state["server"].url
    pump.start()
    try:
        protocol = nomaddevs_bridge.Protocol(build_toolset(), SERVER_NAME, nomaddevs_bridge.__version__, pump.run, INSTRUCTIONS)
        server = nomaddevs_bridge.BridgeServer(protocol, PORT)
        url = server.start()
    except Exception:
        pump.stop()
        raise
    _state["server"] = server
    return url


def stop():
    """Stop the bridge. Returns False when it was not running."""
    server, _state["server"] = _state["server"], None
    if server is None:
        return False
    server.stop()
    pump.stop()
    return True


def running():
    return _state["server"] is not None


def url():
    return _state["server"].url if _state["server"] is not None else ""


def tool_count():
    return _state["server"].tool_count if _state["server"] is not None else 0
