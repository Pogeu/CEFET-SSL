from pathlib import Path
import math
import tempfile
import unittest

from simulador.webots.analise_duelos import analyze, passes
from simulador.webots.fisica import DT, guard
from simulador.webots.jogo import matches, formation, receive, summarize

DATA = Path(__file__).resolve().parents[2]/"execucoes"


class IntegrationTests(unittest.TestCase):
    def test_ablation_preserves_the_same_teams_and_formation(self):
        for a, b in [("transicao","aproximacao"), ("reserva","reserva-freio")]:
            left, right = matches(a), matches(b)
            self.assertEqual(len(left), len(right))
            for x, y in zip(left, right):
                self.assertTrue(y.pop("brake"))
                self.assertFalse(x.pop("brake", False))
                self.assertEqual(x, y)
                ball, robots = formation(x["kickoff"], x["offset"], True, x.get("reserved",False))
                self.assertEqual(len(robots), 12)
                self.assertAlmostEqual(math.dist(robots[x["kickoff"],1][:2], ball), .113)
                for key,p in robots.items():
                    for other,q in robots.items():
                        if key != other:
                            self.assertGreater(math.dist(p[:2],q[:2]), .18)

    def test_guard_speed_and_acceleration_in_two_dimensions(self):
        last = (0.,0.)
        for step in range(100):
            ball = (3.928 + step*.003, 2.613 - step*.02)
            velocity = guard("cobertura", 1, (4.35,0.), last, ball, (1.6,-6.1))
            self.assertLessEqual(math.hypot(*velocity), 2.2 + 1e-8)
            self.assertLessEqual(math.dist(last, velocity), 6*DT + 1e-8)
            last = velocity

    def test_receive_brakes_on_arrival(self):
        for touch in (True, False):
            vx, vy = receive((0.,0.), (1.5,0.), (.12,0.), touch)
            self.assertAlmostEqual(vx, 1.5 - 6*DT)
            self.assertEqual(vy, 0.)

    def test_short_and_late_receipts_and_round_end(self):
        row = {"frames":[{"tick":t,"ball":[0.,0.]} for t in range(0,220,10)],"events":[]}
        for tick, delay in [(0,50),(60,120),(190,None)]:
            row["events"].append(dict(tick=tick,event="pass",player=1,receiver=2,
                                      team="blue",target=[1.,0.],speed=4.5))
            if delay:
                row["events"].append(dict(tick=tick+delay,event="possession",player=2,team="blue"))
        row["events"].extend([dict(tick=202,event="restart"),
                              dict(tick=205,event="possession",team="blue",player=2)])
        self.assertEqual([p["result"] for p in passes(row)],
                         ["destinatario_rapido","destinatario_tardio","sem_posse"])

    def test_archived_duels(self):
        stats = analyze(DATA/"v06-duelos-20270101T221045822781Z")
        self.assertEqual(stats["cases"],36)
        self.assertEqual(stats["cycles"],36000)
        self.assertEqual(stats["scores"]["tatico-v05"]["pro"],4)

    def test_rejects_incomplete_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/"jogos.jsonl").write_text("")
            with self.assertRaises(ValueError):
                summarize(p, {"cases":matches("duelos"), "suite":"duelos"})
