import unittest

from treinar import Episode, greedy_action, heuristic_action, state_key, train


class TrainingTests(unittest.TestCase):
    def test_state_key_has_expected_discrete_features(self):
        state = state_key(False, (-2.0, 0.0), 0.0, (0.0, 0.0), (-1.5, 0.0))
        self.assertEqual(state, "h0-d2-x1-p1-a0")

    def test_heuristic_chooses_interception_without_possession(self):
        self.assertEqual(heuristic_action("h0-d2-x1-p0-a0"), "intercept")

    def test_training_is_deterministic_for_a_fixed_seed(self):
        first, first_returns = train(120, 91)
        second, second_returns = train(120, 91)
        self.assertEqual(first, second)
        self.assertEqual(first_returns, second_returns)

    def test_unknown_state_uses_documented_heuristic_fallback(self):
        self.assertEqual(greedy_action({}, "h1-d0-x2-p0-a0"), "shoot")

    def test_episode_ends_at_goal_or_step_limit(self):
        episode = Episode(3)
        for _ in range(90):
            _, _, done = episode.step(heuristic_action(episode.state()))
            if done:
                break
        self.assertTrue(done)


if __name__ == "__main__":
    unittest.main()
