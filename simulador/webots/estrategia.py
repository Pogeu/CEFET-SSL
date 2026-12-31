"""Núcleo tático independente da interface e do motor Webots."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

Point = tuple[float, float]


def distance(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def angle_to(a: Point, b: Point) -> float:
    return math.atan2(b[1] - a[1], b[0] - a[0])


def angle_error(a: float, b: float) -> float:
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def state_key(
    has_ball: bool,
    robot: Point,
    heading: float,
    ball: Point,
    defender: Point,
    attack: int = 1,
) -> str:
    """Discretiza o estado usado pelo treino e pelos controladores Webots."""
    ball_distance = distance(robot, ball)
    distance_bin = 0 if ball_distance < 0.18 else 1 if ball_distance < 0.7 else 2
    progress = ball[0] * attack
    progress_bin = 0 if progress < -1.0 else 1 if progress < 1.7 else 2
    pressure = int(distance(robot, defender) < 0.7)
    target = (4.5 * attack, 0.0) if has_ball else ball
    error = angle_error(heading, angle_to(robot, target))
    alignment = 0 if error < 0.25 else 1 if error < 0.7 else 2
    return f"h{int(has_ball)}-d{distance_bin}-x{progress_bin}-p{pressure}-a{alignment}"


def heuristic_action(state: str) -> str:
    values = {part[0]: int(part[1:]) for part in state.split("-")}
    if values["h"] == 0:
        return "align" if values["d"] == 0 and values["a"] > 0 else "intercept"
    if values["x"] == 2 and values["p"] == 0 and values["a"] < 2:
        return "shoot"
    if values["p"]:
        return "pass"
    return "advance"


def choose_action(state: str, policy_actions: Mapping[str, str]) -> str:
    """Usa a ação treinada para o estado e mantém fallback heurístico explícito."""
    action = policy_actions.get(state)
    if action in {"intercept", "align", "advance", "pass", "shoot", "protect"}:
        return action
    return heuristic_action(state)


def distance_to_segment(point: Point, start: Point, end: Point) -> float:
    dx, dz = end[0] - start[0], end[1] - start[1]
    length_squared = dx * dx + dz * dz
    if length_squared <= 1e-12:
        return distance(point, start)
    t = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dz) / length_squared))
    projection = (start[0] + t * dx, start[1] + t * dz)
    return distance(point, projection)


def choose_shot_target(
    ball: Point,
    attack: int,
    defenders: Sequence[Point],
    *,
    goal_x: float = 4.52,
    lanes: Sequence[float] = (-0.38, 0.0, 0.38),
) -> tuple[Point, float]:
    """Escolhe o ponto da meta mais distante das defesas no segmento do chute."""
    candidates = []
    for lane in lanes:
        target = (attack * goal_x, lane)
        clearance = min((distance_to_segment(defender, ball, target) for defender in defenders), default=10.0)
        # Empates são estáveis e preferem o lado para o qual a bola já está deslocada.
        side_preference = -abs(lane - ball[1] * 0.35)
        candidates.append((clearance, side_preference, target))
    clearance, _, target = max(candidates, key=lambda item: (item[0], item[1]))
    return target, clearance


def predictive_pass_target(
    carrier: Point,
    attack: int,
    teammates: Sequence[Point],
    defenders: Sequence[Point],
    *,
    minimum_progress: float = 0.25,
) -> Point | None:
    """Seleciona um companheiro adiantado com corredor de passe menos congestionado."""
    choices = []
    for teammate in teammates:
        progress = (teammate[0] - carrier[0]) * attack
        if progress <= minimum_progress:
            continue
        clearance = min((distance_to_segment(defender, carrier, teammate) for defender in defenders), default=10.0)
        score = progress * 0.8 + min(clearance, 1.5) * 1.4 - distance(carrier, teammate) * 0.12
        choices.append((score, teammate))
    return max(choices, key=lambda item: item[0])[1] if choices else None
