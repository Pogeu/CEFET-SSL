"""Regressões de inferência e da arena MAPPO."""
import importlib.util
import unittest

from treinamento.mappo import ACTIONS, INPUTS, PROGRESSIVE, features, hint, hint_progressive, load_actor, logits
from treinamento.planejador_tatico import Robot, World


def world(sign):
    def robot(i, x, y):
        return Robot(i, (sign * x, sign * y))
    return World(robot(0, 1., .25), (sign * 1.1, sign * .25), (0., 0.),
                 (robot(1, -.6, -.2), robot(2, 0., .25), robot(3, -3., 2.)),
                 (robot(0, 4., 0.), robot(1, 1., 2.5), robot(2, .5, -.5)), sign)


class ActorTests(unittest.TestCase):
    def test_rotating_the_attack_keeps_the_same_hint(self):
        self.assertEqual(features(world(1)), features(world(-1)))
        self.assertEqual(hint(world(1)), hint(world(-1)))
        self.assertIn(hint(world(1)), ACTIONS)
        self.assertEqual(hint_progressive(world(1)), hint_progressive(world(-1)))
        self.assertEqual(hint_progressive(world(1)), "pass")
        self.assertEqual(load_actor(PROGRESSIVE)["seed"], 601)

    def test_nearest_teammates_and_frozen_seed(self):
        obs = features(world(1))
        self.assertEqual(len(obs), INPUTS)
        self.assertEqual(obs[6:8], [-1 / 9, 0.])
        self.assertEqual(load_actor()["seed"], 601)
        self.assertEqual(load_actor()["steps"], 13107200)


@unittest.skipUnless(importlib.util.find_spec("torch"), "requer PyTorch opcional")
class ArenaTests(unittest.TestCase):
    def test_actor_matches_pytorch_for_either_team(self):
        import torch
        from treinamento.mappo import WEIGHTS
        from treinamento.mappo.arena import Arena
        from treinamento.mappo.avaliar import read_actor
        policies = [(read_actor(WEIGHTS, "cpu"), load_actor()),
                    (read_actor(PROGRESSIVE, "cpu"), load_actor(PROGRESSIVE))]
        env = Arena(1, "cpu", 7)
        robots = [[Robot(i, tuple(xy)) for i, xy in enumerate(side)] for side in env.pos[0].tolist()]
        for idx in range(6):
            team, me = divmod(idx, 3)
            carrier = robots[team][me]
            env.owner.fill_(idx)
            others = tuple(r for r in robots[team] if r != carrier)
            state = World(carrier, carrier.position, (0., 0.), others, tuple(robots[1 - team]), 1 - 2 * team)
            obs = env.observe()[0][0, team, me]
            torch.testing.assert_close(torch.tensor(features(state)), obs)
            for actor, params in policies:
                torch.testing.assert_close(torch.tensor(logits(features(state), params)), actor(obs))

    def test_shared_reward_and_progress_credit(self):
        import torch
        from treinamento.mappo.arena import Arena
        env = Arena(1, "cpu", 12, progress_bonus=.2)
        env.pos[0] = torch.tensor([[[0., 0.], [1., 0.], [3., 0.]],
                                   [[-3., -2.], [-3., 2.], [-1., -2.]]])
        env.owner.fill_(0)
        acts = torch.zeros(1, 2, 3, dtype=torch.long)
        acts[0, 0, 0] = 1
        reward, events = env.step(acts)
        self.assertTrue(events[0, 3])
        self.assertEqual(env.owner.item(), 2)
        self.assertGreater(reward.item(), .2)
        self.assertFalse(env.credit.item())
        # Uma segunda recepção com a mesma posse não rende outra bonificação.
        env.pos[0, 0] = torch.tensor([[3., 0.], [1., 0.], [0., 0.]])
        acts[0, 0, 0], acts[0, 0, 2] = 0, 1
        reward, events = env.step(acts)
        self.assertTrue(events[0, 3])
        self.assertLess(reward.item(), .2)

    def test_same_scenario_is_repeatable_and_all_players_act(self):
        import torch
        from treinamento.mappo.arena import Arena
        a, b = Arena(8, "cpu", 10), Arena(8, "cpu", 10)
        choices = torch.zeros(8, 2, 3, dtype=torch.long)
        before = a.pos.clone()
        a.step(choices)
        b.step(choices)
        torch.testing.assert_close(a.pos, b.pos)
        self.assertTrue((a.pos != before).any(-1).any(0).all())
