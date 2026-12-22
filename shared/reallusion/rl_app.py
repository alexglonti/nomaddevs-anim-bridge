"""The part of a Reallusion plugin (iClone, Character Creator) that is the same
for both: the bridge window, the menu entry, and starting and stopping the server.

Each plugin's main.py calls configure() once and then forwards iClone's or
Character Creator's entry points (initialize_plugin, run_script) to this module.
The copy under ``shared/reallusion`` is the source of truth;
``scripts/sync_shared.py`` copies it into each plugin folder.
"""

import importlib
import os

try:
    import RLPy
    from PySide2 import QtWidgets
    from shiboken2 import wrapInstance
    _IN_APP = True
except ImportError:
    RLPy = None
    _IN_APP = False

_config = {}
_state = {"server": None, "dialog": None, "status": None, "keep": [], "watch": None}


def configure(folder, app_name, server_name, port, tools_package, instructions):
    """Describe the plugin. ``tools_package`` is a package inside ``folder`` that
    defines MODULES (tool modules) and HELPERS (modules they share)."""
    _config.update(
        folder=folder,
        app_name=app_name,
        server_name=server_name,
        port=int(port),
        tools_package=tools_package,
        instructions=instructions,
        menu_title="nomaddevs Anim Bridge",
        menu_object_name="nomaddevs_anim_bridge_menu",
    )


def _dev_mode():
    return os.environ.get("NOMADDEVS_BRIDGE_DEV") == "1"


def build_toolset(reload_modules=False, include_scratch=False):
    """Import the plugin's tool modules and let each register its tools."""
    from nomaddevs_bridge import ToolSet
    package_name = _config["tools_package"]
    package = importlib.import_module(package_name)
    if reload_modules:
        package = importlib.reload(package)
    names = list(package.MODULES)
    if include_scratch and os.path.isfile(os.path.join(_config["folder"], package_name, "_scratch.py")):
        names.append("_scratch")  # local experiments, never committed
    if reload_modules:
        for helper in package.HELPERS:
            importlib.reload(importlib.import_module("%s.%s" % (package_name, helper)))
    toolset = ToolSet()
    for name in names:
        module = importlib.import_module("%s.%s" % (package_name, name))
        if reload_modules:
            module = importlib.reload(module)
        module.register(toolset)
    return toolset


def _build_protocol():
    import nomaddevs_bridge
    import rl_pump
    toolset = build_toolset(reload_modules=_dev_mode(), include_scratch=_dev_mode())
    return nomaddevs_bridge.Protocol(toolset, _config["server_name"], nomaddevs_bridge.__version__, rl_pump.run, _config["instructions"])


def start_server():
    """Start the bridge and return its URL. Call on the main thread."""
    import nomaddevs_bridge
    import rl_pump
    if _state["server"] is not None:
        return _state["server"].url
    rl_pump.start()
    try:
        server = nomaddevs_bridge.BridgeServer(_build_protocol(), _config["port"])
        url = server.start()
    except Exception:
        rl_pump.stop()
        raise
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

    Only active when the environment variable NOMADDEVS_BRIDGE_DEV is 1. It reloads
    this plugin's own tool files; it never runs code received over HTTP.
    """
    import time
    import rl_pump
    folder = os.path.join(_config["folder"], _config["tools_package"])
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
            print("nomaddevs-anim-bridge: tools reloaded (%d)" % len(server.protocol.toolset))
        except Exception as problem:
            print("nomaddevs-anim-bridge: reload failed, keeping the old tools: %r" % (problem,))

    _state["watch"] = check
    rl_pump.add_tick_hook(check)


def _set_status(text):
    if _state["status"] is not None:
        _state["status"].setText(text)


def _require_app():
    if not _IN_APP:
        raise RuntimeError("This plugin must be loaded inside %s" % _config.get("app_name", "the application"))


if _IN_APP:
    class _DialogEvents(RLPy.RDialogCallback):
        def __init__(self):
            RLPy.RDialogCallback.__init__(self)

        def OnDialogClose(self):
            # Closing the window only hides it; the server keeps its state.
            return True


def show_window():
    _require_app()
    if _state["dialog"] is not None:
        _state["dialog"].Show()
        return
    rl_dialog = RLPy.RUi.CreateRDialog()
    rl_dialog.SetWindowTitle(_config["menu_title"])
    events = _DialogEvents()
    rl_dialog.RegisterEventCallback(events)
    _state["keep"].extend([rl_dialog, events])
    window = wrapInstance(int(rl_dialog.GetWindow()), QtWidgets.QDialog)
    layout = window.layout()

    intro = QtWidgets.QLabel(
        "Local MCP server for %s.\n"
        "Address: http://127.0.0.1:%d/mcp\n"
        "Only programs on this computer can connect.\n"
        "Requests from web pages are refused." % (_config["app_name"], _config["port"])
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
    """Entry point used when the application loads the plugin from Bin64/OpenPlugin."""
    _require_app()
    main_window = wrapInstance(int(RLPy.RUi.GetMainWindow()), QtWidgets.QMainWindow)
    menu = main_window.menuBar().findChild(QtWidgets.QMenu, _config["menu_object_name"])
    if menu is None:
        menu = wrapInstance(int(RLPy.RUi.AddMenu(_config["menu_title"], RLPy.EMenu_Plugins)), QtWidgets.QMenu)
        menu.setObjectName(_config["menu_object_name"])
        action = menu.addAction("Open the bridge window")
        action.triggered.connect(show_window)
        _state["keep"].extend([menu, action])
    if os.environ.get("NOMADDEVS_BRIDGE_AUTOSTART") == "1":
        try:
            print("nomaddevs-anim-bridge: started at %s" % start_server())
        except Exception as problem:
            print("nomaddevs-anim-bridge: autostart failed: %r" % (problem,))


def run_script():
    """Entry point used for Script > Load Python."""
    initialize_plugin()
    if _state["server"] is None:
        show_window()
