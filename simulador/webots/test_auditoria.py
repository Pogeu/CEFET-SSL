import json
from pathlib import Path
import tempfile
import unittest

from simulador.webots.auditoria import audit_file, launches, metrics, summarize, validate
from simulador.webots.bateria import cases, PROFILES


def event(kind, t, player=2, team="blue", number=1, **extra):
    return dict(event=kind, time=t, round=number, player_id=player, team=team, **extra)


class AuditTests(unittest.TestCase):
    def test_first_possession_defines_one_outcome(self):
        rows = [
            event("pass", 0, receiver_id=4), event("planner_decision", 0.01),
            event("possession", 0.1, 3), event("possession", 0.2, 4),
            event("pass", 1), event("possession", 1.1),
            event("pass", 2), event("possession", 2.1, 2, "yellow"),
            event("pass", 3, receiver_id=6), event("possession", 3.1, 6),
        ]
        result = metrics(launches(rows))
        self.assertEqual((result["passes"], result["received"], result["self"], result["intercepted"]),
                         (4, 2, 1, 1))
        self.assertEqual((result["addressed"], result["intended"]), (2, 1))

    def test_round_exit_and_truncation_break_the_link(self):
        rows = [
            event("pass", 0), event("ball_out", 0.1),
            event("pass", 1), event("possession", 1.1, 3, number=2),
            event("pass", 2, number=2),
        ]
        self.assertEqual([e["outcome"] for e in launches(rows)], ["out", "unresolved", "unresolved"])

    def test_reaction_is_not_a_save_and_boundary_is_strict(self):
        rows = [
            event("shot", 1), event("keeper_command", 1.05, 1, "yellow"),
            event("keeper_command", 1.07, 1, "yellow"), event("goal", 1.35),
            event("shot", 2), event("goal", 2.208),
        ]
        result = metrics(launches(rows))
        self.assertEqual((result["shots_with_response"], result["keeper_commands"]), (1, 2))
        self.assertEqual((result["goals_from_shots"], result["fast_goals"]), (2, 1))

    def test_all_blocks_are_balanced(self):
        plan = cases()
        self.assertEqual(len(plan), 39)
        for profile in PROFILES:
            for y in (0.0, -0.8, 0.8):
                cells = {(c["policies"]["blue"], c["kickoff"]) for c in plan.values()
                         if c["profile"] == profile and c["offset"] == y and "planner" in c["policies"].values()}
                self.assertEqual(cells, {(p, k) for p in ("planner", "heuristic") for k in ("blue", "yellow")})

    def test_incomplete_manifest_cannot_produce_a_result(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            (directory / "manifesto.json").write_text(json.dumps({"cases": {}, "seconds": 16}))
            with self.assertRaises(ValueError):
                summarize(directory)

    def test_historical_attempt_is_not_a_reception(self):
        root = Path(__file__).resolve().parents[2]
        result = audit_file(root / "execucoes/webots-20261231T034403Z/replay.json")
        self.assertEqual((result["passes"], result["received"], result["self"]), (12, 11, 1))
        self.assertIsNone(result["keeper_commands"])
        self.assertIsNone(result["addressed"])

    def test_truncated_clock_is_rejected_even_with_valid_totals(self):
        root = Path(__file__).resolve().parents[2]
        source = root / "execucoes/duelos-20270101T021806577017Z/ativo-controle"
        trial = cases()[source.name]
        replay = validate(source, trial)
        self.assertEqual(audit_file(source / "replay.json")["keeper_commands"], 24)
        replay["step_us"].pop()
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            (directory / "replay.json").write_text(json.dumps(replay))
            (directory / "metricas.json").write_bytes((source / "metricas.json").read_bytes())
            with self.assertRaises(ValueError):
                validate(directory, trial)
