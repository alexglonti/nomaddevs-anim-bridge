"""Timeline position and playback."""

import RLPy

from . import rl


def _state():
    return {
        "fps": float(rl.fps().ToFloat()),
        "current_frame": rl.frame_of(RLPy.RGlobal.GetTime()),
        "start_frame": rl.frame_of(RLPy.RGlobal.GetStartTime()),
        "end_frame": rl.frame_of(RLPy.RGlobal.GetEndTime()),
        "playing": bool(RLPy.RGlobal.IsPlaying()),
    }


def register(tools):
    @tools.tool("get_timeline", "Frame rate, current frame, frame range and whether the timeline is playing. Changes nothing.")
    def get_timeline(_args):
        return _state()

    @tools.tool(
        "set_frame",
        "Move the playhead to a frame.",
        {"frame": dict(rl.FRAME, required=True)},
        changes_scene=True,
    )
    def set_frame(args):
        rl.ok(RLPy.RGlobal.SetTime(rl.time_at(args["frame"])), "move the playhead")
        return _state()

    @tools.tool(
        "play",
        "Play the timeline, optionally between two frames.",
        {"start_frame": rl.FRAME, "end_frame": rl.FRAME},
        changes_scene=True,
    )
    def play(args):
        start = rl.time_at(args["start_frame"]) if "start_frame" in args else RLPy.RGlobal.GetStartTime()
        end = rl.time_at(args["end_frame"]) if "end_frame" in args else RLPy.RGlobal.GetEndTime()
        RLPy.RGlobal.Play(start, end)
        return _state()

    @tools.tool("stop", "Stop playback.", changes_scene=True)
    def stop(_args):
        RLPy.RGlobal.Stop()
        return _state()
