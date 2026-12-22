"""Bring an FBX file into the scene and measure objects.

Shared by the iClone and Character Creator plugins; both use the same RLPy calls.
"""

import os

import RLPy

from nomaddevs_bridge import ToolError

# What the FBX file holds, as the application's importer names it.
KINDS = {
    "prop": "EImportFbxOption_Prop",
    "humanoid": "EImportFbxOption_Humanoid",
    "creature": "EImportFbxOption_Creature",
    "standard_character": "EImportFbxOption_StandardHumanCharacter",
}
_TYPES = ("EObjectType_Avatar", "EObjectType_Prop", "EObjectType_Accessory", "EObjectType_Cloth", "EObjectType_Hair")


def _objects():
    flags = 0
    for name in _TYPES:
        flags |= getattr(RLPy, name)
    return list(RLPy.RScene.FindObjects(flags) or [])


def _kind_of(item):
    value = item.GetType()
    for name in _TYPES:
        if getattr(RLPy, name) == value:
            return name[len("EObjectType_"):].lower()
    return str(value)


def _measure(item):
    high, centre, low = RLPy.RVector3(), RLPy.RVector3(), RLPy.RVector3()
    item.GetBounds(high, centre, low)
    return {
        "name": item.GetName(),
        "type": _kind_of(item),
        "size_cm": [round(high.x - low.x, 3), round(high.y - low.y, 3), round(high.z - low.z, 3)],
        "center_cm": [round(centre.x, 3), round(centre.y, 3), round(centre.z, 3)],
    }


def register(tools):
    @tools.tool(
        "import_fbx",
        "Load an FBX file from this computer into the open scene. 'kind' says what the file holds: prop (default), humanoid, "
        "creature or standard_character. Returns the new objects with their size in centimetres, so the scale can be checked.",
        {
            "path": {"type": "string", "maxLength": 400, "required": True},
            "kind": {"type": "string", "enum": sorted(KINDS)},
        },
        changes_scene=True,
    )
    def import_fbx(args):
        path = os.path.normpath(args["path"])
        if not os.path.isabs(path):
            raise ToolError("'path' must be an absolute path")
        if os.path.splitext(path)[1].lower() != ".fbx":
            raise ToolError("The file name must end in .fbx")
        if not os.path.isfile(path):
            raise ToolError("There is no file at %s" % path)
        kind = args.get("kind", "prop")
        before = set(item.GetID() for item in _objects())
        status = RLPy.RFileIO.LoadFbxFile(path, getattr(RLPy, KINDS[kind]))
        created = [item for item in _objects() if item.GetID() not in before]
        if not created:
            good = False
            try:
                good = status == RLPy.RStatus.Success
            except Exception:
                pass
            raise ToolError("The application %s, and no new object appeared" % ("reported success" if good else "refused the file"))
        return {"path": path, "kind": kind, "imported": len(created), "objects": [_measure(item) for item in created[:50]]}

    @tools.tool(
        "get_object_bounds",
        "Size and centre of the bounding box of a character, prop, accessory, cloth or hair object, in centimetres.",
        {"object": {"type": "string", "maxLength": 200, "required": True}},
    )
    def get_object_bounds(args):
        found = [item for item in _objects() if item.GetName() == args["object"]]
        if not found:
            raise ToolError("No object named '%s'" % args["object"])
        return _measure(found[0])
