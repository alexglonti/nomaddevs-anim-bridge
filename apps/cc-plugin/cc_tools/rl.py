"""Small helpers around RLPy shared by the Character Creator tools."""

import RLPy

from nomaddevs_bridge import ToolError

NAME = {"type": "string", "maxLength": 200}
AVATAR = dict(NAME)


def ok(status, action):
    """Raise ToolError unless an RStatus (or bool) reports success."""
    if isinstance(status, bool):
        good = status
    else:
        try:
            good = status == RLPy.RStatus.Success
        except Exception:
            good = False
    if not good:
        raise ToolError("Character Creator refused to %s" % action)


def label(value, prefix):
    """Name of an RLPy enum value, e.g. label(2, 'EClotheType_') -> 'Lower'."""
    for name in dir(RLPy):
        if name.startswith(prefix) and getattr(RLPy, name) == value:
            return name[len(prefix):].strip("_")
    return str(value)


def avatars():
    return list(RLPy.RScene.GetAvatars() or [])


def find_avatar(name=None):
    """The named character, or the only one when no name is given."""
    found = avatars()
    if not found:
        raise ToolError("There is no character in the scene")
    if name:
        for avatar in found:
            if avatar.GetName() == name:
                return avatar
        raise ToolError("No character named '%s'" % name)
    if len(found) > 1:
        raise ToolError("There are %d characters; pass 'avatar' with one of: %s" % (len(found), ", ".join(a.GetName() for a in found)))
    return found[0]
