import unittest
from pathlib import Path
from simulador.webots.jogo_aberto import classify, panel
from simulador.webots.jogo import inside_area
from simulador.webots.partida_arbitrada import safe_outlet
from treinamento.planejador_tatico import Robot, World, Decision
from simulador.webots.replays import grsim, vision, measurements, webots

ROOT = Path(__file__).resolve().parents[2]


def play(*steps):
    events = [dict(event="restart", team="blue"),dict(event="touch",team="blue",player=1)]
    for kind,team,i in steps:
        events.append(dict(event=kind, team=team, player=i, receiver=2))
    events.append(dict(event="goal",team=steps[-1][1],tick=100))
    return classify(events)[1][0]


class OpenPlay(unittest.TestCase):
    def test_deflection_and_direct_kick(self):
        self.assertFalse(play(("possession","blue",1),("shoot","blue",1),("touch","blue",2))["aberto"])
        self.assertFalse(play(("possession","blue",1),("shoot","blue",1),("touch","yellow",0))["aberto"])

    def test_pass_control_shot(self):
        event = play(("pass","blue",1),("possession","blue",2),("shoot","blue",2))
        self.assertTrue(event["aberto"])
        self.assertFalse(event["troca"])

    def test_recovery_and_restart(self):
        goal = play(("possession","yellow",3),("shoot","yellow",3))
        self.assertTrue(goal["aberto"] and goal["troca"])
        goal = play(("possession","yellow",3),("restart","yellow",1),
                    ("touch","yellow",1),("possession","yellow",1),("shoot","yellow",1))
        self.assertFalse(goal["aberto"])

    def test_both_sides_protected(self):
        for side in (1,-1):
            self.assertTrue(inside_area((3.41*side,.95)))
            self.assertFalse(inside_area((3.4*side,0.)))
            self.assertFalse(inside_area((4.1*side,1.15)))
        self.assertTrue(all(c.get("check_area") for c in panel("vertical",7101,120)))

    def test_clearance_never_returns_to_central_defender(self):
        for s in (-1,1):
            world = World(Robot(1,(-3*s,2.6)),(-2.9*s,2.6),(0.,0.),
                          (Robot(2,(-2*s,.7)),Robot(4,(.6*s,2.1))),
                          (Robot(3,(-1.9*s,.7)),),s)
            original = Decision("pass",(-2*s,.7),2,.5,())
            plan = safe_outlet(world,original)
            self.assertEqual(plan.receiver_id,4)
            self.assertGreater(plan.target[0]*s,0.)
            self.assertGreater(plan.target[1],1.5)
            self.assertIs(safe_outlet(world,plan),plan)


class History(unittest.TestCase):
    def test_historical_sources(self):
        self.assertEqual(len(list(grsim(ROOT/"treinos.jsonl"))),60)
        clips = list(vision(ROOT/"lances.js"))
        self.assertEqual(len(clips),3)
        for clip in clips:
            for frame in clip["frames"]:
                self.assertEqual(len(frame["ids"]),len(frame["players"]))
        cases = list(measurements(ROOT/"execucoes/v04-20261230190831209/eventos.jsonl"))
        self.assertEqual(len(cases),30)
        self.assertEqual(sum(len(c["frames"]) for c in cases),390)
        game, = webots(ROOT/"execucoes/webots-20261231T034355Z/replay.json")
        self.assertEqual(sum(e["event"]=="goal" for e in game["events"]),sum(game["score"].values()))
