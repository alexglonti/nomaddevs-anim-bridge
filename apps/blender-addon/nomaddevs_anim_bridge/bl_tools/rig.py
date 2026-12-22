"""Rig and skin weight checks."""

import bpy

from . import common
from ..nomaddevs_bridge import ToolError

_TINY_BONE = 1e-5
_SAMPLE = 20


def _armature(name):
    if name:
        return common.find_object(name, "ARMATURE")
    found = [item for item in bpy.context.scene.objects if item.type == "ARMATURE"]
    if len(found) == 1:
        return found[0]
    if not found:
        raise ToolError("There is no armature in the scene")
    raise ToolError("There are %d armatures; name one: %s" % (len(found), ", ".join(item.name for item in found[:20])))


def _skin_armature(item):
    """The armature object that deforms this mesh, or None."""
    for modifier in item.modifiers:
        if modifier.type == "ARMATURE" and modifier.object is not None:
            return modifier.object
    return None


def _naming(names):
    if any(name.startswith("CC_Base_") for name in names):
        return "Character Creator (CC_Base_)"
    if any(name.startswith("mixamorig") for name in names):
        return "Mixamo"
    if "pelvis" in names and "spine_01" in names:
        return "Unreal mannequin"
    return "unknown"


def _deform_weights(item, deform_names):
    """For every vertex: list of (group index, weight) for groups that belong to deform bones."""
    wanted = set(group.index for group in item.vertex_groups if group.name in deform_names)
    for vertex in item.data.vertices:
        yield vertex.index, [(entry.group, entry.weight) for entry in vertex.groups if entry.group in wanted]


def register(tools):
    @tools.tool(
        "check_rig",
        "Check an armature (default: the only one in the scene): bone counts, root bones, zero-length bones, object scale and "
        "rotation, the naming scheme, the meshes it deforms and whether it has animation. 'issues' lists what should be fixed.",
        {"object": common.OBJECT},
    )
    def check_rig(args):
        item = _armature(args.get("object"))
        bones = item.data.bones
        names = [bone.name for bone in bones]
        roots = [bone.name for bone in bones if bone.parent is None]
        tiny = [bone.name for bone in bones if bone.length < _TINY_BONE]
        skinned = [other.name for other in bpy.context.scene.objects if other.type == "MESH" and _skin_armature(other) is item]
        scale_applied = all(abs(value - 1.0) < 1e-4 for value in item.scale)
        rotation_applied = all(abs(value) < 1e-4 for value in item.rotation_euler)
        issues = []
        if not bones:
            issues.append("The armature has no bones")
        if len(roots) > 1:
            issues.append("%d root bones; most importers expect one" % len(roots))
        if tiny:
            issues.append("%d bones have zero length" % len(tiny))
        if not scale_applied:
            issues.append("Object scale is %s, not 1; apply it before export" % common.rounded(item.scale))
        if not rotation_applied:
            issues.append("Object rotation is %s degrees, not 0; apply it before export" % common.degrees(item.rotation_euler))
        if not skinned:
            issues.append("No mesh in the scene is deformed by this armature")
        action = item.animation_data.action if item.animation_data else None
        return {
            "object": item.name,
            "bones": len(bones),
            "deform_bones": sum(1 for bone in bones if bone.use_deform),
            "root_bones": roots[:_SAMPLE],
            "zero_length_bones": tiny[:_SAMPLE],
            "naming": _naming(set(names)),
            "scale": common.rounded(item.scale),
            "rotation_degrees": common.degrees(item.rotation_euler),
            "height": round(float(item.dimensions.z), 4),
            "skinned_meshes": skinned,
            "action": action.name if action else None,
            "issues": issues,
        }

    @tools.tool(
        "check_skin_weights",
        "Check the skin weights of a mesh object against its armature: vertices without weights, vertices with more than "
        "'max_influences' bones (default 4), vertices whose weights do not add up to 1, vertex groups without a bone and "
        "bones without a group. 'issues' lists what should be fixed.",
        {"object": common.OBJECT, "max_influences": {"type": "integer", "minimum": 1, "maximum": 16}},
    )
    def check_skin_weights(args):
        item = common.mesh_object(args.get("object"))
        limit = args.get("max_influences", 4)
        armature = _skin_armature(item)
        if armature is None:
            return {"object": item.name, "armature": None, "issues": ["The mesh has no Armature modifier with an armature set"]}
        deform = set(bone.name for bone in armature.data.bones if bone.use_deform)
        all_bones = set(bone.name for bone in armature.data.bones)
        group_names = [group.name for group in item.vertex_groups]
        used = set()
        unweighted, over, unnormalised, most = [], 0, 0, 0
        for index, entries in _deform_weights(item, deform):
            entries = [(group, weight) for group, weight in entries if weight > 0.0]
            if not entries:
                unweighted.append(index)
                continue
            used.update(group for group, _weight in entries)
            most = max(most, len(entries))
            if len(entries) > limit:
                over += 1
            if abs(sum(weight for _group, weight in entries) - 1.0) > 0.01:
                unnormalised += 1
        orphan_groups = [name for name in group_names if name not in all_bones]
        empty_groups = [group.name for group in item.vertex_groups if group.name in deform and group.index not in used]
        issues = []
        if unweighted:
            issues.append("%d vertices have no weight on any deform bone and will not follow the rig" % len(unweighted))
        if over:
            issues.append("%d vertices are weighted to more than %d bones" % (over, limit))
        if unnormalised:
            issues.append("%d vertices have weights that do not add up to 1" % unnormalised)
        if orphan_groups:
            issues.append("%d vertex groups have no bone of the same name" % len(orphan_groups))
        if item.parent is not armature:
            issues.append("The mesh is not parented to its armature '%s'" % armature.name)
        return {
            "object": item.name,
            "armature": armature.name,
            "vertices": len(item.data.vertices),
            "unweighted_vertices": len(unweighted),
            "unweighted_sample": unweighted[:_SAMPLE],
            "vertices_over_limit": over,
            "max_influences_found": most,
            "max_influences": limit,
            "unnormalised_vertices": unnormalised,
            "groups_without_bone": orphan_groups[:_SAMPLE],
            "empty_groups": len(empty_groups),
            "deform_bones_without_group": len([name for name in deform if name not in group_names]),
            "issues": issues,
        }

    @tools.tool(
        "clean_skin_weights",
        "Fix the skin weights of a mesh object: drop weights below 'min_weight' (default 0.001), keep the strongest "
        "'max_influences' bones per vertex (default 4) and make each vertex's weights add up to 1. Vertices without any "
        "weight stay as they are.",
        {
            "object": common.OBJECT,
            "max_influences": {"type": "integer", "minimum": 1, "maximum": 16},
            "min_weight": {"type": "number", "minimum": 0, "maximum": 0.5},
        },
        changes_scene=True,
    )
    def clean_skin_weights(args):
        item = common.mesh_object(args.get("object"))
        armature = _skin_armature(item)
        if armature is None:
            raise ToolError("'%s' has no Armature modifier with an armature set" % item.name)
        limit = args.get("max_influences", 4)
        floor = float(args.get("min_weight", 0.001))
        deform = set(bone.name for bone in armature.data.bones if bone.use_deform)
        groups = dict((group.index, group) for group in item.vertex_groups)
        changed = removed = 0
        for index, entries in list(_deform_weights(item, deform)):
            keep = sorted((entry for entry in entries if entry[1] >= floor), key=lambda entry: -entry[1])[:limit]
            total = sum(weight for _group, weight in keep)
            if total <= 0.0:
                continue
            kept = dict((group, weight / total) for group, weight in keep)
            touched = False
            for group, weight in entries:
                if group not in kept:
                    groups[group].remove([index])
                    removed += 1
                    touched = True
                elif abs(kept[group] - weight) > 1e-6:
                    groups[group].add([index], kept[group], "REPLACE")
                    touched = True
            changed += 1 if touched else 0
        item.data.update()
        return {"object": item.name, "armature": armature.name, "vertices_changed": changed, "weights_removed": removed, "max_influences": limit, "min_weight": floor}
