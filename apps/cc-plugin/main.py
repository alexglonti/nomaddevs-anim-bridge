"""nomaddevs Anim Bridge: Character Creator 4 plugin.

Adds "Plugins > nomaddevs Anim Bridge" to Character Creator. The window starts and
stops a local MCP server (http://127.0.0.1:8767/mcp) that exposes a fixed list
of character tools. See the repository README for the safety rules.
"""

import os
import sys

rl_plugin_info = {"ap": "CC", "ap_version": "4.0"}

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:  # some script loaders do not define __file__
    _HERE = os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import rl_app  # noqa: E402

rl_app.configure(
    folder=_HERE,
    app_name="Character Creator 4",
    server_name="nomaddevs-anim-bridge-cc",
    port=8767,
    tools_package="cc_tools",
    instructions=(
        "Tools for the character that is open in Character Creator 4 on this "
        "computer. Shaping sliders are addressed by the id that "
        "list_shaping_sliders returns. Tools that change the character say so in "
        "their description; nothing here saves or opens a project."
    ),
)


def initialize_plugin():
    """Called by Character Creator when it loads the plugin from Bin64/OpenPlugin."""
    rl_app.initialize_plugin()


def run_script():
    """Called by Character Creator for Script > Load Python."""
    rl_app.run_script()
