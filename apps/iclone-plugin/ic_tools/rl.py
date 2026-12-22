"""Small helpers around RLPy shared by the iClone tools."""

import math

import RLPy

from nomaddevs_bridge import ToolError

NAME = {"type": "string", "maxLength": 200}
FRAME = {"type": "integer", "minimum": 0, "maximum": 1000000}

OBJECT_TYPES = (
    ("avatar", "EObjectType_Avatar"),
    ("prop", "EObjectType_Prop"),
    ("camera", "EObjectType_Camera"),
    ("light", "EObjectType_Light"),
    ("accessory", "EObjectType_Accessory"),
    ("cloth", "EObjectType_Cloth"),
    ("hair", "EObjectType_Hair"),
    ("particle", "EObjectType_Particle"),
    ("path", "EObjectType_Path"),
    ("md_prop", "EObjectType_MDProp"),
    ("light_avatar", "EObjectType_LightAvatar"),
)


def fps():
    return RLPy.RGlobal.GetFps()


def time_at(frame=None):
    """RTime for a timeline frame; the current time when frame is None."""
    if frame is None:
        return RLPy.RGlobal.GetTime()
    return fps().IndexedFrameTime(int(frame))


def frame_of(time):
    return int(fps().GetFrameIndex(time))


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
        raise ToolError("iClone refused to %s" % action)


def all_objects():
    """(type_label, object) for every scene object, without duplicates."""
    seen = set()
    found = []
    for label, enum_name in OBJECT_TYPES:
        enum_value = getattr(RLPy, enum_name, None)
        if enum_value is None:
            continue
        for item in RLPy.RScene.FindObjects(enum_value) or []:
            key = item.GetID()
            if key in seen:
                continue
            seen.add(key)
            found.append((label, item))
    return found


def find_object(name):
    matches = [item for _label, item in all_objects() if item.GetName() == name]
    if not matches:
        raise ToolError("No object named '%s' in the scene" % name)
    if len(matches) > 1:
        raise ToolError("More than one object is named '%s'; rename one first" % name)
    return matches[0]


def find_avatar(name=None):
    avatars = list(RLPy.RScene.GetAvatars() or [])
    if name:
        for avatar in avatars:
            if avatar.GetName() == name:
                return avatar
        raise ToolError("No character named '%s' in the scene" % name)
    if not avatars:
        raise ToolError("There is no character in the scene")
    if len(avatars) > 1:
        raise ToolError("Several characters are in the scene; pass 'avatar': %s" % ", ".join(a.GetName() for a in avatars))
    return avatars[0]


def skeleton_of(avatar):
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise ToolError("'%s' has no skeleton" % avatar.GetName())
    return skeleton


def vec(vector):
    return [round(float(vector.x), 5), round(float(vector.y), 5), round(float(vector.z), 5)]


def degrees(radians):
    return round(math.degrees(float(radians)), 4)


def variant(value):
    return RLPy.RVariant(float(value))


def read_channel(data_block, channel, time):
    """Float value of a data-block channel such as 'Position/PositionX'."""
    value = data_block.GetData(channel, time)
    return float(value.ToFloat())


VEC3 = {"type": "array", "items": {"type": "number", "minimum": -1000000, "maximum": 1000000}, "minItems": 3, "maxItems": 3}
AXES = ("X", "Y", "Z")


def quat(q):
    return [round(float(q.x), 6), round(float(q.y), 6), round(float(q.z), 6), round(float(q.w), 6)]


def euler_degrees(q):
    """XYZ Euler angles in degrees for an RQuaternion."""
    angles = q.ToRotationMatrix().ToEulerAngle(RLPy.EEulerOrder_XYZ, 0, 0, 0)
    return [degrees(angles[0]), degrees(angles[1]), degrees(angles[2])]


def describe_transform(transform):
    return {
        "position": vec(transform.T()),
        "rotation_euler_xyz": euler_degrees(transform.R()),
        "rotation_quaternion": quat(transform.R()),
        "scale": vec(transform.S()),
    }


def refresh(item, time=None):
    """Make iClone re-evaluate an object after its keys changed.

    Setting the playhead to the time it already has does not always re-evaluate
    the pose, so step one tick away and come back.
    """
    if time is None:
        time = RLPy.RGlobal.GetTime()
    RLPy.RGlobal.SetTime(RLPy.RTime.FromValue(int(time.ToInt()) + 1))
    RLPy.RGlobal.SetTime(time)
    try:
        item.Update()
    except Exception:
        pass


def at_frame(frame, reader):
    """Run reader() with the playhead on a frame, then put the playhead back."""
    if frame is None:
        return reader()
    before = RLPy.RGlobal.GetTime()
    RLPy.RGlobal.SetTime(time_at(frame))
    try:
        return reader()
    finally:
        RLPy.RGlobal.SetTime(before)


def clip_at(skeleton, time, frame_label):
    clip = skeleton.GetClipByTime(time)
    if clip is None:
        raise ToolError("No motion clip at frame %s. Load a motion there or call add_clip first." % frame_label)
    return clip


def motion_bone(skeleton, name):
    for bone in skeleton.GetAllAnimationBone() or []:
        if bone.GetName() == name:
            return bone
    raise ToolError("No motion bone named '%s'; call list_motion_bones for the names" % name)
