"""Motion bones: list, read a pose, key the motion layer, key an IK effector."""

import math

import RLPy

from . import rl
from .ikmath import (
    q_mul as _q_mul,
    q_conj as _q_conj,
    q_norm as _q_norm,
    q_angle as _q_angle,
    q_rotate as _q_rotate,
    q_axis_angle as _q_axis_angle,
    sub as _sub,
    dot as _dot,
    cross as _cross,
    magnitude as _length,
    unit as _unit,
    perpendicular as _perpendicular,
    q_between as _q_between,
    two_bone as _two_bone,
)

AVATAR = dict(rl.NAME)
_POSITION = ["Position/Position" + axis for axis in rl.AXES]
_ROTATION = ["Rotation/Rotation" + axis for axis in rl.AXES]

EFFECTORS = ("LeftHand", "RightHand", "LeftFoot", "RightFoot", "Hip")


# Quaternions are (x, y, z, w) tuples; see ikmath.py.
def _q(q):
    return (float(q.x), float(q.y), float(q.z), float(q.w))


def _rl_quat(q):
    out = RLPy.RQuaternion()
    out.SetX(q[0])
    out.SetY(q[1])
    out.SetZ(q[2])
    out.SetW(q[3])
    return out


def _layer(clip, bone):
    control = clip.GetControl("Layer", bone)
    if control is None:
        raise rl.ToolError("Bone '%s' has no motion layer track" % bone.GetName())
    return control


def _layer_values(clip, bone, clip_time):
    block = _layer(clip, bone).GetDataBlock()
    return {
        "rotation": [rl.degrees(rl.read_channel(block, channel, clip_time)) for channel in _ROTATION],
        "position": [round(rl.read_channel(block, channel, clip_time), 5) for channel in _POSITION],
    }


def _pose(avatar, bone, frame):
    skeleton = rl.skeleton_of(avatar)

    def read():
        time = RLPy.RGlobal.GetTime()
        info = {
            "avatar": avatar.GetName(),
            "bone": bone.GetName(),
            "frame": rl.frame_of(time),
            "local": rl.describe_transform(bone.LocalTransform()),
            "world": rl.describe_transform(bone.WorldTransform()),
        }
        clip = skeleton.GetClipByTime(time)
        info["layer_offset"] = _layer_values(clip, bone, clip.SceneTimeToClipTime(time)) if clip is not None else None
        return info

    return rl.at_frame(frame, read)


def _point(vector):
    return (float(vector.x), float(vector.y), float(vector.z))


def _key_local_rotation(clip, clip_time, bone, new_local):
    """Key the motion layer so the bone's local rotation becomes new_local."""
    control = _layer(clip, bone)
    layer = RLPy.RTransform()
    control.GetValue(clip_time, layer)
    layer_rotation = _q_norm(_q(layer.R()))
    # local = layer * base (measured in iClone 8.7): keep the base, replace the layer.
    base = _q_mul(_q_conj(layer_rotation), _q_norm(_q(bone.LocalTransform().R())))
    new_layer = _q_norm(_q_mul(new_local, _q_conj(base)))
    rl.ok(control.SetValue(clip_time, RLPy.RTransform(RLPy.RVector3(1, 1, 1), _rl_quat(new_layer), layer.T())), "key bone %s" % bone.GetName())


def _motion_parent(bone, motion_names):
    parent = bone.GetParent()
    if parent is None or parent.GetName() not in motion_names:
        raise rl.ToolError("Bone '%s' has no motion bone above it" % bone.GetName())
    return parent


def register(tools):
    @tools.tool("list_motion_bones", "Names of the bones that carry motion on a character, each with its parent bone. Changes nothing.", {"avatar": AVATAR})
    def list_motion_bones(args):
        avatar = rl.find_avatar(args.get("avatar"))
        rows = []
        for bone in rl.skeleton_of(avatar).GetAllAnimationBone() or []:
            parent = bone.GetParent()
            rows.append({"name": bone.GetName(), "parent": parent.GetName() if parent is not None else None})
        return {"avatar": avatar.GetName(), "count": len(rows), "bones": rows}

    @tools.tool(
        "get_bone_pose",
        "Local and world transform of a motion bone (cm, Euler degrees, quaternion) and its motion-layer offset, at a frame or at the playhead. Changes nothing; the playhead returns to where it was.",
        {"bone": dict(rl.NAME, required=True), "frame": rl.FRAME, "avatar": AVATAR},
    )
    def get_bone_pose(args):
        avatar = rl.find_avatar(args.get("avatar"))
        return _pose(avatar, rl.motion_bone(rl.skeleton_of(avatar), args["bone"]), args.get("frame"))

    @tools.tool(
        "set_bone_key",
        "Key a motion bone on the motion layer at a frame. 'rotation' (Euler degrees) and 'position' (cm) are offsets added on top of the clip's motion, "
        "so 0, 0, 0 means the unchanged motion. A motion clip must cover the frame. The playhead moves to the frame.",
        {
            "bone": dict(rl.NAME, required=True),
            "frame": dict(rl.FRAME, required=True),
            "rotation": rl.VEC3,
            "position": rl.VEC3,
            "avatar": AVATAR,
        },
        changes_scene=True,
    )
    def set_bone_key(args):
        if "rotation" not in args and "position" not in args:
            raise rl.ToolError("Give rotation, position or both")
        avatar = rl.find_avatar(args.get("avatar"))
        skeleton = rl.skeleton_of(avatar)
        bone = rl.motion_bone(skeleton, args["bone"])
        time = rl.time_at(args["frame"])
        clip = rl.clip_at(skeleton, time, args["frame"])
        clip_time = clip.SceneTimeToClipTime(time)
        block = _layer(clip, bone).GetDataBlock()
        writes = []
        if "rotation" in args:
            writes += zip(_ROTATION, [math.radians(value) for value in args["rotation"]])
        if "position" in args:
            writes += zip(_POSITION, args["position"])
        for channel, value in writes:
            rl.ok(block.SetData(channel, clip_time, rl.variant(value)), "key %s" % channel)
        rl.refresh(avatar, time)
        return _pose(avatar, bone, None)

    @tools.tool(
        "set_effector_key",
        "Move a hand, a foot or the hip to a world position (cm) at a frame and key the result on the motion layer. "
        "Hands and feet use a two-bone IK solve done by the bridge: the upper and lower limb bones are keyed and the hand or foot keeps its world rotation, "
        "or takes 'rotation' (world Euler degrees) when given. For a foot the FK pose is baked into the IK effectors at that frame before and after the key, which can also settle the other foot. "
        "'Hip' moves the hip bone and the body follows. "
        "A target out of reach is clamped to the limb's length. A motion clip must cover the frame. The playhead moves to the frame.",
        {
            "effector": {"type": "string", "enum": list(EFFECTORS), "required": True},
            "frame": dict(rl.FRAME, required=True),
            "position": dict(rl.VEC3, required=True),
            "rotation": rl.VEC3,
            "avatar": AVATAR,
        },
        changes_scene=True,
    )
    def set_effector_key(args):
        avatar = rl.find_avatar(args.get("avatar"))
        skeleton = rl.skeleton_of(avatar)
        hik = avatar.GetHikEffectorComponent()
        effector = getattr(RLPy, "EHikEffector_" + args["effector"], None)
        if hik is None or effector is None:
            raise rl.ToolError("This character has no HumanIK effector '%s'" % args["effector"])
        time = rl.time_at(args["frame"])
        clip = rl.clip_at(skeleton, time, args["frame"])
        clip_time = clip.SceneTimeToClipTime(time)
        is_foot = args["effector"] in ("LeftFoot", "RightFoot")
        end = hik.GetBone(effector)
        if end is None:
            raise rl.ToolError("Effector '%s' is not mapped to a bone on this character" % args["effector"])
        motion_names = set(bone.GetName() for bone in skeleton.GetAllAnimationBone() or [])
        wanted = tuple(float(value) for value in args["position"])
        if args["effector"] == "Hip" and "rotation" in args:
            raise rl.ToolError("'rotation' is not supported for the Hip; use set_bone_key")
        end_rotation = None
        if "rotation" in args:
            matrix = RLPy.RMatrix3.FromEulerAngle(RLPy.EEulerOrder_XYZ, *[math.radians(value) for value in args["rotation"]])
            if isinstance(matrix, (list, tuple)):
                matrix = matrix[0]
            turned = RLPy.RQuaternion()
            turned.FromRotationMatrix(matrix)
            end_rotation = _q_norm(_q(turned))

        def settle():
            # iClone keeps the feet on their IK effectors, so the leg bones do not
            # show the FK pose until it is baked into the effectors.
            if is_foot:
                rl.ok(skeleton.BakeFkToIk(time, False), "bake FK to IK")
            rl.refresh(avatar, time)

        def solve_once():
            if args["effector"] == "Hip":
                parent = end.GetParent()
                parent_rotation = _q_norm(_q(parent.WorldTransform().R())) if parent is not None else (0.0, 0.0, 0.0, 1.0)
                shift = list(_q_rotate(_q_conj(parent_rotation), _sub(wanted, _point(end.WorldTransform().T()))))
                if parent is not None:
                    shift = [value / scale if abs(scale) > 1e-6 else value for value, scale in zip(shift, _point(parent.WorldTransform().S()))]
                block = _layer(clip, end).GetDataBlock()
                for channel, value in zip(_POSITION, shift):
                    rl.ok(block.SetData(channel, clip_time, rl.variant(rl.read_channel(block, channel, clip_time) + value)), "key %s" % channel)
                return wanted, [end.GetName()]
            lower = _motion_parent(end, motion_names)
            upper = _motion_parent(lower, motion_names)
            root = upper.GetParent()
            root_rotation = _q_norm(_q(root.WorldTransform().R())) if root is not None else (0.0, 0.0, 0.0, 1.0)
            keep = end_rotation or _q_norm(_q(end.WorldTransform().R()))
            swing, swing_bend, target = _two_bone(
                _point(upper.WorldTransform().T()), _point(lower.WorldTransform().T()), _point(end.WorldTransform().T()), wanted
            )
            new_upper = _q_norm(_q_mul(swing, _q_norm(_q(upper.WorldTransform().R()))))
            new_lower = _q_norm(_q_mul(swing_bend, _q_norm(_q(lower.WorldTransform().R()))))
            # world = parent * local, so local = parent^-1 * world.
            _key_local_rotation(clip, clip_time, upper, _q_mul(_q_conj(root_rotation), new_upper))
            _key_local_rotation(clip, clip_time, lower, _q_mul(_q_conj(new_upper), new_lower))
            _key_local_rotation(clip, clip_time, end, _q_mul(_q_conj(new_lower), keep))
            return target, [upper.GetName(), lower.GetName(), end.GetName()]

        # The first solve can start from a pose iClone has not re-evaluated yet,
        # so measure the result and solve again until the bone is on the target.
        settle()
        if end_rotation is None and args["effector"] != "Hip":
            end_rotation = _q_norm(_q(end.WorldTransform().R()))
        passes = 0
        while True:
            passes += 1
            target, keyed = solve_once()
            settle()
            reached = rl.vec(end.WorldTransform().T())
            error = _length(_sub(reached, target))
            if error <= 0.05 or passes >= 4:
                break
        return {
            "avatar": avatar.GetName(),
            "effector": args["effector"],
            "bone": end.GetName(),
            "frame": args["frame"],
            "requested": list(wanted),
            "target_within_reach": [round(value, 5) for value in target],
            "reached": reached,
            "distance_to_target_cm": round(error, 3),
            "on_target": error <= 0.05,
            "clamped_to_reach": _length(_sub(wanted, target)) > 0.01,
            "solve_passes": passes,
            "keyed_bones": keyed,
        }
