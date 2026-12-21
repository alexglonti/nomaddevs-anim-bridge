"""Facial expression keys."""

import RLPy

from . import rl


def _face(avatar):
    face = avatar.GetFaceComponent()
    if face is None:
        raise rl.ToolError("'%s' has no facial component" % avatar.GetName())
    return face


def register(tools):
    @tools.tool("list_expressions", "Names of the facial expressions a character supports. Changes nothing.", {"avatar": dict(rl.NAME)})
    def list_expressions(args):
        avatar = rl.find_avatar(args.get("avatar"))
        names = list(_face(avatar).GetExpressionNames("") or [])
        return {"avatar": avatar.GetName(), "count": len(names), "expressions": names}

    @tools.tool(
        "set_expression_key",
        "Key facial expressions at a frame. 'expressions' maps expression names (see list_expressions) to a strength from 0 to 1.",
        {
            "frame": dict(rl.FRAME, required=True),
            "expressions": {"type": "object", "required": True},
            "avatar": dict(rl.NAME),
        },
        changes_scene=True,
    )
    def set_expression_key(args):
        wanted = args["expressions"]
        if not wanted or len(wanted) > 200:
            raise rl.ToolError("Give between 1 and 200 expressions")
        avatar = rl.find_avatar(args.get("avatar"))
        face = _face(avatar)
        known = set(face.GetExpressionNames("") or [])
        names, strengths = [], []
        for name, strength in wanted.items():
            if name not in known:
                raise rl.ToolError("Unknown expression '%s'; call list_expressions for the names" % name)
            if isinstance(strength, bool) or not isinstance(strength, (int, float)) or not 0 <= strength <= 1:
                raise rl.ToolError("Strength of '%s' must be a number from 0 to 1" % name)
            names.append(name)
            strengths.append(float(strength))
        time = rl.time_at(args["frame"])
        face.BeginKeyEditing()
        try:
            rl.ok(face.AddExpressionKeys(time, names, strengths, RLPy.RTime.FromValue(1)), "key the expressions")
        finally:
            face.EndKeyEditing()
        rl.refresh(avatar, time)
        read_back = [round(float(value), 4) for value in face.GetExpressionWeights(time, names)]
        return {"avatar": avatar.GetName(), "frame": args["frame"], "keyed": dict(zip(names, strengths)), "read_back": dict(zip(names, read_back))}
