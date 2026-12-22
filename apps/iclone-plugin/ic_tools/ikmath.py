"""Quaternion and two-bone IK maths. Pure Python, no host application needed.

Quaternions are (x, y, z, w) tuples and the product is the Hamilton product.
Vectors and points are (x, y, z) tuples.
"""

import math

from nomaddevs_bridge import ToolError


def q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def q_conj(a):
    return (-a[0], -a[1], -a[2], a[3])


def q_norm(a):
    size = math.sqrt(sum(part * part for part in a)) or 1.0
    return tuple(part / size for part in a)


def q_angle(a, b):
    dot = abs(sum(x * y for x, y in zip(a, b)))
    return 2.0 * math.acos(max(-1.0, min(1.0, dot)))


def q_rotate(q, v):
    return q_mul(q_mul(q, (v[0], v[1], v[2], 0.0)), q_conj(q))[:3]


def q_axis_angle(axis, angle):
    half = angle / 2.0
    scale = math.sin(half)
    return (axis[0] * scale, axis[1] * scale, axis[2] * scale, math.cos(half))


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def magnitude(a):
    return math.sqrt(dot(a, a))


def unit(a):
    size = magnitude(a)
    if size < 1e-9:
        return None
    return (a[0] / size, a[1] / size, a[2] / size)


def perpendicular(a):
    """Any unit vector at a right angle to a."""
    other = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
    return unit(cross(a, other))


def q_between(start, end):
    """Shortest rotation that turns direction start into direction end."""
    start, end = unit(start), unit(end)
    cosine = max(-1.0, min(1.0, dot(start, end)))
    if cosine > 1.0 - 1e-10:
        return (0.0, 0.0, 0.0, 1.0)
    if cosine < -1.0 + 1e-10:
        return q_axis_angle(perpendicular(start), math.pi)
    return q_axis_angle(unit(cross(start, end)), math.acos(cosine))


def two_bone(shoulder, elbow, wrist, target):
    """Analytic two-bone IK in world space.

    Returns (rotation for the upper bone, rotation for the lower bone, the
    target after clamping to the limb's reach). Both rotations are world-space
    deltas to apply in front of the bones' current world rotations.
    """
    upper = magnitude(sub(elbow, shoulder))
    lower = magnitude(sub(wrist, elbow))
    to_target = sub(target, shoulder)
    distance = magnitude(to_target)
    if upper < 1e-4 or lower < 1e-4 or distance < 1e-6:
        raise ToolError("The limb cannot reach that position")
    reach = min(max(distance, abs(upper - lower) + 1e-3), upper + lower - 1e-3)
    direction = unit(to_target)
    target = (shoulder[0] + direction[0] * reach, shoulder[1] + direction[1] * reach, shoulder[2] + direction[2] * reach)
    to_shoulder = sub(shoulder, elbow)
    to_wrist = sub(wrist, elbow)
    hinge = unit(cross(to_shoulder, to_wrist)) or perpendicular(unit(to_wrist))
    cosine_now = max(-1.0, min(1.0, dot(unit(to_shoulder), unit(to_wrist))))
    cosine_new = max(-1.0, min(1.0, (upper * upper + lower * lower - reach * reach) / (2.0 * upper * lower)))
    bend = q_axis_angle(hinge, math.acos(cosine_new) - math.acos(cosine_now))
    bent = q_rotate(bend, to_wrist)
    bent_wrist = (elbow[0] + bent[0], elbow[1] + bent[1], elbow[2] + bent[2])
    swing = q_between(sub(bent_wrist, shoulder), sub(target, shoulder))
    return swing, q_norm(q_mul(swing, bend)), target
