"""Material checks and texture baking."""

import os

import bpy

from . import common
from ..nomaddevs_bridge import ToolError

# map name -> (Cycles bake type, colour data or not)
MAPS = {
    "base_color": ("DIFFUSE", True),
    "normal": ("NORMAL", False),
    "roughness": ("ROUGHNESS", False),
    "ao": ("AO", False),
    "emission": ("EMIT", True),
}
SIZES = [256, 512, 1024, 2048, 4096]


def _images(material):
    found = []
    if material.use_nodes and material.node_tree:
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image is not None:
                image = node.image
                path = bpy.path.abspath(image.filepath) if image.filepath else ""
                found.append({
                    "image": image.name,
                    "file": path,
                    "size": [image.size[0], image.size[1]],
                    "packed": image.packed_file is not None,
                    "file_missing": bool(path) and image.packed_file is None and not os.path.isfile(path),
                })
    return found


def _principled(material):
    if not (material.use_nodes and material.node_tree):
        return None
    for node in material.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            values = {}
            for key, name in (("base_color", "Base Color"), ("metallic", "Metallic"), ("roughness", "Roughness")):
                socket = node.inputs.get(name)
                if socket is None:
                    continue
                if socket.is_linked:
                    values[key] = "texture or node"
                elif key == "base_color":
                    values[key] = common.rounded(socket.default_value, 3)
                else:
                    values[key] = round(float(socket.default_value), 3)
            return values
    return None


def register(tools):
    @tools.tool(
        "list_materials",
        "Materials of one mesh object (default: the active object): slots, faces per slot, UV maps, the Principled values, "
        "and each image texture with its file, size and whether the file is missing. 'issues' lists what should be fixed.",
        {"object": common.OBJECT},
    )
    def list_materials(args):
        item = common.mesh_object(args.get("object"))
        faces = {}
        for polygon in item.data.polygons:
            faces[polygon.material_index] = faces.get(polygon.material_index, 0) + 1
        slots, issues = [], []
        for index, slot in enumerate(item.material_slots):
            material = slot.material
            entry = {"slot": index, "material": material.name if material else None, "faces": faces.get(index, 0)}
            if material is None:
                issues.append("Slot %d is empty" % index)
            else:
                entry["uses_nodes"] = bool(material.use_nodes)
                entry["principled"] = _principled(material)
                entry["images"] = _images(material)
                missing = [image["image"] for image in entry["images"] if image["file_missing"]]
                if missing:
                    issues.append("Material '%s' points at missing image files: %s" % (material.name, ", ".join(missing)))
                if entry["principled"] is None:
                    issues.append("Material '%s' has no Principled BSDF; exporters may write it as plain grey" % material.name)
            slots.append(entry)
        if not item.material_slots:
            issues.append("The object has no material")
        if not item.data.uv_layers:
            issues.append("The mesh has no UV map")
        return {"object": item.name, "uv_maps": [layer.name for layer in item.data.uv_layers], "slots": slots, "issues": issues}

    @tools.tool(
        "bake_textures",
        "Bake texture maps of a mesh object to PNG files with Cycles on the CPU. 'maps' is a list of base_color, normal, "
        "roughness, ao, emission. The object needs a UV map and node materials. With 'source' (another mesh object) the maps "
        "are baked from that high-detail object onto this one. Files are written as <folder>/<name>_<map>.png and never "
        "overwritten. The scene's materials are left as they were. Without confirm=true nothing is baked or written.",
        {
            "object": common.OBJECT,
            "maps": {"type": "array", "minItems": 1, "maxItems": 5, "items": {"type": "string", "enum": sorted(MAPS)}, "required": True},
            "folder": {"type": "string", "maxLength": 400, "required": True},
            "name": {"type": "string", "maxLength": 80},
            "size": {"type": "integer", "enum": SIZES},
            "samples": {"type": "integer", "minimum": 1, "maximum": 256},
            "margin": {"type": "integer", "minimum": 0, "maximum": 64},
            "source": common.OBJECT,
            "cage_extrusion": {"type": "number", "minimum": 0, "maximum": 10},
            "confirm": {"type": "boolean"},
        },
        changes_scene=True,
    )
    def bake_textures(args):
        item = common.mesh_object(args.get("object"))
        source = common.mesh_object(args["source"]) if args.get("source") else None
        if source is item:
            raise ToolError("'source' must be a different object")
        folder = os.path.normpath(args["folder"])
        if not os.path.isabs(folder) or not os.path.isdir(folder):
            raise ToolError("'folder' must be an absolute path to an existing folder")
        name = args.get("name") or item.name
        if any(char in name for char in '\\/:*?"<>|') or name.startswith("."):
            raise ToolError("'name' may not contain path characters")
        maps = list(dict.fromkeys(args["maps"]))
        size = args.get("size", 1024)
        files = dict((kind, os.path.join(folder, "%s_%s.png" % (name, kind))) for kind in maps)
        for path in files.values():
            if os.path.exists(path):
                raise ToolError("The file already exists and will not be overwritten: %s" % path)
        if not item.data.uv_layers:
            raise ToolError("'%s' has no UV map; unwrap it first" % item.name)
        materials = [slot.material for slot in item.material_slots]
        if not materials or any(material is None or not material.use_nodes for material in materials):
            raise ToolError("Every material slot of '%s' needs a material that uses nodes" % item.name)
        plan = {"object": item.name, "source": source.name if source else None, "size": size, "files": files}
        if not args.get("confirm"):
            plan.update(baked=False, note="Nothing was baked or written. Call again with confirm=true.")
            return plan

        scene = bpy.context.scene
        saved = {"engine": scene.render.engine}
        scene.render.engine = "CYCLES"
        saved.update(samples=scene.cycles.samples, device=scene.cycles.device)
        scene.cycles.samples = args.get("samples", 16)
        scene.cycles.device = "CPU"
        trees = [material.node_tree for material in dict.fromkeys(materials)]
        saved_active = [tree.nodes.active.name if tree.nodes.active else None for tree in trees]
        temporary, written = [], {}
        try:
            with common.selection([item] + ([source] if source else []), item):
                for kind in maps:
                    bake_type, is_colour = MAPS[kind]
                    image = bpy.data.images.new("bridge_bake_%s" % kind, size, size, alpha=False)
                    if not is_colour:
                        image.colorspace_settings.name = "Non-Color"
                    nodes = []
                    for tree in trees:
                        node = tree.nodes.new("ShaderNodeTexImage")
                        node.image = image
                        tree.nodes.active = node
                        nodes.append((tree, node))
                    temporary.append((image, nodes))
                    options = {
                        "type": bake_type,
                        "margin": args.get("margin", 8),
                        "use_selected_to_active": source is not None,
                        "cage_extrusion": float(args.get("cage_extrusion", 0.02)),
                        "use_clear": True,
                    }
                    if bake_type == "DIFFUSE":
                        options["pass_filter"] = {"COLOR"}
                    common.call(bpy.ops.object.bake, **options)
                    image.filepath_raw = files[kind]
                    image.file_format = "PNG"
                    image.save()
                    written[kind] = {"file": files[kind], "bytes": os.path.getsize(files[kind])}
                    for tree, node in nodes:
                        tree.nodes.remove(node)
                    bpy.data.images.remove(image)
                    temporary.pop()
        finally:
            for image, nodes in temporary:
                for tree, node in nodes:
                    tree.nodes.remove(node)
                bpy.data.images.remove(image)
            for tree, active in zip(trees, saved_active):
                tree.nodes.active = tree.nodes.get(active) if active else None
            scene.cycles.samples = saved["samples"]
            scene.cycles.device = saved["device"]
            scene.render.engine = saved["engine"]
        plan.update(baked=True, files=written)
        return plan
