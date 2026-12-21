"""Cameras: which one is active, and its lens."""

import RLPy

from . import rl


def _cameras():
    """Every camera, the built-in Preview Camera included."""
    return [item for label, item in rl.all_objects() if label == "camera"]


def _camera(name):
    if not name:
        camera = RLPy.RScene.GetCurrentCamera()
        if camera is None:
            raise rl.ToolError("There is no current camera")
        return camera
    for camera in _cameras():
        if camera.GetName() == name:
            return camera
    raise rl.ToolError("No camera named '%s'" % name)


def _describe(camera, frame):
    time = rl.time_at(frame)

    def read():
        info = rl.describe_transform(camera.WorldTransform())
        info.pop("scale", None)
        return info

    info = rl.at_frame(frame, read)
    current = RLPy.RScene.GetCurrentCamera()
    info.update({
        "name": camera.GetName(),
        "frame": rl.frame_of(time),
        "is_current": bool(current is not None and current.GetID() == camera.GetID()),
        "focal_length_mm": round(float(camera.GetFocalLength(time)), 4),
        "angle_of_view": round(float(camera.GetAngleOfView(time)), 4),
    })
    return info


def register(tools):
    @tools.tool(
        "get_camera",
        "Lens and world transform of a camera (the current one when no name is given) at a frame or at the playhead, plus the names of all cameras. Changes nothing.",
        {"name": rl.NAME, "frame": rl.FRAME},
    )
    def get_camera(args):
        info = _describe(_camera(args.get("name")), args.get("frame"))
        info["cameras"] = [camera.GetName() for camera in _cameras()]
        return info

    @tools.tool(
        "set_current_camera",
        "Look through the named camera.",
        {"name": dict(rl.NAME, required=True)},
        changes_scene=True,
    )
    def set_current_camera(args):
        camera = _camera(args["name"])
        rl.ok(RLPy.RScene.SetCurrentCamera(camera), "switch the camera")
        return _describe(camera, None)

    @tools.tool(
        "set_camera_lens",
        "Key a camera's focal length (mm) at a frame. Move a camera with set_transform.",
        {
            "name": rl.NAME,
            "frame": dict(rl.FRAME, required=True),
            "focal_length_mm": {"type": "number", "minimum": 1, "maximum": 2000, "required": True},
        },
        changes_scene=True,
    )
    def set_camera_lens(args):
        camera = _camera(args.get("name"))
        try:
            rl.ok(camera.SetFocalLength(rl.time_at(args["frame"]), float(args["focal_length_mm"])), "key the focal length")
        except rl.ToolError:
            raise rl.ToolError("iClone refused to key the focal length of '%s'. The built-in Preview Camera cannot be keyed; use a camera you created." % camera.GetName())
        return _describe(camera, args["frame"])
