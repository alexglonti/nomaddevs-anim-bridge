"""nomaddevs Anim Bridge: iClone 8 plugin.

Adds "Plugins > nomaddevs Anim Bridge" to iClone. The window starts and stops a
local MCP server (http://127.0.0.1:8766/mcp) that exposes a fixed list of
animation tools. See the repository README for the safety rules.
"""

import os
import sys

rl_plugin_info = {"ap": "iClone", "ap_version": "8.0"}

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:  # some script loaders do not define __file__
    _HERE = os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import rl_app  # noqa: E402

rl_app.configure(
    folder=_HERE,
    app_name="iClone 8",
    server_name="nomaddevs-anim-bridge-iclone",
    port=8766,
    tools_package="ic_tools",
    instructions=(
        "Tools for the iClone 8 scene that is open on this computer. Frames are "
        "timeline frame numbers. Positions are in centimetres and rotations in "
        "degrees. Tools that change the scene say so in their description; nothing "
        "here saves or opens a project."
    ),
)


def initialize_plugin():
    """Called by iClone when it loads the plugin from Bin64/OpenPlugin."""
    rl_app.initialize_plugin()


def run_script():
    """Called by iClone for Script > Load Python."""
    rl_app.run_script()
