import unittest

from planejador_tatico import (
    PossessionTracker,
    Robot,
    World,
    assign_dynamic_marks,
    choose_action,
    mark_target,
    predict_goalkeeper_target,
    predict_receiver,
    support_target,
)


class TacticalPlannerTests(unittest.TestCase):
    def test_receiver_prediction_leads_a_moving_teammate(self):
        receiver = Robot(3, (1.0, 0.0), (1.0, 0.0))
        target, flight_time, reachable = predict_receiver((0.0, 0.0), receiver)
        self.assertGreater(target[0], receiver.position[0])
        self.assertGreater(flight_time, 0.0)
        self.assertGreater(reachable, 0.8)

    def test_open_shot_is_selected_and_is_deterministic(self):
        world = World(
            carrier=Robot(2, (3.35, 0.0), heading=0.0),
            ball=(3.48, 0.0),
            ball_velocity=(0.0, 0.0),
            teammates=(Robot(3, (2.2, -1.0)),),
            opponents=(Robot(0, (4.12, 1.15), goalkeeper=True), Robot(1, (2.2, -1.1))),
            attack=1,
        )
        self.assertEqual(choose_action(world), choose_action(world))
        self.assertEqual(choose_action(world).action, "shoot")

    def test_protect_holds_position_instead_of_repeated_retreat(self):
        world = World(
            Robot(2, (1.0, 0.0), heading=0.0), (1.13, 0.0), (0.0, 0.0), (),
            (Robot(0, (4.1, 0.0), goalkeeper=True), Robot(1, (1.1, 0.0)),
             Robot(3, (0.9, 0.1)), Robot(4, (1.0, -0.1))),
            1,
        )
        decision = choose_action(world)
        self.assertEqual(decision.action, "protect")
        self.assertAlmostEqual(decision.target[0], world.carrier.position[0])
        self.assertAlmostEqual(decision.target[1], world.carrier.position[1])

    def test_pass_candidate_behind_ball_is_rejected(self):
        world = World(
            Robot(2, (0.0, 0.0), heading=0.0), (0.32, 0.0), (0.0, 0.0),
            (Robot(3, (0.24, 0.5)),),
            (Robot(0, (4.1, 0.0), goalkeeper=True), Robot(1, (2.0, 1.6))),
            1,
        )
        decision = choose_action(world)
        self.assertNotEqual(decision.action, "pass")

    def test_goalkeeper_tracks_projected_crossing_within_goal_and_speed_limits(self):
        keeper = Robot(0, (-4.08, 0.0), goalkeeper=True)
        target = predict_goalkeeper_target(keeper, (0.0, 0.0), (-4.0, 1.0), -4.5)
        self.assertAlmostEqual(target[0], -4.08)
        self.assertAlmostEqual(target[1], 0.43)

    def test_goalkeeper_does_not_project_a_ball_moving_away_from_goal(self):
        keeper = Robot(0, (-4.08, 0.1), goalkeeper=True)
        target = predict_goalkeeper_target(keeper, (0.0, -0.2), (3.0, 0.0), -4.5)
        self.assertAlmostEqual(target[1], -0.2)

    def test_dynamic_marking_excludes_goalkeeper_and_assigns_unique_targets(self):
        defenders = (
            Robot(0, (-4.08, 0.0), goalkeeper=True),
            Robot(1, (-1.0, -1.0)),
            Robot(2, (0.0, 1.0)),
        )
        threats = (Robot(4, (-2.0, 0.2)), Robot(5, (1.2, -0.1), (0.8, 0.0)))
        assignments = assign_dynamic_marks(defenders, threats, (0.0, 0.0), -4.5,
                                           attack_to_own_goal=-1)
        self.assertEqual(set(assignments), {1, 2})
        self.assertEqual(set(assignments.values()), {4, 5})

    def test_mark_target_sits_between_attacker_and_own_goal(self):
        opponent = Robot(5, (1.5, 0.8))
        target = mark_target(opponent, -4.5)
        self.assertLess(target[0], opponent.position[0])
        self.assertLess(abs(target[1]), abs(opponent.position[1]))

    def test_support_target_is_inside_field_and_not_carrier_position(self):
        carrier = Robot(2, (1.0, 0.0))
        supporter = Robot(3, (1.3, 0.8))
        target = support_target(supporter, carrier, (supporter, Robot(4, (-0.5, -1.0))),
                                (Robot(0, (4.1, 0.0), goalkeeper=True),), 1)
        self.assertLessEqual(abs(target[0]), 4.15)
        self.assertLessEqual(abs(target[1]), 2.65)
        self.assertNotEqual(target, carrier.position)

    def test_possession_requires_sustained_aligned_low_speed_evidence(self):
        tracker = PossessionTracker()
        phases = [tracker.update(dt=0.05, ball_visible=True, distance_to_ball=0.12,
                                 heading_error=0.1, relative_speed=0.3,
                                 rival_distance=0.6) for _ in range(4)]
        self.assertEqual(phases[-1], "control")
        self.assertNotEqual(phases[0], "control")

    def test_possession_distinguishes_alignment_and_contest(self):
        tracker = PossessionTracker()
        self.assertEqual(tracker.update(dt=0.05, ball_visible=True, distance_to_ball=0.11,
                                        heading_error=0.4, relative_speed=0.2,
                                        rival_distance=0.8), "align")
        self.assertEqual(tracker.update(dt=0.05, ball_visible=True, distance_to_ball=0.11,
                                        heading_error=0.1, relative_speed=0.2,
                                        rival_distance=0.10), "contest")

    def test_possession_tolerates_short_visibility_gap_then_marks_long_gap_lost(self):
        tracker = PossessionTracker()
        for _ in range(4):
            tracker.update(dt=0.05, ball_visible=True, distance_to_ball=0.11,
                           heading_error=0.1, relative_speed=0.2, rival_distance=0.8)
        self.assertEqual(tracker.update(dt=0.10, ball_visible=False, distance_to_ball=0.11,
                                        heading_error=0.1, relative_speed=0.2), "control")
        self.assertEqual(tracker.update(dt=0.10, ball_visible=False, distance_to_ball=0.11,
                                        heading_error=0.1, relative_speed=0.2), "lost")


if __name__ == "__main__":
    unittest.main()
