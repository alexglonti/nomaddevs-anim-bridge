"""Render one image, only after an explicit confirmation."""

import os

import RLPy

from . import rl

IMAGE_EXTENSIONS = (".png", ".jpg", ".bmp", ".tga")


def register(tools):
    @tools.tool(
        "render_image",
        "Render the current frame (or a given frame) to an image file with the project's render settings. "
        "Without confirm=true nothing is rendered and the call only reports what it would do. Never overwrites a file.",
        {
            "path": {"type": "string", "maxLength": 1000, "required": True},
            "confirm": {"type": "boolean"},
            "frame": rl.FRAME,
        },
        changes_scene=True,
    )
    def render_image(args):
        path = os.path.abspath(args["path"])
        if not os.path.isabs(args["path"]):
            raise rl.ToolError("Give an absolute path for the image")
        if os.path.splitext(path)[1].lower() not in IMAGE_EXTENSIONS:
            raise rl.ToolError("The file name must end in one of %s" % ", ".join(IMAGE_EXTENSIONS))
        if not os.path.isdir(os.path.dirname(path)):
            raise rl.ToolError("The folder does not exist: %s" % os.path.dirname(path))
        if os.path.exists(path):
            raise rl.ToolError("The file already exists and will not be overwritten: %s" % path)
        frame = args.get("frame")
        plan = {"path": path, "frame": frame if frame is not None else rl.frame_of(RLPy.RGlobal.GetTime())}
        if args.get("confirm") is not True:
            plan["rendered"] = False
            plan["note"] = "Nothing was rendered. Call again with confirm=true to render."
            return plan
        if frame is not None:
            rl.ok(RLPy.RGlobal.SetTime(rl.time_at(frame)), "move the playhead")
        RLPy.RGlobal.RenderImage(path)
        plan["rendered"] = os.path.isfile(path)
        if not plan["rendered"]:
            raise rl.ToolError("iClone did not write the image")
        plan["bytes"] = os.path.getsize(path)
        return plan
