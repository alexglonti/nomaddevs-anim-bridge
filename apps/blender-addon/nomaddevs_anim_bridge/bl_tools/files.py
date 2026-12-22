"""FBX and OBJ import and export."""

import os

import bpy

from . import common
from ..nomaddevs_bridge import ToolError

# Fixed option sets for Blender's FBX exporter. Every preset exports the chosen objects only.
FBX_PRESETS = {
    "plain": {},
    "cc_character": {"object_types": {"ARMATURE", "MESH"}, "bake_anim": False, "path_mode": "COPY", "embed_textures": True},
    "iclone_prop": {"object_types": {"MESH", "EMPTY"}, "bake_anim": False, "path_mode": "COPY", "embed_textures": True},
    "iclone_motion": {
        "object_types": {"ARMATURE", "MESH"}, "bake_anim": True, "bake_anim_use_all_actions": False,
        "bake_anim_use_nla_strips": False, "bake_anim_simplify_factor": 0.0, "path_mode": "COPY", "embed_textures": True,
    },
}
# OBJ carries no unit. Character Creator and iClone read OBJ numbers as centimetres.
OBJ_PRESETS = {"plain": 1.0, "reallusion": 100.0}

NAMES = {"type": "array", "maxItems": 200, "items": {"type": "string", "maxLength": 200}}


def _new_objects(before):
    return [item for item in bpy.data.objects if item.as_pointer() not in before]


def _report_new(path, before):
    created = _new_objects(before)
    return {
        "path": path,
        "imported": len(created),
        "objects": [{"name": item.name, "type": item.type, "dimensions": common.rounded(item.dimensions)} for item in created[:100]],
    }


def _targets(args):
    """Objects to export: the named ones, else the selection, plus their children when asked."""
    if args.get("objects"):
        chosen = [common.find_object(name) for name in args["objects"]]
    else:
        chosen = [item for item in bpy.context.view_layer.objects if item.select_get()]
    if not chosen:
        raise ToolError("Nothing to export: give 'objects' or select something in Blender")
    if args.get("include_children", True):
        for item in list(chosen):
            for child in item.children_recursive:
                if child not in chosen:
                    chosen.append(child)
    return chosen


def register(tools):
    @tools.tool(
        "import_fbx",
        "Import an FBX file into the open scene. 'path' is an absolute path to a .fbx file on this computer. Returns the new objects.",
        {
            "path": common.PATH,
            "import_animation": {"type": "boolean"},
            "automatic_bone_orientation": {"type": "boolean"},
        },
        changes_scene=True,
    )
    def import_fbx(args):
        path = common.input_file(args["path"], (".fbx",))
        before = set(item.as_pointer() for item in bpy.data.objects)
        common.call(
            bpy.ops.import_scene.fbx,
            filepath=path,
            use_anim=bool(args.get("import_animation", True)),
            automatic_bone_orientation=bool(args.get("automatic_bone_orientation", False)),
        )
        return _report_new(path, before)

    @tools.tool(
        "import_obj",
        "Import an OBJ file into the open scene. 'path' is an absolute path to a .obj file on this computer. "
        "'scale' multiplies the numbers in the file (use 0.01 for a file written in centimetres). Returns the new objects.",
        {"path": common.PATH, "scale": {"type": "number", "minimum": 0.0001, "maximum": 10000}},
        changes_scene=True,
    )
    def import_obj(args):
        path = common.input_file(args["path"], (".obj",))
        before = set(item.as_pointer() for item in bpy.data.objects)
        common.call(bpy.ops.wm.obj_import, filepath=path, global_scale=float(args.get("scale", 1.0)))
        return _report_new(path, before)

    @tools.tool(
        "export_fbx",
        "Export objects as an FBX file. 'objects' are object names (default: the selection); their children are included unless "
        "include_children is false. 'preset' is plain, cc_character (armature and meshes, no animation, textures embedded), "
        "iclone_prop (meshes, textures embedded) or iclone_motion (armature with baked animation). 'path' must be an absolute "
        "path ending in .fbx in an existing folder and must not exist yet. Without confirm=true nothing is written.",
        {
            "path": common.PATH,
            "confirm": {"type": "boolean"},
            "preset": {"type": "string", "enum": sorted(FBX_PRESETS)},
            "objects": NAMES,
            "include_children": {"type": "boolean"},
        },
        changes_scene=True,
    )
    def export_fbx(args):
        path = common.output_file(args["path"], (".fbx",))
        preset = args.get("preset", "plain")
        chosen = _targets(args)
        plan = {"path": path, "preset": preset, "objects": [item.name for item in chosen]}
        if not args.get("confirm"):
            plan.update(exported=False, note="Nothing was written. Call again with confirm=true to export.")
            return plan
        options = {"filepath": path, "use_selection": True, "add_leaf_bones": False}
        options.update(FBX_PRESETS[preset])
        with common.selection(chosen, chosen[0]):
            common.call(bpy.ops.export_scene.fbx, **options)
        if not os.path.isfile(path):
            raise ToolError("Blender reported success but wrote no file at %s" % path)
        plan.update(exported=True, bytes=os.path.getsize(path))
        return plan

    @tools.tool(
        "export_obj",
        "Export objects as an OBJ file (with a .mtl file next to it unless materials is false). 'objects' are object names "
        "(default: the selection). 'preset' is plain (metres) or reallusion (numbers in centimetres, as Character Creator and "
        "iClone expect). 'path' must be an absolute path ending in .obj in an existing folder and must not exist yet. "
        "Without confirm=true nothing is written.",
        {
            "path": common.PATH,
            "confirm": {"type": "boolean"},
            "preset": {"type": "string", "enum": sorted(OBJ_PRESETS)},
            "objects": NAMES,
            "include_children": {"type": "boolean"},
            "apply_modifiers": {"type": "boolean"},
            "materials": {"type": "boolean"},
        },
        changes_scene=True,
    )
    def export_obj(args):
        path = common.output_file(args["path"], (".obj",))
        preset = args.get("preset", "plain")
        materials = bool(args.get("materials", True))
        material_file = os.path.splitext(path)[0] + ".mtl"
        if materials and os.path.exists(material_file):
            raise ToolError("The file already exists and will not be overwritten: %s" % material_file)
        chosen = [item for item in _targets(args) if item.type == "MESH"]
        if not chosen:
            raise ToolError("None of the chosen objects is a mesh")
        plan = {"path": path, "preset": preset, "objects": [item.name for item in chosen]}
        if not args.get("confirm"):
            plan.update(exported=False, note="Nothing was written. Call again with confirm=true to export.")
            return plan
        with common.selection(chosen, chosen[0]):
            common.call(
                bpy.ops.wm.obj_export,
                filepath=path,
                export_selected_objects=True,
                apply_modifiers=bool(args.get("apply_modifiers", True)),
                export_materials=materials,
                global_scale=OBJ_PRESETS[preset],
            )
        if not os.path.isfile(path):
            raise ToolError("Blender reported success but wrote no file at %s" % path)
        plan.update(exported=True, bytes=os.path.getsize(path))
        return plan
