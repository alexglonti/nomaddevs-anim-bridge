"""What is open in Character Creator."""

import RLPy

from . import rl


def _version():
    version = RLPy.RApplication.GetProductVersion()
    if isinstance(version, (list, tuple)):
        return ".".join(str(part) for part in version)
    return str(version)


def describe(avatar):
    info = {
        "name": avatar.GetName(),
        "type": rl.label(avatar.GetAvatarType(), "EAvatarType_"),
        "generation": rl.label(avatar.GetGeneration(), "EAvatarGeneration_"),
    }
    try:
        info["subdivision_level"] = int(avatar.GetSubdivMeshLevel())
    except Exception:
        pass
    return info


def register(tools):
    @tools.tool(
        "get_scene_info",
        "Character Creator version, the project path (the default project when nothing was opened or saved) and the characters in the scene with their type and generation.",
    )
    def get_scene_info(_args):
        return {
            "application": "%s %s" % (RLPy.RApplication.GetProductName(), _version()),
            "project_path": RLPy.RApplication.GetCurrentProjectPath(),
            "characters": [describe(avatar) for avatar in rl.avatars()],
            "selected": [item.GetName() for item in RLPy.RScene.GetSelectedObjects() or []],
        }
