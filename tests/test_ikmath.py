import math
import random
import unittest

import _paths  # noqa: F401
from nomaddevs_bridge import ToolError
from ic_tools import ikmath as m


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def solve(shoulder, elbow, wrist, target):
    """Apply the solver's rotations the way the plugin does and return the new joints."""
    swing, swing_bend, clamped = m.two_bone(shoulder, elbow, wrist, target)
    new_elbow = add(shoulder, m.q_rotate(swing, m.sub(elbow, shoulder)))
    new_wrist = add(new_elbow, m.q_rotate(swing_bend, m.sub(wrist, elbow)))
    return new_elbow, new_wrist, clamped


class Quaternions(unittest.TestCase):
    def test_rotate_quarter_turn_about_z(self):
        q = m.q_axis_angle((0.0, 0.0, 1.0), math.pi / 2)
        x, y, z = m.q_rotate(q, (1.0, 0.0, 0.0))
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 1.0)
        self.assertAlmostEqual(z, 0.0)

    def test_product_order(self):
        # (a * b) applied to a vector turns it by b first, then by a.
        a = m.q_axis_angle((0.0, 0.0, 1.0), math.pi / 2)
        b = m.q_axis_angle((1.0, 0.0, 0.0), math.pi / 2)
        direct = m.q_rotate(m.q_mul(a, b), (0.0, 1.0, 0.0))
        stepwise = m.q_rotate(a, m.q_rotate(b, (0.0, 1.0, 0.0)))
        for got, want in zip(direct, stepwise):
            self.assertAlmostEqual(got, want)

    def test_conjugate_undoes(self):
        q = m.q_norm((0.3, -0.2, 0.5, 0.7))
        back = m.q_mul(q, m.q_conj(q))
        for got, want in zip(back, (0.0, 0.0, 0.0, 1.0)):
            self.assertAlmostEqual(got, want)

    def test_between(self):
        for start, end in (((1, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 0, 0)), ((1, 0, 0), (-1, 0, 0)), ((0.2, 3, -1), (4, -1, 2))):
            turned = m.unit(m.q_rotate(m.q_between(start, end), start))
            for got, want in zip(turned, m.unit(end)):
                self.assertAlmostEqual(got, want, places=6)


class TwoBone(unittest.TestCase):
    def test_reaches_targets_and_keeps_bone_lengths(self):
        rng = random.Random(7)
        for _ in range(300):
            shoulder = tuple(rng.uniform(-50, 50) for _ in range(3))
            elbow = add(shoulder, tuple(rng.uniform(-30, 30) for _ in range(3)))
            wrist = add(elbow, tuple(rng.uniform(-30, 30) for _ in range(3)))
            upper, lower = m.magnitude(m.sub(elbow, shoulder)), m.magnitude(m.sub(wrist, elbow))
            if upper < 1 or lower < 1:
                continue
            target = add(shoulder, tuple(rng.uniform(-70, 70) for _ in range(3)))
            if m.magnitude(m.sub(target, shoulder)) < 0.01:
                continue
            new_elbow, new_wrist, clamped = solve(shoulder, elbow, wrist, target)
            self.assertAlmostEqual(m.magnitude(m.sub(new_elbow, shoulder)), upper, places=6)
            self.assertAlmostEqual(m.magnitude(m.sub(new_wrist, new_elbow)), lower, places=6)
            self.assertLess(m.magnitude(m.sub(new_wrist, clamped)), 1e-5)
            distance = m.magnitude(m.sub(target, shoulder))
            if abs(upper - lower) + 0.01 < distance < upper + lower - 0.01:
                self.assertLess(m.magnitude(m.sub(clamped, target)), 1e-6)

    def test_out_of_reach_is_clamped_toward_the_target(self):
        shoulder, elbow, wrist = (0.0, 0.0, 0.0), (10.0, 0.0, 1.0), (20.0, 0.0, 0.0)
        _new_elbow, new_wrist, clamped = solve(shoulder, elbow, wrist, (0.0, 500.0, 0.0))
        self.assertAlmostEqual(clamped[0], 0.0, places=6)
        self.assertLess(clamped[1], 2 * math.sqrt(101.0))
        self.assertGreater(clamped[1], 2 * math.sqrt(101.0) - 0.01)
        self.assertLess(m.magnitude(m.sub(new_wrist, clamped)), 1e-5)

    def test_straight_limb_still_solves(self):
        new_elbow, new_wrist, clamped = solve((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (20.0, 0.0, 0.0), (0.0, 12.0, 0.0))
        self.assertLess(m.magnitude(m.sub(new_wrist, clamped)), 1e-5)
        self.assertAlmostEqual(m.magnitude(new_elbow), 10.0, places=6)

    def test_degenerate_limb_is_refused(self):
        with self.assertRaises(ToolError):
            m.two_bone((0, 0, 0), (0, 0, 0), (10, 0, 0), (5, 5, 0))
        with self.assertRaises(ToolError):
            m.two_bone((0, 0, 0), (10, 0, 0), (20, 0, 0), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
