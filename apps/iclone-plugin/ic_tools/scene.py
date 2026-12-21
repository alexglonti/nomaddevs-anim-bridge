"""Scene overview and object list."""

import RLPy

from . import rl


def _version():
    version = RLPy.RApplication.GetProductVersion()
    if isinstance(version, (list, tuple)):
        return ".".join(str(part) for part in version)
    return str(version)


def register(tools):
    @tools.tool("get_scene_info", "Project path (iClone's default project when nothing was opened or saved), iClone version, frame rate, frame range and object counts. Changes nothing.")
    def get_scene_info(_args):
        counts = {}
        for label, _item in rl.all_objects():
            counts[label] = counts.get(label, 0) + 1
        return {
            "application": "%s %s" % (RLPy.RApplication.GetProductName(), _version()),
            "project_path": RLPy.RApplication.GetCurrentProjectPath(),
            "fps": float(rl.fps().ToFloat()),
            "start_frame": rl.frame_of(RLPy.RGlobal.GetStartTime()),
            "end_frame": rl.frame_of(RLPy.RGlobal.GetEndTime()),
            "current_frame": rl.frame_of(RLPy.RGlobal.GetTime()),
            "object_counts": counts,
        }

    @tools.tool(
        "list_objects",
        "List scene objects with name, type and selection state. Optional 'type' filters the list. Changes nothing.",
        {"type": {"type": "string", "enum": [label for label, _enum in rl.OBJECT_TYPES]}},
    )
    def list_objects(args):
        wanted = args.get("type")
        rows = []
        for label, item in rl.all_objects():
            if wanted and label != wanted:
                continue
            rows.append({"name": item.GetName(), "type": label, "selected": bool(item.IsSelected())})
        return {"count": len(rows), "objects": rows}

    @tools.tool(
        "select_objects",
        "Replace the selection with the named objects. An empty list clears the selection.",
        {"names": {"type": "array", "items": rl.NAME, "maxItems": 100, "required": True}},
        changes_scene=True,
    )
    def select_objects(args):
        targets = [rl.find_object(name) for name in args["names"]]
        RLPy.RScene.ClearSelectObjects()
        if targets:
            RLPy.RScene.SelectObjects(targets)
        return {"selected": [item.GetName() for item in RLPy.RScene.GetSelectedObjects() or []]}
