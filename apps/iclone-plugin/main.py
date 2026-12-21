"""AWN Anim Bridge: iClone 8 plugin.

Adds "Plugins > AWN Anim Bridge" to iClone. The window starts and stops a
local MCP server (http://127.0.0.1:8766/mcp) that exposes a fixed list of
animation tools. See the repository README for the safety rules.
"""

import os
import sys

rl_plugin_info = {"ap": "iClone", "ap_version": "8.0"}

SERVER_NAME = "awn-anim-bridge-iclone"
PORT = 8766
MENU_TITLE = "AWN Anim Bridge"
MENU_OBJECT_NAME = "awn_anim_bridge_menu"

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:  # some script loaders do not define __file__
    _HERE = os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    import RLPy
    from PySide2 import QtWidgets
    from shiboken2 import wrapInstance
    _IN_APP = True
except ImportError:
    RLPy = None
    _IN_APP = False

_state = {"server": None, "dialog": None, "status": None, "keep": [], "watch": None}

_INSTRUCTIONS = (
    "Tools for the iClone 8 scene that is open on this computer. Frames are "
    "timeline frame numbers. Positions are in centimetres and rotations in "
    "degrees. Tools that change the scene say so in their description; nothing "
    "here saves or opens a project."
)


def _dev_mode():
    return os.environ.get("AWN_BRIDGE_DEV") == "1"


def _build_protocol():
    import awn_bridge
    import ic_tools
    import rl_pump
    if _dev_mode():
        import importlib
        importlib.reload(ic_tools)
    toolset = ic_tools.build_toolset(reload_modules=True, include_scratch=_dev_mode())
    return awn_bridge.Protocol(toolset, SERVER_NAME, awn_bridge.__version__, rl_pump.run, _INSTRUCTIONS)


def start_server():
    """Start the bridge and return its URL. Call on the main thread."""
    import awn_bridge
    import rl_pump
    if _state["server"] is not None:
        return _state["server"].url
    rl_pump.start()
    server = awn_bridge.BridgeServer(_build_protocol(), PORT)
    url = server.start()
    _state["server"] = server
    if _dev_mode():
        _start_dev_watch()
    return url


def stop_server():
    """Stop the bridge. Returns False when it was not running."""
    import rl_pump
    server, _state["server"] = _state["server"], None
    if _state["watch"] is not None:
        rl_pump.remove_tick_hook(_state["watch"])
        _state["watch"] = None
    if server is None:
        return False
    server.stop()
    rl_pump.stop()
    return True


def _start_dev_watch():
    """Development aid: rebuild the tool list when a tool file changes on disk.

    Only active when the environment variable AWN_BRIDGE_DEV is 1. It reloads
    this plugin's own tool files; it never runs code received over HTTP.
    """
    import time
    import rl_pump
    folder = os.path.join(_HERE, "ic_tools")
    seen = {"stamp": None, "next": 0.0}

    def stamp():
        total = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".py"):
                total.append((name, os.path.getmtime(os.path.join(folder, name))))
        return tuple(total)

    seen["stamp"] = stamp()

    def check():
        now = time.time()
        if now < seen["next"]:
            return
        seen["next"] = now + 1.0
        current = stamp()
        if current == seen["stamp"]:
            return
        seen["stamp"] = current
        server = _state["server"]
        if server is None:
            return
        try:
            server.protocol.toolset = _build_protocol().toolset
            print("awn-anim-bridge: tools reloaded (%d)" % len(server.protocol.toolset))
        except Exception as problem:
            print("awn-anim-bridge: reload failed, keeping the old tools: %r" % (problem,))

    _state["watch"] = check
    rl_pump.add_tick_hook(check)


def _set_status(text):
    if _state["status"] is not None:
        _state["status"].setText(text)


if _IN_APP:
    class _DialogEvents(RLPy.RDialogCallback):
        def __init__(self):
            RLPy.RDialogCallback.__init__(self)

        def OnDialogClose(self):
            # Closing the window only hides it; the server keeps its state.
            return True


def show_window():
    if not _IN_APP:
        raise RuntimeError("This plugin must be loaded inside iClone 8")
    if _state["dialog"] is not None:
        _state["dialog"].Show()
        return
    rl_dialog = RLPy.RUi.CreateRDialog()
    rl_dialog.SetWindowTitle(MENU_TITLE)
    events = _DialogEvents()
    rl_dialog.RegisterEventCallback(events)
    _state["keep"].extend([rl_dialog, events])
    window = wrapInstance(int(rl_dialog.GetWindow()), QtWidgets.QDialog)
    layout = window.layout()

    intro = QtWidgets.QLabel(
        "Local MCP server for iClone 8.\n"
        "Address: http://127.0.0.1:%d/mcp\n"
        "Only programs on this computer can connect.\n"
        "Requests from web pages are refused." % PORT
    )
    status = QtWidgets.QLabel()
    start_button = QtWidgets.QPushButton("Start")
    stop_button = QtWidgets.QPushButton("Stop")
    for widget in (intro, status, start_button, stop_button):
        layout.addWidget(widget)
    _state["status"] = status
    _state["keep"].extend([window, intro, status, start_button, stop_button])

    def refresh():
        server = _state["server"]
        if server is None:
            _set_status("Status: stopped")
        else:
            _set_status("Status: running, %d tools, %s" % (server.tool_count, server.url))
        start_button.setEnabled(server is None)
        stop_button.setEnabled(server is not None)

    def on_start():
        try:
            start_server()
            refresh()
        except Exception as problem:
            _set_status("Status: could not start: %s" % problem)

    def on_stop():
        stop_server()
        refresh()

    start_button.clicked.connect(on_start)
    stop_button.clicked.connect(on_stop)
    _state["keep"].extend([refresh, on_start, on_stop])
    refresh()
    _state["dialog"] = rl_dialog
    rl_dialog.Show()


def initialize_plugin():
    """Called by iClone when it loads the plugin from Bin64/OpenPlugin."""
    if not _IN_APP:
        raise RuntimeError("This plugin must be loaded inside iClone 8")
    main_window = wrapInstance(int(RLPy.RUi.GetMainWindow()), QtWidgets.QMainWindow)
    menu = main_window.menuBar().findChild(QtWidgets.QMenu, MENU_OBJECT_NAME)
    if menu is None:
        menu = wrapInstance(int(RLPy.RUi.AddMenu(MENU_TITLE, RLPy.EMenu_Plugins)), QtWidgets.QMenu)
        menu.setObjectName(MENU_OBJECT_NAME)
        action = menu.addAction("Open the bridge window")
        action.triggered.connect(show_window)
        _state["keep"].extend([menu, action])
    if os.environ.get("AWN_BRIDGE_AUTOSTART") == "1":
        try:
            print("awn-anim-bridge: started at %s" % start_server())
        except Exception as problem:
            print("awn-anim-bridge: autostart failed: %r" % (problem,))


def run_script():
    """Called by iClone for Script > Load Python."""
    initialize_plugin()
    if _state["server"] is None:
        show_window()
