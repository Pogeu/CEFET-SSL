import copy
import itertools
import math
import unittest

from simulador.webots.autoref import AutoRef, Ruling, free_spot
from simulador.webots.partida_arbitrada import attack, free_formation
from simulador.webots.temporada import schedule, summarize
from treinamento.planejador_tatico import Robot, World


class Rules(unittest.TestCase):
    def setUp(self):
        self.judge = AutoRef("blue", (0.,0.), 0)
        self.key = ("blue",1)

    def test_goal_requires_full_crossing_and_opposing_restart(self):
        self.assertIsNone(self.judge.observe(0, (4.49,0.), (4.52,0.), set(), {}))
        self.assertEqual(self.judge.observe(1, (4.52,0.), (4.55,0.), set(), {}),
                         Ruling("gol", "yellow", (0.,0.), "blue"))

    def test_last_contact_and_corner(self):
        key = ("yellow", 3)
        self.judge.observe(0, (4.,1.), (4.1,1.), {key}, {})
        rule = self.judge.observe(1, (4.5,1.), (4.53,1.), set(), {key:(4.,1.)})
        self.assertEqual(rule, Ruling("escanteio", "blue", (4.3,2.8)))

    def test_kick_and_throw_in(self):
        self.assertEqual(self.judge.observe(0, (4.5,-1.), (4.53,-1.), set(), {}),
                         Ruling("tiro_meta", "yellow", (3.5,-2.8)))
        self.assertEqual(self.judge.observe(0, (4.4,3.), (4.4,3.04), set(), {}),
                         Ruling("lateral", "yellow", (4.3,2.8)))

    def test_dribble_threshold(self):
        self.assertIsNone(self.judge.observe(0, (0.,0.), (1.,0.), {self.key}, {}))
        self.assertEqual(self.judge.observe(1, (1.,0.), (1.001,0.), {self.key}, {}).reason, "drible_longo")

    def test_double_touch_requires_clear_separation(self):
        p = (0.,0.)
        self.judge.observe(0,p,p,{self.key},{})
        self.judge.observe(1,p,p,set(),{self.key:(.115,0.)})
        self.assertIsNone(self.judge.observe(2,p,p,{self.key},{}))
        self.judge.observe(3,p,p,set(),{self.key:(.2,0.)})
        self.assertEqual(self.judge.observe(4,p,p,{self.key},{}).reason,"toque_duplo")

    def test_other_player_ends_double_touch_restriction(self):
        p = (0.,0.)
        other = ("blue",2)
        self.judge.observe(0,p,p,{self.key},{})
        self.judge.observe(1,p,p,{other},{self.key:(.2,0.)})
        self.assertIsNone(self.judge.observe(2,p,p,{self.key},{other:(.2,0.)}))

    def test_stall_resets_after_movement_and_area_is_defensive(self):
        p = (4.,.1)
        self.judge.observe(500,p,p,set(),{})
        self.assertIsNone(self.judge.observe(1124,p,p,set(),{}))
        self.assertEqual(self.judge.observe(1125,p,p,set(),{}), Ruling("parada_area","yellow",(3.5,2.8)))
        self.assertEqual(free_spot((4.,-.1)), (3.22,-.1))


class Matches(unittest.TestCase):
    def test_placements_have_space_and_reproduce(self):
        for team, x, y, seed in itertools.product(("blue","yellow"), (-4.3,-2.5,0.,2.5,4.3),
                                                  (-2.8,-1.3,0.,1.3,2.8), range(20)):
            p = free_spot((x,y))
            _, players = free_formation(team, p, seed)
            self.assertEqual(players, free_formation(team, p, seed)[1])
            self.assertEqual(len(players), 12)
            for key,(a,b,_) in players.items():
                self.assertLessEqual(abs(a),4.41)
                self.assertLessEqual(abs(b),2.91)
                if key == (team,1):
                    self.assertAlmostEqual(math.dist((a,b),p),.113)
                else:
                    self.assertGreater(math.dist((a,b),p),.5)
            for a,b in itertools.combinations(players.values(),2):
                self.assertGreater(math.dist(a[:2],b[:2]),.18)

    def test_aims_away_from_displaced_keeper(self):
        for s in (1,-1):
            keeper = Robot(0,(4.35*s,.27),goalkeeper=True)
            world = World(Robot(1,(3.*s,0.)),(3.11*s,0.),(0.,0.),(),(keeper,),s)
            hint, plan = attack(world)
            self.assertIn(hint,("advance","pass","shoot"))
            self.assertEqual(plan.action,"shoot")
            self.assertLess(plan.target[1],0.)
            self.assertEqual(plan.target[0],s*4.5)

    def test_balanced_schedule(self):
        cases = schedule(120)
        self.assertEqual(len(cases),6)
        self.assertEqual(len({(c["kickoff"], c["policies"]["blue"]) for c in cases[:4]}),4)
        for case in cases[4:]:
            self.assertEqual(case["policies"]["blue"],case["policies"]["yellow"])

    def test_audit_rejects_modified_episodes(self):
        case = schedule(1)[0]
        row = dict(case=case,us=[1]*125,score=dict(blue=0,yellow=0),
                   frames=[dict(tick=t) for t in range(0,125,10)],
                   events=[dict(event="restart",team="blue"),
                           *[dict(event="referee",request=c,reply=c) for c in
                             ("HALT","STOP","PREPARE_KICKOFF_BLUE","NORMAL_START")],
                           dict(event="placement",team="blue"),
                           dict(event="referee",request="HALT",reply="HALT",score=[0,0])])
        summarize(case,row)
        for k in ("frames","us","events","score"):
            bad = copy.deepcopy(row)
            if k == "score":
                bad[k]["blue"] = 1
            else:
                bad[k].pop()
            with self.assertRaises(ValueError):
                summarize(case,bad)


if __name__ == "__main__":
    unittest.main()
