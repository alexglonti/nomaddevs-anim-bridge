"""Helpers shared by the Blender tools."""

import contextlib
import math
import os

import bpy

from ..nomaddevs_bridge import ToolError

OBJECT = {"type": "string", "maxLength": 200}
PATH = {"type": "string", "maxLength": 400, "required": True}


def rounded(values, digits=4):
    return [round(float(value), digits) for value in values]


def degrees(values):
    return [round(math.degrees(value), 3) for value in values]


def find_object(name, kind=None):
    """The object with this name, or the active object when no name is given."""
    if name:
        found = bpy.data.objects.get(name)
        if found is None:
            raise ToolError("No object named '%s'; call list_objects for the names" % name)
    else:
        found = bpy.context.view_layer.objects.active
        if found is None:
            raise ToolError("No object name was given and there is no active object")
    if kind and found.type != kind:
        raise ToolError("'%s' is a %s object, this tool needs a %s object" % (found.name, found.type.lower(), kind.lower()))
    return found


def mesh_object(name):
    """A mesh object that is in Object Mode, so its mesh data is current."""
    found = find_object(name, "MESH")
    if found.mode != "OBJECT":
        raise ToolError("'%s' is in %s mode; switch Blender to Object Mode first" % (found.name, found.mode.title()))
    return found


def input_file(path, extensions):
    path = os.path.normpath(path)
    if not os.path.isabs(path):
        raise ToolError("'path' must be an absolute path")
    if os.path.splitext(path)[1].lower() not in extensions:
        raise ToolError("The file name must end in %s" % " or ".join(extensions))
    if not os.path.isfile(path):
        raise ToolError("There is no file at %s" % path)
    return path


def output_file(path, extensions):
    path = os.path.normpath(path)
    if not os.path.isabs(path):
        raise ToolError("'path' must be an absolute path")
    if os.path.splitext(path)[1].lower() not in extensions:
        raise ToolError("The file name must end in %s" % " or ".join(extensions))
    if not os.path.isdir(os.path.dirname(path)):
        raise ToolError("The folder does not exist: %s" % os.path.dirname(path))
    if os.path.exists(path):
        raise ToolError("The file already exists and will not be overwritten: %s" % path)
    return path


def _view3d():
    """A window and 3D viewport for operators that need them (none in background mode)."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                for region in area.regions:
                    if region.type == "WINDOW":
                        return {"window": window, "screen": window.screen, "area": area, "region": region}
    return {}


def call(operator, **arguments):
    """Call one Blender operator and raise ToolError unless it finished."""
    try:
        with bpy.context.temp_override(**_view3d()):
            result = operator(**arguments)
    except RuntimeError as problem:
        lines = [line.strip() for line in str(problem).splitlines() if line.strip()]
        raise ToolError("Blender refused: %s" % (lines[-1] if lines else "unknown reason"))
    if "FINISHED" not in result:
        raise ToolError("Blender did not finish the operation (%s)" % ", ".join(sorted(result)))
    return result


@contextlib.contextmanager
def selection(objects, active):
    """Select exactly these objects for an operator, then put the user's selection back."""
    layer = bpy.context.view_layer
    for item in objects:
        if layer.objects.get(item.name) is None:
            raise ToolError("'%s' is not in the current view layer" % item.name)
        if not item.visible_get():
            raise ToolError("'%s' is hidden; unhide it first" % item.name)
    before = [item.name for item in layer.objects if item.select_get()]
    before_active = layer.objects.active.name if layer.objects.active else None
    for item in layer.objects:
        item.select_set(False)
    for item in objects:
        item.select_set(True)
    layer.objects.active = active
    try:
        yield
    finally:
        for item in layer.objects:
            item.select_set(item.name in before)
        layer.objects.active = layer.objects.get(before_active) if before_active else None


def triangle_count(mesh):
    return sum(len(polygon.vertices) - 2 for polygon in mesh.polygons)
