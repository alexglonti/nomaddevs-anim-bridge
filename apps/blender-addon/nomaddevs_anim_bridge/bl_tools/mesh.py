"""Mesh statistics and cleanup."""

import bmesh
import bpy

from . import common
from ..nomaddevs_bridge import ToolError

_TINY_AREA = 1e-10


def _edit(mesh):
    work = bmesh.new()
    work.from_mesh(mesh)
    return work


def _commit(work, mesh):
    work.to_mesh(mesh)
    work.free()
    mesh.update()


def _no_shape_keys(item, action):
    if item.data.shape_keys is not None:
        raise ToolError("'%s' has shape keys, and %s would damage them. Remove or apply the shape keys first." % (item.name, action))


def register(tools):
    @tools.tool(
        "get_mesh_stats",
        "Numbers for one mesh object: vertices, edges, faces, triangles, quads, n-gons, loose vertices, non-manifold edges, "
        "zero-area faces, vertices that 'merge_distance' would merge, UV maps, materials, shape keys, size in metres and object scale.",
        {"object": common.OBJECT, "merge_distance": {"type": "number", "minimum": 0, "maximum": 1}},
    )
    def get_mesh_stats(args):
        item = common.mesh_object(args.get("object"))
        mesh = item.data
        distance = float(args.get("merge_distance", 0.0001))
        work = _edit(mesh)
        try:
            sides = [len(face.verts) for face in work.faces]
            doubles = bmesh.ops.find_doubles(work, verts=work.verts, dist=distance)["targetmap"]
            stats = {
                "object": item.name,
                "vertices": len(work.verts),
                "edges": len(work.edges),
                "faces": len(work.faces),
                "triangles": sum(count - 2 for count in sides),
                "triangle_faces": sum(1 for count in sides if count == 3),
                "quads": sum(1 for count in sides if count == 4),
                "ngons": sum(1 for count in sides if count > 4),
                "loose_vertices": sum(1 for vert in work.verts if not vert.link_edges),
                "non_manifold_edges": sum(1 for edge in work.edges if not edge.is_manifold),
                "zero_area_faces": sum(1 for face in work.faces if face.calc_area() < _TINY_AREA),
                "mergeable_vertices": len(doubles),
                "merge_distance": distance,
            }
        finally:
            work.free()
        stats.update(
            uv_maps=[layer.name for layer in mesh.uv_layers],
            materials=[slot.material.name if slot.material else None for slot in item.material_slots],
            shape_keys=len(mesh.shape_keys.key_blocks) if mesh.shape_keys else 0,
            vertex_groups=len(item.vertex_groups),
            modifiers=[modifier.type for modifier in item.modifiers],
            dimensions=common.rounded(item.dimensions),
            scale=common.rounded(item.scale),
            scale_applied=all(abs(value - 1.0) < 1e-4 for value in item.scale),
        )
        return stats

    @tools.tool(
        "recalculate_normals",
        "Make the face normals of a mesh object consistent, pointing outside (or inside with inside=true).",
        {"object": common.OBJECT, "inside": {"type": "boolean"}},
        changes_scene=True,
    )
    def recalculate_normals(args):
        item = common.mesh_object(args.get("object"))
        work = _edit(item.data)
        before = [face.normal.copy() for face in work.faces]
        bmesh.ops.recalc_face_normals(work, faces=work.faces)
        if args.get("inside"):
            bmesh.ops.reverse_faces(work, faces=work.faces)
        work.normal_update()
        flipped = sum(1 for face, old in zip(work.faces, before) if face.normal.dot(old) < 0)
        _commit(work, item.data)
        return {"object": item.name, "faces": len(before), "faces_flipped": flipped}

    @tools.tool(
        "merge_doubles",
        "Merge vertices of a mesh object that lie within 'distance' metres of each other (default 0.0001). "
        "Refused on a mesh with shape keys. get_mesh_stats shows beforehand how many vertices would merge.",
        {"object": common.OBJECT, "distance": {"type": "number", "minimum": 0, "maximum": 1}},
        changes_scene=True,
    )
    def merge_doubles(args):
        item = common.mesh_object(args.get("object"))
        _no_shape_keys(item, "merging vertices")
        distance = float(args.get("distance", 0.0001))
        work = _edit(item.data)
        before = len(work.verts)
        bmesh.ops.remove_doubles(work, verts=work.verts, dist=distance)
        after = len(work.verts)
        _commit(work, item.data)
        return {"object": item.name, "distance": distance, "vertices_before": before, "vertices_after": after, "merged": before - after}

    @tools.tool(
        "decimate",
        "Reduce the triangle count of a mesh object with Blender's collapse decimation. Give 'ratio' (0.01 to 1) or "
        "'target_triangles'. UV maps and vertex groups are kept. Refused on a mesh with shape keys.",
        {
            "object": common.OBJECT,
            "ratio": {"type": "number", "minimum": 0.01, "maximum": 1},
            "target_triangles": {"type": "integer", "minimum": 4, "maximum": 50000000},
        },
        changes_scene=True,
    )
    def decimate(args):
        item = common.mesh_object(args.get("object"))
        _no_shape_keys(item, "decimating")
        before = common.triangle_count(item.data)
        if ("ratio" in args) == ("target_triangles" in args):
            raise ToolError("Give either 'ratio' or 'target_triangles'")
        if before == 0:
            raise ToolError("'%s' has no faces" % item.name)
        ratio = float(args["ratio"]) if "ratio" in args else min(1.0, args["target_triangles"] / float(before))
        if item.data.users > 1:
            raise ToolError("The mesh of '%s' is shared with other objects; make it single-user first" % item.name)
        modifier = item.modifiers.new("Bridge Decimate", "DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = ratio
        # Apply it first in the stack, so an armature or subdivision modifier below is not baked in.
        try:
            with common.selection([item], item):
                common.call(bpy.ops.object.modifier_move_to_index, modifier=modifier.name, index=0)
                common.call(bpy.ops.object.modifier_apply, modifier=modifier.name)
        except ToolError:
            leftover = item.modifiers.get("Bridge Decimate")
            if leftover is not None:
                item.modifiers.remove(leftover)
            raise
        after = common.triangle_count(item.data)
        return {"object": item.name, "ratio": round(ratio, 4), "triangles_before": before, "triangles_after": after}

    @tools.tool(
        "apply_transforms",
        "Apply the rotation and scale of an object to its data, so the object reads rotation 0 and scale 1 "
        "(what FBX export and rigs expect). Location is kept unless location=true.",
        {"object": common.OBJECT, "location": {"type": "boolean"}, "rotation": {"type": "boolean"}, "scale": {"type": "boolean"}},
        changes_scene=True,
    )
    def apply_transforms(args):
        item = common.find_object(args.get("object"))
        if item.mode != "OBJECT":
            raise ToolError("'%s' is in %s mode; switch Blender to Object Mode first" % (item.name, item.mode.title()))
        before = {"rotation_degrees": common.degrees(item.rotation_euler), "scale": common.rounded(item.scale), "dimensions": common.rounded(item.dimensions)}
        with common.selection([item], item):
            common.call(
                bpy.ops.object.transform_apply,
                location=bool(args.get("location", False)),
                rotation=bool(args.get("rotation", True)),
                scale=bool(args.get("scale", True)),
            )
        return {
            "object": item.name,
            "before": before,
            "after": {"rotation_degrees": common.degrees(item.rotation_euler), "scale": common.rounded(item.scale), "dimensions": common.rounded(item.dimensions)},
        }
