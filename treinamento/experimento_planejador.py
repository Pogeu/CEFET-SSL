#!/usr/bin/env python3
"""Comparação determinística V0.4 heurística × planejador cinemático V0.5.

O avaliador é uma aproximação 2D sem dinâmica completa do Webots. Ele usa
passos temporais e limites de velocidade diferentes dos usados pelo planejador
para reduzir a circularidade da comparação. Não representa partidas oficiais.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from simulador.webots.estrategia import (  # noqa: E402
    heuristic_action as legacy_heuristic_action,
    predictive_pass_target as legacy_pass_target,
    choose_shot_target as legacy_shot_target,
    state_key as legacy_state_key,
)
from treinamento.planejador_tatico import (  # noqa: E402
    Decision,
    Robot,
    World,
    choose_action,
    distance,
)


def _move(current: tuple[float, float], target: tuple[float, float], amount: float) -> tuple[float, float]:
    dx, dy = target[0] - current[0], target[1] - current[1]
    length = math.hypot(dx, dy)
    if length <= amount or length <= 1e-9:
        return target
    return current[0] + dx / length * amount, current[1] + dy / length * amount


def scenarios() -> list[tuple[str, World]]:
    """Grade espelhada mais quatro casos de borda fixos, sem sorteio."""
    result: list[tuple[str, World]] = []
    for attack in (-1, 1):
        for progress in (-0.2, 0.8, 1.8, 2.8):
            for lateral in (-1.0, 0.0, 1.0):
                for pressured in (False, True):
                    carrier_pos = (attack * progress, lateral)
                    carrier = Robot(2, carrier_pos, heading=0.0 if attack == 1 else math.pi)
                    ball = (carrier_pos[0] + attack * 0.13, carrier_pos[1])
                    pressure_offset = 0.38 if pressured else 1.05
                    pressure_y = 0.15 if lateral <= 0 else -0.15
                    opponents = (
                        Robot(0, (attack * 4.12, 0.0), goalkeeper=True),
                        Robot(1, (carrier_pos[0] + attack * pressure_offset,
                                  max(-2.4, min(2.4, lateral + pressure_y)))),
                        Robot(3, (attack * min(3.7, progress + 1.7), -0.35 * lateral)),
                        Robot(4, (attack * max(-3.6, progress - 1.1), 1.5 if lateral < 0 else -1.5)),
                    )
                    teammates = (
                        Robot(3, (attack * min(3.8, progress + 1.05),
                                  max(-2.3, min(2.3, lateral - 0.65)), (attack * 0.35, 0.18))),
                        Robot(4, (attack * max(-3.8, progress - 0.35),
                                  max(-2.3, min(2.3, -lateral)), (attack * 0.05, -0.12))),
                    )
                    tag = f"a{attack:+d}-x{progress:+.1f}-y{lateral:+.1f}-p{int(pressured)}"
                    result.append((tag, World(carrier, ball, (0.0, 0.0), teammates, opponents, attack)))
    for attack in (-1, 1):
        x = attack * 3.65
        carrier = Robot(2, (x, -0.1), heading=0.0 if attack == 1 else math.pi)
        ball = (x + attack * 0.13, -0.1)
        result.append((f"terminal-open-shot-a{attack:+d}", World(
            carrier, ball, (0.0, 0.0),
            (Robot(3, (attack * 2.2, 1.8)),),
            (Robot(0, (attack * 4.12, -0.40), goalkeeper=True),
             Robot(1, (attack * 2.1, 1.45)), Robot(4, (attack * 1.6, -1.45))),
            attack,
        )))
    result.append(("moving-receiver-crossing-lane", World(
        Robot(2, (0.6, -0.5), heading=0.0), (0.73, -0.5), (0.0, 0.0),
        (Robot(3, (1.65, 0.45), (0.30, 0.45)), Robot(4, (0.1, 1.8))),
        (Robot(0, (4.12, 0.0), goalkeeper=True), Robot(1, (1.2, 0.05)), Robot(5, (2.6, -1.6))),
        1,
    )))
    result.append(("counter-press-tight", World(
        Robot(2, (1.05, 0.75), heading=0.0), (1.18, 0.75), (0.0, 0.0),
        (Robot(3, (2.1, -0.4), (0.25, 0.0)), Robot(4, (0.4, -1.8))),
        (Robot(0, (4.12, 0.0), goalkeeper=True), Robot(1, (1.35, 0.82)),
         Robot(5, (0.85, 0.15)), Robot(6, (2.5, 1.0))),
        1,
    )))
    return result


def legacy_decision(world: World) -> Decision:
    defender = min(world.opponents, key=lambda robot: distance(world.carrier.position, robot.position))
    state = legacy_state_key(True, world.carrier.position, world.carrier.heading,
                             world.ball, defender.position, world.attack)
    action = legacy_heuristic_action(state)
    if action == "shoot":
        target, clearance = legacy_shot_target(world.ball, world.attack,
                                               [robot.position for robot in world.opponents])
        return Decision("shoot", target, None, 0.0, (("legacy_clearance", clearance),))
    if action == "pass":
        target = legacy_pass_target(world.carrier.position, world.attack,
                                    [robot.position for robot in world.teammates],
                                    [robot.position for robot in world.opponents])
        if target is not None:
            receiver = min(world.teammates, key=lambda robot: distance(robot.position, target))
            return Decision("pass", target, receiver.robot_id, 0.0, ())
    target = (world.carrier.position[0] + world.attack * 0.35,
              max(-2.25, min(2.25, world.carrier.position[1])))
    return Decision("advance", target, None, 0.0, ())


def _simulate_once(world: World, decision: Decision) -> tuple[str, float, World | None]:
    """Um evento cinemático, com goleiro restrito à sua linha de gol."""
    if decision.action == "protect":
        positions = [opponent.position for opponent in world.opponents]
        for _ in range(10):
            positions = [
                (position[0], _move(position, world.carrier.position, 1.25 * 0.02)[1])
                if opponent.goalkeeper else _move(position, world.carrier.position, 2.05 * 0.02)
                for position, opponent in zip(positions, world.opponents)
            ]
        if min(distance(position, world.carrier.position) for position in positions) <= 0.21:
            return "turnover", 0.0, None
        next_opponents = tuple(
            Robot(robot.robot_id, position, robot.velocity, robot.heading, robot.goalkeeper)
            for robot, position in zip(world.opponents, positions)
        )
        return "retained", 0.18, World(world.carrier, world.ball, world.ball_velocity,
                                        world.teammates, next_opponents, world.attack)

    if decision.action == "advance":
        start, end = world.carrier.position, decision.target
        length = distance(start, end)
        steps = max(1, math.ceil(length / (1.45 * 0.02)))
        positions = [robot.position for robot in world.opponents]
        carrier = start
        for step in range(1, steps + 1):
            fraction = step / steps
            carrier = (start[0] + (end[0] - start[0]) * fraction,
                       start[1] + (end[1] - start[1]) * fraction)
            moved = []
            for position, opponent in zip(positions, world.opponents):
                if opponent.goalkeeper:
                    moved.append((position[0], _move(position, carrier, 1.25 * 0.02)[1]))
                else:
                    moved.append(_move(position, carrier, 2.05 * 0.02))
            positions = moved
            if min(distance(position, carrier) for position in positions) <= 0.21:
                return "turnover", 0.0, None
        progress = max(0.0, (end[0] - start[0]) * world.attack)
        next_opponents = tuple(
            Robot(robot.robot_id, position, robot.velocity, robot.heading, robot.goalkeeper)
            for robot, position in zip(world.opponents, positions)
        )
        next_carrier = Robot(world.carrier.robot_id, end, world.carrier.velocity,
                             world.carrier.heading, world.carrier.goalkeeper)
        return "retained", 0.18 + min(0.12, progress * 0.04), World(
            next_carrier, end, (0.0, 0.0), world.teammates, next_opponents, world.attack
        )

    start, end = world.ball, decision.target
    length = distance(start, end)
    speed = 5.0
    steps = max(1, math.ceil(length / (speed * 0.02)))
    positions = [robot.position for robot in world.opponents]
    receiver = next((robot for robot in world.teammates
                     if robot.robot_id == decision.receiver_id), None)
    receiver_position = receiver.position if receiver is not None else None
    for step in range(1, steps + 1):
        fraction = step / steps
        ball = (start[0] + (end[0] - start[0]) * fraction,
                start[1] + (end[1] - start[1]) * fraction)
        if receiver is not None and receiver_position is not None:
            receiver_position = _move(receiver_position, end, 1.75 * 0.02)
        moved = []
        for position, opponent in zip(positions, world.opponents):
            if opponent.goalkeeper:
                moved.append((position[0], _move(position, ball, 1.25 * 0.02)[1]))
            else:
                moved.append(_move(position, ball, 2.05 * 0.02))
        positions = moved
        for position, opponent in zip(positions, world.opponents):
            if opponent.goalkeeper:
                blocked = abs(position[0] - ball[0]) <= 0.22 and abs(position[1] - ball[1]) <= 0.17
            else:
                blocked = distance(position, ball) <= 0.17
            if blocked:
                return "blocked", 0.0, None
        if receiver_position is not None and distance(receiver_position, ball) <= 0.19:
            next_opponents = tuple(
                Robot(robot.robot_id, position, robot.velocity, robot.heading, robot.goalkeeper)
                for robot, position in zip(world.opponents, positions)
            )
            next_carrier = Robot(receiver.robot_id, receiver_position, receiver.velocity,
                                 receiver.heading, receiver.goalkeeper)
            remaining = tuple(robot for robot in world.teammates
                              if robot.robot_id != receiver.robot_id) + (world.carrier,)
            next_world = World(next_carrier, ball, (0.0, 0.0), remaining,
                               next_opponents, world.attack)
            return "pass_success", 0.35, next_world

    if decision.action == "shoot":
        if abs(end[1]) <= 0.5:
            return "goal", 1.0, None
        return "miss", 0.0, None
    return "pass_failed", 0.0, None


def simulate(world: World, decision: Decision, decide, depth: int = 2) -> tuple[str, float, list[str]]:
    """Segue até dois lances após a decisão inicial para medir passe e finalização."""
    outcome, value, next_world = _simulate_once(world, decision)
    sequence = [decision.action]
    if next_world is None or depth <= 0:
        return outcome, value, sequence
    next_decision = decide(next_world)
    following, future_value, tail = simulate(next_world, next_decision, decide, depth - 1)
    combined_value = value + (1.0 - value) * future_value
    return f"{outcome}+{following}", combined_value, sequence + tail


def summarize(rows: list[dict]) -> dict:
    outcomes = [part for row in rows for part in row["outcome"].split("+")]
    actions = [row["action"] for row in rows]
    return {
        "scenarios": len(rows),
        "goals": outcomes.count("goal"),
        "shots": sum(row["sequence"].count("shoot") for row in rows),
        "passes": actions.count("pass"),
        "passes_completed": outcomes.count("pass_success"),
        "retained_after_advance_or_protect": outcomes.count("retained"),
        "turnovers_or_blocks": sum(outcome in {"turnover", "blocked"} for outcome in outcomes),
        "mean_surrogate_value": round(statistics.fmean(row["value"] for row in rows), 5),
        "action_counts": {action: actions.count(action) for action in ("shoot", "pass", "advance", "protect")},
        "outcome_counts": {outcome: outcomes.count(outcome)
                           for outcome in sorted(set(outcomes))},
    }


def run(output: Path | None = None) -> Path:
    items = scenarios()
    rows: list[dict] = []
    planner_ns: list[int] = []
    for tag, world in items:
        for method, decide in (("v04_heuristic", legacy_decision), ("v05_planner", choose_action)):
            begin = time.perf_counter_ns()
            decision = decide(world)
            elapsed = time.perf_counter_ns() - begin
            if method == "v05_planner":
                planner_ns.append(elapsed)
            outcome, value, sequence = simulate(world, decision, decide)
            rows.append({
                "scenario": tag,
                "method": method,
                "action": decision.action,
                "sequence": sequence,
                "receiver_id": decision.receiver_id,
                "target_x": round(decision.target[0], 4),
                "target_y": round(decision.target[1], 4),
                "utility": round(decision.utility, 6),
                "outcome": outcome,
                "value": value,
                "metrics": dict(decision.metrics),
            })

    v04 = [row for row in rows if row["method"] == "v04_heuristic"]
    v05 = [row for row in rows if row["method"] == "v05_planner"]
    if output is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output = ROOT / "execucoes" / f"v05-planejador-{stamp}"
    output.mkdir(parents=True, exist_ok=False)
    metrics = {
        "experiment": "V0.4 heuristic vs V0.5 tactical candidate planner",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "environment": "deterministic 2D kinematic surrogate; not Webots or official match",
        "scenario_design": "48 mirrored grid states plus 4 fixed corner cases (open shot, moving receiver, counter-press)",
        "scenario_count": len(items),
        "baseline": summarize(v04),
        "candidate": summarize(v05),
        "delta_candidate_minus_baseline": {
            "goals": summarize(v05)["goals"] - summarize(v04)["goals"],
            "mean_surrogate_value": round(summarize(v05)["mean_surrogate_value"] -
                                           summarize(v04)["mean_surrogate_value"], 5),
        },
        "planner_cpu": {
            "decisions_timed": len(planner_ns),
            "median_microseconds": round(statistics.median(planner_ns) / 1000.0, 2),
            "mean_microseconds": round(statistics.fmean(planner_ns) / 1000.0, 2),
        },
        "limitations": [
            "static candidate generation and constant-speed reachability approximate robot dynamics",
            "the evaluator uses a different timestep and speed values but remains a kinematic surrogate",
            "no collisions, ball friction, kick calibration, referee rules, or closed-loop Webots state",
            "results compare the legacy rule baseline, not the sparse Q table or full team matches",
        ],
    }
    (output / "metricas.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n")
    with (output / "decisoes.csv").open("w", newline="", encoding="utf-8") as stream:
        fieldnames = ["scenario", "method", "action", "receiver_id", "target_x", "target_y",
                      "sequence", "utility", "outcome", "value", "metrics"]
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            saved = dict(row)
            saved["metrics"] = json.dumps(saved["metrics"], ensure_ascii=False, sort_keys=True)
            writer.writerow(saved)
    with (output / "replay.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    report = [
        "# V0.5 — comparação cinemática determinística",
        "",
        "Este relatório usa uma grade espelhada fixa de cenários. É um ensaio analítico 2D, não uma partida Webots.",
        "",
        f"- Cenários pareados: {len(items)}",
        f"- V0.4 heurística: {metrics['baseline']['goals']} gols, {metrics['baseline']['passes_completed']}/{metrics['baseline']['passes']} passes completos, valor médio {metrics['baseline']['mean_surrogate_value']:.5f}.",
        f"- V0.5 planejador: {metrics['candidate']['goals']} gols, {metrics['candidate']['passes_completed']}/{metrics['candidate']['passes']} passes completos, valor médio {metrics['candidate']['mean_surrogate_value']:.5f}.",
        f"- Custo CPU do planejador: mediana {metrics['planner_cpu']['median_microseconds']:.2f} µs por decisão nesta máquina.",
        "- O resultado não valida dinâmica física nem generalização a adversários reais.",
        "",
        "Arquivos: `metricas.json`, `decisoes.csv` e `replay.jsonl`.",
    ]
    (output / "RELATORIO.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), **metrics}, ensure_ascii=False, indent=2))
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, help="pasta exclusiva de saída")
    args = parser.parse_args()
    run(args.output)


if __name__ == "__main__":
    main()
