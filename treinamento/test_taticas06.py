"""Regressões das táticas SSL. Nenhum acesso ao Webots em execução."""
import math
import unittest

from simulador.webots.fisica06 import boundary
from treinamento import taticas06 as policy
from treinamento.avaliar_taticas06 import LAYOUTS, calibration, marking, observations, scene
from treinamento.planejador_tatico import Robot, World, distance


class Tactics06Tests(unittest.TestCase):
    def test_arrival_rejects_unreachable_target(self):
        v = policy.PASS_SPEED
        stop = v * v / (2 * policy.DRAG)
        self.assertAlmostEqual(policy.arrival(stop, v), v / policy.DRAG)
        self.assertTrue(math.isinf(policy.arrival(stop + .001, v)))
        self.assertEqual(policy.arrival(0., v), 0.)

    def test_pass_predicts_motion_and_accounts_for_deceleration(self):
        ball, receiver = (0., 0.), Robot(3, (2., .4), (.25, .6))
        target = policy.predict(ball, receiver)
        t = policy.arrival(distance(ball, target), policy.PASS_SPEED)
        self.assertAlmostEqual(target[1], .4 + .6 * t, delta=.002)
        self.assertGreater(t, distance(ball, target) / policy.PASS_SPEED)

    def test_pass_target_outside_field_or_inside_box_is_rejected(self):
        self.assertIsNone(policy.predict((0., 0.), Robot(2, (2., 2.7), (0., .8))))
        self.assertIsNone(policy.predict((2., 0.), Robot(2, (3.8, .2))))

    def test_hint_cannot_force_a_blocked_shot_or_invent_a_receiver(self):
        victim = Robot(2, (1.5, 0.))
        carrier = Robot(1, (1., 0.))
        keeper = Robot(0, (3., .8), goalkeeper=True)
        world = World(carrier, (1.11, 0.), (0., 0.), (keeper,), (victim,))
        self.assertNotEqual(policy.choose(world, "shoot").action, "shoot")
        self.assertNotEqual(policy.choose(world, "pass").action, "pass")
        with self.assertRaises(ValueError):
            policy.choose(world, "chip")

    def test_correct_receiver_and_valid_signal(self):
        world = World(Robot(1, (1., 0.)), (1.11, 0.), (0., 0.),
                      (Robot(2, (2.5, 1.), (.2, .5)),), (Robot(3, (1.5, 0.)),))
        result = policy.choose(world, "pass")
        self.assertEqual((result.action, result.receiver_id), ("pass", 2))
        self.assertGreater(result.target[1], 1.)
        self.assertTrue(0 < result.metric("receive_probability") < 1)

    def test_center_blocker_closes_only_an_angular_interval(self):
        r = Robot(0, (4.35, 0.), goalkeeper=True)
        attempt = policy.shot((1.3, 0.), (r,), 1)
        self.assertTrue(.12 < abs(attempt.target[1]) < .5)
        self.assertGreater(attempt.metric("open_rad"), 0.)

    def test_lateral_target_respects_whole_ball_crossing(self):
        for side, expected in ((1, "blue"), (-1, "yellow")):
            ball = (3.928 * side, 2.613 * side)
            target = policy.shot(ball, (), side).target
            after = tuple(x + 1.1 * (y - x) for x, y in zip(ball, target))
            self.assertEqual(boundary(ball, after), expected)
        self.assertIsNone(policy.shot((4.4, 2.613), (), 1))

    def test_tactical_choice_is_rotation_equivariant(self):
        for layout in LAYOUTS:
            for i in range(12):
                a = policy.choose(scene(layout, i, 1))
                b = policy.choose(scene(layout, i, -1))
                self.assertEqual((a.action, a.receiver_id), (b.action, b.receiver_id))
                self.assertAlmostEqual(a.target[0], -b.target[0])
                self.assertAlmostEqual(a.target[1], -b.target[1])

    def test_assign_avoids_goalkeepers_and_considers_surplus_defenders(self):
        defenders = (Robot(1, (.4, .2)), Robot(2, (-2.5, 0.)), Robot(0, (-4., 0.), goalkeeper=True))
        threats = (Robot(0, (0., 0.), goalkeeper=True), Robot(4, (-2., 0.)))
        self.assertEqual(policy.assign(defenders, threats, (0., 0.), -4.5, {}), {2: 4})
        self.assertEqual(policy.assign((), threats, (0., 0.), -4.5, {}), {})

    def test_mark_target_respects_keeper_zone(self):
        self.assertEqual(policy.mark_target(Robot(4, (-3.3, 0.)), -4.5), (-3.4, 0.))

    def test_switch_cost_dampens_jitter_but_allows_genuine_switch(self):
        noisy = marking(0., "pressao", 1)
        stable = marking(.12, "pressao", 1)
        self.assertLess(stable["switches"], noisy["switches"])
        self.assertEqual(marking(.12, "cruzamento", 1)["switches"], 2)

    def test_logistic_fit_uses_only_earlier_frames_and_separate_offsets(self):
        rows, excluded = observations()
        self.assertTrue(all(r["frame"] < r["time"] for r in rows))
        self.assertEqual(excluded["unresolved"], 2)
        result = calibration(rows)
        self.assertEqual(sum(group["n_test"] for group in result), len(rows))
        self.assertEqual(result[-1]["test_offset"], .8)
        for expected, actual in zip(policy.PASS_COEF, result[-1]["coefficients"]):
            self.assertAlmostEqual(expected, actual, places=9)
