"""nomaddevs Anim Bridge for Blender: a local MCP server with a fixed list of tools.

Open the sidebar of the 3D viewport (N), tab "nomaddevs", and press Start.
"""

import os

import bpy

from . import bridge

bl_info = {
    "name": "nomaddevs Anim Bridge",
    "author": "Alex Glonti and Viktoria Glonti",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "3D Viewport > Sidebar > nomaddevs",
    "description": "Local MCP server (127.0.0.1) with fixed tools for asset checks, cleanup, baking and FBX/OBJ exchange",
    "category": "Import-Export",
}


class NOMADDEVS_OT_bridge_start(bpy.types.Operator):
    bl_idname = "nomaddevs_bridge.start"
    bl_label = "Start"
    bl_description = "Start the local MCP server on 127.0.0.1"

    def execute(self, _context):
        try:
            address = bridge.start()
        except OSError as problem:
            self.report({"ERROR"}, "Could not start on port %d: %s" % (bridge.PORT, problem))
            return {"CANCELLED"}
        self.report({"INFO"}, "nomaddevs Anim Bridge is running at %s" % address)
        return {"FINISHED"}


class NOMADDEVS_OT_bridge_stop(bpy.types.Operator):
    bl_idname = "nomaddevs_bridge.stop"
    bl_label = "Stop"
    bl_description = "Stop the local MCP server"

    def execute(self, _context):
        bridge.stop()
        self.report({"INFO"}, "nomaddevs Anim Bridge stopped")
        return {"FINISHED"}


class NOMADDEVS_PT_bridge(bpy.types.Panel):
    bl_idname = "NOMADDEVS_PT_bridge"
    bl_label = "nomaddevs Anim Bridge"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "nomaddevs"

    def draw(self, _context):
        layout = self.layout
        if bridge.running():
            layout.label(text="Running", icon="CHECKMARK")
            layout.label(text=bridge.url())
            layout.label(text="%d tools" % bridge.tool_count())
            layout.operator(NOMADDEVS_OT_bridge_stop.bl_idname, icon="PAUSE")
        else:
            layout.label(text="Stopped", icon="X")
            layout.operator(NOMADDEVS_OT_bridge_start.bl_idname, icon="PLAY")
        layout.label(text="This computer only (127.0.0.1)")


_CLASSES = (NOMADDEVS_OT_bridge_start, NOMADDEVS_OT_bridge_stop, NOMADDEVS_PT_bridge)


def _autostart():
    try:
        bridge.start()
    except Exception as problem:
        print("nomaddevs Anim Bridge could not start: %s" % problem)
    return None


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    # Off unless the user sets this variable before starting Blender.
    if os.environ.get("NOMADDEVS_BRIDGE_AUTOSTART") == "1":
        bpy.app.timers.register(_autostart, first_interval=1.0)


def unregister():
    bridge.stop()
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
