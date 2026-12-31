import unittest

from simulador.webots.estrategia import (
    choose_action,
    choose_shot_target,
    heuristic_action,
    predictive_pass_target,
    state_key,
)


class StrategyTests(unittest.TestCase):
    def test_state_key_matches_training_dimensions(self):
        self.assertEqual(
            state_key(True, (2.0, 0.0), 0.0, (2.1, 0.0), (3.0, 0.0)),
            "h1-d0-x2-p0-a0",
        )

    def test_unknown_policy_state_uses_training_heuristic(self):
        state = "h1-d0-x2-p0-a0"
        self.assertEqual(choose_action(state, {}), heuristic_action(state))
        self.assertEqual(choose_action(state, {state: "shoot"}), "shoot")

    def test_shot_avoids_goalkeeper_in_center_lane(self):
        target, clearance = choose_shot_target((3.0, 0.0), 1, [(4.08, 0.0)])
        self.assertNotEqual(target[1], 0.0)
        self.assertLessEqual(abs(target[1]), 0.38)
        self.assertGreater(clearance, 0.1)

    def test_predictive_pass_prefers_forward_teammate_with_clear_lane(self):
        target = predictive_pass_target(
            (0.0, 0.0),
            1,
            [(1.4, -0.7), (1.0, 0.9)],
            [(0.7, -0.7)],
        )
        self.assertEqual(target, (1.0, 0.9))


if __name__ == "__main__":
    unittest.main()
