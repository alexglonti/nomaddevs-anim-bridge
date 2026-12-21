"""Read and key object transforms."""

import math

import RLPy

from . import rl

_POSITION = ["Position/Position" + axis for axis in rl.AXES]
_ROTATION = ["Rotation/Rotation" + axis for axis in rl.AXES]
_SCALE = ["Scale/Scale" + axis for axis in rl.AXES]


def _block(item):
    control = item.GetControl("Transform")
    if control is None:
        raise rl.ToolError("'%s' has no transform track" % item.GetName())
    return control.GetDataBlock()


def _read(item, frame):
    time = rl.time_at(frame)
    block = _block(item)
    scale = [round(rl.read_channel(block, channel, time), 5) for channel in _SCALE]
    if not any(scale):
        # Characters report an empty scale track; their real scale is on the object.
        scale = rl.at_frame(frame, lambda: rl.vec(item.LocalTransform().S()))
    return {
        "name": item.GetName(),
        "frame": rl.frame_of(time),
        "position": [round(rl.read_channel(block, channel, time), 5) for channel in _POSITION],
        "rotation": [rl.degrees(rl.read_channel(block, channel, time)) for channel in _ROTATION],
        "scale": scale,
    }


def register(tools):
    @tools.tool(
        "get_transform",
        "Position (cm), rotation (Euler degrees) and scale of an object from its transform track, at a frame or at the playhead. Changes nothing.",
        {"name": dict(rl.NAME, required=True), "frame": rl.FRAME},
    )
    def get_transform(args):
        return _read(rl.find_object(args["name"]), args.get("frame"))

    @tools.tool(
        "set_transform",
        "Key an object's transform at a frame. Give any of position (cm), rotation (Euler degrees) and scale; channels you leave out keep their value.",
        {
            "name": dict(rl.NAME, required=True),
            "frame": dict(rl.FRAME, required=True),
            "position": rl.VEC3,
            "rotation": rl.VEC3,
            "scale": rl.VEC3,
        },
        changes_scene=True,
    )
    def set_transform(args):
        if not any(key in args for key in ("position", "rotation", "scale")):
            raise rl.ToolError("Give at least one of position, rotation, scale")
        item = rl.find_object(args["name"])
        time = rl.time_at(args["frame"])
        block = _block(item)
        if "scale" in args and any(value <= 0 for value in args["scale"]):
            raise rl.ToolError("Scale values must be greater than 0")
        writes = []
        if "position" in args:
            writes += zip(_POSITION, args["position"])
        if "rotation" in args:
            writes += zip(_ROTATION, [math.radians(value) for value in args["rotation"]])
        if "scale" in args:
            writes += zip(_SCALE, args["scale"])
        for channel, value in writes:
            rl.ok(block.SetData(channel, time, rl.variant(value)), "key %s" % channel)
        rl.refresh(item)
        return _read(item, args["frame"])
