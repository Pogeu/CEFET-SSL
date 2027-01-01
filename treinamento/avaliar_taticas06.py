"""Reproduz calibração histórica e ablações cinemáticas da V0.6."""
from __future__ import annotations

import csv
import json
import math
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from simulador.webots.auditoria import launches, summarize
from treinamento import taticas06 as policy
from treinamento.planejador_tatico import Robot, World, distance

ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "execucoes/duelos-20270101T021806577017Z"
OFFSETS = (-.8, 0., .8)


def observations() -> tuple[list[dict], Counter]:
    summarize(BATCH)  # Verifica manifesto, episódios e contadores.
    rows, excluded = [], Counter()
    for path in sorted(BATCH.glob("*/replay.json")):
        replay = json.loads(path.read_text())
        trial = replay["trial"]
        seen = set()
        for kick in launches(replay["events"]):
            if kick["event"] != "pass" or trial["policies"][kick["team"]] != "planner":
                continue
            if kick["outcome"] == "unresolved":
                excluded["unresolved"] += 1
                continue
            stamp = (kick["round"], kick["time"])
            if stamp in seen:
                raise ValueError(f"Passe duplicado em {path}")
            seen.add(stamp)
            frame = next((f for f in reversed(replay["frames"])
                          if f["round"] == kick["round"] and f["time"] < kick["time"]), None)
            if frame is None:
                excluded["no_history"] += 1
                continue
            receiver = frame["robots"][f"{kick['team']}_{kick['receiver_id']}"]
            opponents = tuple(p for key, p in frame["robots"].items() if not key.startswith(kick["team"]))
            x = policy.features(kick["start"], kick["target"], receiver, opponents)
            y = int(kick["receiver_id"] == kick.get("actual_receiver"))
            rows.append(dict(case=path.parent.name, offset=trial["offset"], time=kick["time"],
                             frame=frame["time"], x=x, y=y))
    return rows, excluded


def fit(rows: list[dict]) -> tuple[float, ...]:
    """Gradiente em lote sobre log-loss média com penalidade fixa nas inclinações."""
    weights = [0.] * 4
    for _ in range(600):
        gradient = [0., *(0.02 * w for w in weights[1:])]
        for row in rows:
            error = (policy.probability(row["x"], weights) - row["y"]) / len(rows)
            for i, x in enumerate(row["x"]):
                gradient[i] += error * x
        weights = [w - .5 * g for w, g in zip(weights, gradient)]
    return tuple(weights)


def calibration(rows: list[dict]) -> list[dict]:
    results = []
    for offset in OFFSETS:
        train = [row for row in rows if row["offset"] != offset]
        test = [row for row in rows if row["offset"] == offset]
        rate = statistics.mean(row["y"] for row in train)
        coef = fit(train)
        for row in test:
            row["probability"] = policy.probability(row["x"], coef)
            row["base"] = rate
        results.append(dict(test_offset=offset, n_train=len(train), n_test=len(test),
                            positives=sum(r["y"] for r in test), coefficients=coef,
                            brier_base=statistics.mean((r["y"] - rate) ** 2 for r in test),
                            brier_model=statistics.mean((r["y"] - r["probability"]) ** 2 for r in test)))
    return results


LAYOUTS = ("linha", "pressao", "cruzamento")


def scene(layout: str, case: int, side: int) -> World:
    """Estados em espelho. Nenhum destes exercícios foi usado como amostra de treino."""
    def robot(i, x, y, vx=0., vy=0.):
        return Robot(i, (side * x, side * y), (side * vx, side * vy), goalkeeper=i == 0)

    y = -.66 + .12 * case
    carrier = robot(1, 1.45, y)
    receiver = robot(2, 2.75, -1.25 if case % 2 else 1.25, .22, .55 if case % 3 else -.7)
    opponents = [robot(0, 4.35, .38 * y, .0, .08 if case % 2 else -.08)]
    if layout == "linha":
        opponents.extend([robot(1, 3.35, .75), robot(2, 3.35, -.75)])
    elif layout == "pressao":
        opponents.extend([robot(1, 1.95, .84 * y + .18, -.32, -.18),
                          robot(2, 2.61, -.92, .0, .25)])
    elif layout == "cruzamento":
        opponents.extend([robot(1, 2.55, .59, -.18, -.94),
                          robot(2, 2.96, -.63, .05, 1.15)])
    else:
        raise ValueError(layout)
    return World(carrier, (1.56 * side, y * side), (0., 0.), (receiver,), tuple(opponents), side)


def travel(world: World, target: tuple[float, float], shot: bool, perturb: bool) -> tuple[float, bool]:
    """Integra o lance em 5 ms para avaliar bloqueio e erro em relação ao receptor."""
    start = world.ball
    length = distance(start, target)
    dx, dy = ((b - a) / length for a, b in zip(start, target))
    speed = policy.SHOT_SPEED if shot else policy.PASS_SPEED
    obstacles = world.opponents + (world.teammates if shot else ())
    gap = math.inf
    t = dist = 0.
    while dist < length:
        dt = .005
        if speed <= 0:
            raise ValueError("Lance interrompido antes de chegar ao alvo")
        ds = speed * dt - .5 * policy.DRAG * dt * dt
        if dist + ds > length:
            dt *= (length - dist) / ds
            dist = length
        else:
            dist += ds
        t += dt
        speed -= policy.DRAG * dt
        point = (start[0] + dx * dist, start[1] + dy * dist)
        for robot in obstacles:
            x, y = robot.position
            vx, vy = robot.velocity
            ay = math.copysign(1.5, start[1] - y) if robot in world.opponents else -math.copysign(2., vy)
            drift = .5 * ay * max(0., t - .12) ** 2 if perturb else 0.
            gap = min(gap, distance(point, (x + vx * t, y + vy * t + drift)))
    receiver = world.teammates[0]
    x, y = receiver.position
    vx, vy = receiver.velocity
    drift = -math.copysign(1., vy) * max(0., t - .12) ** 2 if perturb else 0.
    return distance(target, (x + vx * t, y + vy * t + drift)), gap <= policy.CONTACT


def targeting(perturb: bool = False) -> list[dict]:
    rows = []
    for layout in LAYOUTS:
        for case in range(12):
            for side in (-1, 1):
                world = scene(layout, case, side)
                receiver = world.teammates[0]
                pred = policy.predict(world.ball, receiver)
                if pred is None:
                    raise ValueError("Caso de passe fora do campo")
                direct_error, direct_blocked = travel(world, receiver.position, False, perturb)
                pred_error, pred_blocked = travel(world, pred, False, perturb)
                option = policy.shot(world.ball, world.opponents + world.teammates, side)
                _, center_blocked = travel(world, (4.5 * side, 0.), True, perturb)
                angular_blocked = travel(world, option.target, True, perturb)[1] if option else None
                choice = policy.choose(world)
                rows.append(dict(layout=layout, case=case, side=side, perturb=perturb, action=choice.action,
                                 direct_error_m=direct_error, predicted_error_m=pred_error,
                                 direct_blocked=direct_blocked, predicted_blocked=pred_blocked,
                                 center_blocked=center_blocked, angular_blocked=angular_blocked))
    return rows


def marking(switch_cost: float, layout: str, side: int) -> dict:
    """Sequência de 41 posições observadas. Mantém coordenadas dos defensores em ambas as ablações."""
    goal = -4.5 * side
    defenders = (Robot(1, (-2.9 * side, -.45 * side)), Robot(2, (-2.9 * side, .45 * side)))
    previous = {}
    switches = 0
    errors = []
    for tick in range(41):
        fraction = (tick - 20) / 20.
        y = .33 if layout == "linha" else .012 if layout == "pressao" else .36 * fraction
        # Ruído determinístico alternado de 4 cm para simular estimativas instáveis.
        y += .04 * (-1) ** tick
        threats = (Robot(3, (-1.85 * side, -y * side)), Robot(4, (-2.28 * side, y * side)))
        marks = policy.assign(defenders, threats, (0., 0.), goal, previous, switch_cost=switch_cost)
        if previous:
            switches += sum(previous[k] != v for k, v in marks.items())
        previous = marks
        targets = {r.robot_id: policy.mark_target(r, goal) for r in threats}
        errors.extend(distance(d.position, targets[marks[d.robot_id]]) for d in defenders)
    return dict(layout=layout, side=side, switch_cost=switch_cost, switches=switches,
                distance_m=statistics.mean(errors), max_m=max(errors))


def summary(rows: list[dict]) -> dict:
    return dict(cases=len(rows), decisions=dict(Counter(r["action"] for r in rows)),
                direct_mm=1000 * statistics.mean(r["direct_error_m"] for r in rows),
                predicted_mm=1000 * statistics.mean(r["predicted_error_m"] for r in rows),
                direct_blocked=sum(r["direct_blocked"] for r in rows),
                predicted_blocked=sum(r["predicted_blocked"] for r in rows),
                center_blocked=sum(r["center_blocked"] for r in rows),
                angular_blocked=sum(r["angular_blocked"] is True for r in rows),
                angular_abstained=sum(r["angular_blocked"] is None for r in rows))


def main() -> None:
    observations_rows, excluded = observations()
    fitted = calibration(observations_rows)
    if not all(math.isclose(a, b, abs_tol=1e-10)
               for a, b in zip(fitted[-1]["coefficients"], policy.PASS_COEF)):
        raise ValueError("O ajuste histórico diverge dos coeficientes da política")
    trials = targeting()
    perturbed = targeting(perturb=True)
    marks = [marking(c, layout, side) for layout in LAYOUTS for side in (-1, 1) for c in (0., .12)]
    result = dict(calibration=fitted, excluded=excluded, all=summary(trials), perturbed=summary(perturbed),
                  scenarios={layout: summary([r for r in trials if r["layout"] == layout])
                             for layout in LAYOUTS}, marking=marks)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = ROOT / "execucoes" / f"taticas06-{stamp}"
    out.mkdir(parents=True)
    with (out / "resumo.json").open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    for name, records in (("passes", observations_rows), ("cenarios", trials + perturbed)):
        with (out / f"{name}.csv").open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()
