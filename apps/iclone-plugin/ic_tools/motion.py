"""Motion clips of a character: load, list, add, break, bake."""

import os

import RLPy

from . import rl

MOTION_EXTENSIONS = (".rlmotion", ".imotion", ".imotionplus")
AVATAR = dict(rl.NAME)


def _clips(skeleton):
    rows = []
    zero = RLPy.RTime.FromValue(0)
    for index in range(skeleton.GetClipCount()):
        clip = skeleton.GetClip(index)
        start = clip.ClipTimeToSceneTime(zero)
        start_frame = rl.frame_of(start)
        length = rl.frame_of(clip.GetLength())
        rows.append({
            "index": index,
            "start_frame": start_frame,
            "end_frame": start_frame + length,
            "length_frames": length,
            "speed": round(float(clip.GetSpeed()), 4),
        })
    return rows


def _report(avatar):
    return {"avatar": avatar.GetName(), "clips": _clips(rl.skeleton_of(avatar))}


def register(tools):
    @tools.tool("list_clips", "Motion clips on a character's timeline, with start and end frames. Changes nothing.", {"avatar": AVATAR})
    def list_clips(args):
        return _report(rl.find_avatar(args.get("avatar")))

    @tools.tool(
        "load_motion",
        "Load a motion file (.rlMotion, .iMotion, .iMotionPlus) from this computer onto a character at a frame.",
        {
            "path": {"type": "string", "maxLength": 1000, "required": True},
            "frame": dict(rl.FRAME, required=True),
            "avatar": AVATAR,
        },
        changes_scene=True,
    )
    def load_motion(args):
        path = os.path.abspath(args["path"])
        if os.path.splitext(path)[1].lower() not in MOTION_EXTENSIONS:
            raise rl.ToolError("Only %s files can be loaded as a motion" % ", ".join(MOTION_EXTENSIONS))
        if not os.path.isfile(path):
            raise rl.ToolError("No such file: %s" % path)
        avatar = rl.find_avatar(args.get("avatar"))
        rl.ok(RLPy.RFileIO.LoadMotion(path, rl.time_at(args["frame"]), avatar), "load the motion")
        return _report(avatar)

    @tools.tool(
        "add_clip",
        "Add an empty motion clip to a character at a frame, so bone keys can be set where no motion exists yet. 'length_frames' defaults to 60.",
        {"frame": dict(rl.FRAME, required=True), "length_frames": {"type": "integer", "minimum": 1, "maximum": 100000}, "avatar": AVATAR},
        changes_scene=True,
    )
    def add_clip(args):
        avatar = rl.find_avatar(args.get("avatar"))
        skeleton = rl.skeleton_of(avatar)
        time = rl.time_at(args["frame"])
        if skeleton.GetClipByTime(time) is not None:
            raise rl.ToolError("A clip already covers frame %d" % args["frame"])
        clip = skeleton.AddClip(time)
        if clip is None:
            raise rl.ToolError("iClone refused to add a clip")
        rl.ok(clip.SetLength(rl.fps().IndexedFrameTime(int(args.get("length_frames", 60)))), "set the clip length")
        return _report(avatar)

    @tools.tool(
        "break_clip",
        "Split the motion clip under a frame into two clips at that frame.",
        {"frame": dict(rl.FRAME, required=True), "avatar": AVATAR},
        changes_scene=True,
    )
    def break_clip(args):
        avatar = rl.find_avatar(args.get("avatar"))
        skeleton = rl.skeleton_of(avatar)
        time = rl.time_at(args["frame"])
        rl.clip_at(skeleton, time, args["frame"])
        before = skeleton.GetClipCount()
        rl.ok(skeleton.BreakClip(time), "break the clip")
        report = _report(avatar)
        report["clips_before"] = before
        return report

    @tools.tool(
        "bake_fk_to_ik",
        "Bake the FK pose into the IK effectors at a frame (or for every clip with all_clips), so later effector edits start from the pose you see.",
        {"frame": dict(rl.FRAME, required=True), "all_clips": {"type": "boolean"}, "avatar": AVATAR},
        changes_scene=True,
    )
    def bake_fk_to_ik(args):
        avatar = rl.find_avatar(args.get("avatar"))
        skeleton = rl.skeleton_of(avatar)
        time = rl.time_at(args["frame"])
        rl.clip_at(skeleton, time, args["frame"])
        rl.ok(skeleton.BakeFkToIk(time, bool(args.get("all_clips", False))), "bake FK to IK")
        return {"avatar": avatar.GetName(), "frame": args["frame"], "all_clips": bool(args.get("all_clips", False)), "baked": True}
