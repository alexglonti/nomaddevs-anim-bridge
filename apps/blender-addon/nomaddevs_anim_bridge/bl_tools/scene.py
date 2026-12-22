"""Read the open Blender file."""

import bpy

from . import common

TYPES = ["MESH", "ARMATURE", "EMPTY", "CAMERA", "LIGHT", "CURVE"]


def _describe(item):
    data = {
        "name": item.name,
        "type": item.type,
        "parent": item.parent.name if item.parent else None,
        "location": common.rounded(item.location),
        "rotation_degrees": common.degrees(item.rotation_euler),
        "scale": common.rounded(item.scale),
        "dimensions": common.rounded(item.dimensions),
        "visible": bool(item.visible_get()),
    }
    if item.type == "MESH":
        data["vertices"] = len(item.data.vertices)
        data["triangles"] = common.triangle_count(item.data)
    if item.type == "ARMATURE":
        data["bones"] = len(item.data.bones)
    return data


def register(tools):
    @tools.tool("get_scene_info", "Blender version, the open file, units, frame range, object counts by type, the active object and the selection.")
    def get_scene_info(_args):
        scene = bpy.context.scene
        counts = {}
        for item in scene.objects:
            counts[item.type] = counts.get(item.type, 0) + 1
        layer = bpy.context.view_layer
        return {
            "application": "Blender %s" % bpy.app.version_string,
            "file_path": bpy.data.filepath,
            "scene": scene.name,
            "unit_system": scene.unit_settings.system,
            "unit_scale": round(scene.unit_settings.scale_length, 6),
            "fps": scene.render.fps,
            "start_frame": scene.frame_start,
            "end_frame": scene.frame_end,
            "current_frame": scene.frame_current,
            "object_counts": counts,
            "active": layer.objects.active.name if layer.objects.active else None,
            "selected": [item.name for item in layer.objects if item.select_get()],
        }

    @tools.tool(
        "list_objects",
        "Objects of the scene with type, parent, transform and size in metres. Meshes carry vertex and triangle counts, armatures a bone count.",
        {
            "type": {"type": "string", "enum": TYPES},
            "offset": {"type": "integer", "minimum": 0},
            "limit": {"type": "integer", "minimum": 1, "maximum": 500},
        },
    )
    def list_objects(args):
        items = [item for item in bpy.context.scene.objects if not args.get("type") or item.type == args["type"]]
        offset, limit = args.get("offset", 0), args.get("limit", 100)
        page = items[offset:offset + limit]
        return {"total": len(items), "offset": offset, "returned": len(page), "objects": [_describe(item) for item in page]}
