import math
import unittest

from simulador.webots.fisica06 import (
    BALL, Control, DT, crossing, rolling, keeper_velocity, boundary,
)


class PhysicsTests(unittest.TestCase):
    def test_rolling_stops_and_never_reverses(self):
        self.assertEqual(rolling((.004, 0.)), (0., 0.))
        self.assertEqual(rolling((0., 0.)), (0., 0.))
        self.assertAlmostEqual(math.hypot(*rolling((3., -4.))), 5. - .6*DT)

    def test_no_intersection_for_outgoing_slow_or_vertical_ball(self):
        for v in [(-3., 0.), (.1, .2), (0., 3.)]:
            self.assertIsNone(crossing((2., 0.), v, 4.35))
        t, y = crossing((1., 2.), (4., -3.), 3.)
        self.assertAlmostEqual(y, .5)
        self.assertAlmostEqual(5*t - .3*t*t, 2.5)

    def test_mirrored_saves_respect_acceleration(self):
        for mode in ("plano", "linha", "seguidor"):
            v = keeper_velocity(mode, 1, 0., .2, (2., .3), (5., -1.))
            self.assertLessEqual(abs(v - .2), 6*DT + 1e-8)
            self.assertAlmostEqual(-v, keeper_velocity(mode, -1, -0., -.2, (-2., -.3), (-5., 1.)))

    def test_entire_ball_crosses_goal_and_touchline(self):
        self.assertIsNone(boundary((4.49, 0.), (4.51, 0.)))
        self.assertEqual(boundary((4.49, 0.), (4.53, .01)), "blue")
        self.assertEqual(boundary((-4.49, 0.), (-4.53, .01)), "yellow")
        self.assertEqual(boundary((4., .49), (4.6, .49)), "out")
        self.assertEqual(boundary((4., 2.99), (4.6, 3.3)), "out")
        self.assertEqual(boundary((4.5, .46), (4.6, .49)), "blue")

    def test_control_requires_real_touch_and_continuity(self):
        base = dict(distance=.09+BALL, angle=0., relative=0., touch=True)
        for failure in [dict(contested=True), dict(angle=1.4), dict(relative=1.2),
                        dict(distance=.13), dict(visible=False), dict(touch=False)]:
            evidence = Control()
            for i in range(26):
                self.assertEqual(evidence.update(i*DT, **base), i == 25)
            for i in range(26, 36):
                evidence.update(i*DT, **(base | failure))
            self.assertFalse(evidence.held)
            self.assertFalse(evidence.update(36*DT, **base))

    def test_proximity_and_brief_touch_are_not_possession(self):
        control = Control()
        for i in range(100):
            self.assertFalse(control.update(i*DT, distance=.113, angle=0.,
                                            relative=.1, touch=(i == 10)))
