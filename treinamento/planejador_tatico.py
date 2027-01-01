"""Planejador tático determinístico para experimentos SSL fora do Webots.

Implementa seleção de ações por candidatos, estimativas de alcançabilidade,
posse sustentada, goleiro preditivo e atribuição dinâmica de marcação. As
estimativas são cinemáticas e precisam ser calibradas antes de uso em partida.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations
import math
from typing import Literal

Point = tuple[float, float]
Action = Literal["shoot", "pass", "advance", "protect"]


def distance(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def distance_to_segment(point: Point, start: Point, end: Point) -> float:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length_squared = dx * dx + dy * dy
    if length_squared <= 1e-12:
        return distance(point, start)
    t = clamp(((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length_squared, 0.0, 1.0)
    return distance(point, (start[0] + t * dx, start[1] + t * dy))


def clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def _sigmoid(value: float) -> float:
    value = clamp(value, -40.0, 40.0)
    return 1.0 / (1.0 + math.exp(-value))


@dataclass(frozen=True)
class Robot:
    robot_id: int
    position: Point
    velocity: Point = (0.0, 0.0)
    heading: float = 0.0
    goalkeeper: bool = False


@dataclass(frozen=True)
class World:
    carrier: Robot
    ball: Point
    ball_velocity: Point
    teammates: tuple[Robot, ...]
    opponents: tuple[Robot, ...]
    attack: int = 1


@dataclass(frozen=True)
class PlannerConfig:
    field_half_length: float = 4.5
    field_half_width: float = 3.0
    goal_half_width: float = 0.5
    goal_margin: float = 0.07
    ball_speed: float = 5.5
    robot_speed: float = 2.0
    keeper_speed: float = 2.2
    receiver_speed: float = 1.8
    carry_speed: float = 1.45
    reaction_time: float = 0.12
    interception_radius: float = 0.17
    receive_radius: float = 0.16
    sample_count: int = 25
    keeper_depth: float = 0.42


@dataclass(frozen=True)
class Decision:
    action: Action
    target: Point
    receiver_id: int | None
    utility: float
    metrics: tuple[tuple[str, float], ...]

    def metric(self, name: str) -> float:
        return dict(self.metrics).get(name, 0.0)


def interception_probability(
    start: Point,
    end: Point,
    opponents: tuple[Robot, ...],
    *,
    speed: float,
    config: PlannerConfig = PlannerConfig(),
) -> float:
    """Estima risco de corte comparando tempos de chegada ao corredor.

    Um ponto amostrado é interceptável se o adversário chega ao raio da bola
    antes dela. A curva logística suaviza a incerteza de posição e latência.
    """
    length = distance(start, end)
    if length < 1e-9 or not opponents:
        return 0.0
    risks: list[float] = []
    for opponent in opponents:
        opponent_speed = config.keeper_speed if opponent.goalkeeper else config.robot_speed
        best_margin = math.inf
        for index in range(1, config.sample_count + 1):
            fraction = index / config.sample_count
            point = (
                start[0] + (end[0] - start[0]) * fraction,
                start[1] + (end[1] - start[1]) * fraction,
            )
            ball_time = length * fraction / max(speed, 0.1)
            if opponent.goalkeeper:
                # Keeper intercepts near its goal line and moves laterally;
                # allowing full-field motion systematically overstates its reach.
                if abs(point[0] - opponent.position[0]) > 0.24:
                    continue
                reach_distance = max(
                    0.0, abs(point[1] - opponent.position[1]) - config.interception_radius
                )
            else:
                reach_distance = max(
                    0.0, distance(opponent.position, point) - config.interception_radius
                )
            reach_time = reach_distance / max(opponent_speed, 0.1) + config.reaction_time
            best_margin = min(best_margin, reach_time - ball_time)
        risks.append(_sigmoid(-best_margin / 0.12))
    safe_probability = math.prod(1.0 - risk for risk in risks)
    return clamp(1.0 - safe_probability, 0.0, 1.0)


def predict_receiver(
    ball: Point,
    receiver: Robot,
    config: PlannerConfig = PlannerConfig(),
) -> tuple[Point, float, float]:
    """Prediz recepção por velocidade constante e estima se o robô alcança.

    Retorna posição-alvo, tempo da bola e probabilidade cinemática de chegada.
    A extrapolação é limitada a 1,8 s e às dimensões do campo.
    """
    target = receiver.position
    flight_time = 0.0
    for _ in range(4):
        flight_time = distance(ball, target) / config.ball_speed
        horizon = min(flight_time, 1.8)
        target = (
            clamp(receiver.position[0] + receiver.velocity[0] * horizon,
                  -config.field_half_length + 0.18, config.field_half_length - 0.18),
            clamp(receiver.position[1] + receiver.velocity[1] * horizon,
                  -config.field_half_width + 0.18, config.field_half_width - 0.18),
        )
    flight_time = distance(ball, target) / config.ball_speed
    receiver_time = max(0.0, distance(receiver.position, target) - config.receive_radius) / config.receiver_speed
    probability = _sigmoid((flight_time - receiver_time) / 0.12)
    return target, flight_time, probability


def goal_probability(
    origin: Point,
    opponents: tuple[Robot, ...],
    attack: int,
    config: PlannerConfig = PlannerConfig(),
) -> tuple[Point, float]:
    """Busca ângulo livre em toda a boca do gol usando tempo de interceptação."""
    half = config.goal_half_width - config.goal_margin
    samples = 17
    candidates: list[tuple[float, float, Point]] = []
    for index in range(samples):
        y = -half + 2.0 * half * index / (samples - 1)
        target = (attack * config.field_half_length, y)
        risk = interception_probability(origin, target, opponents, speed=config.ball_speed, config=config)
        distance_factor = math.exp(-0.025 * distance(origin, target))
        probability = (1.0 - risk) * distance_factor
        # Desempate fixo: maior abertura e depois menor módulo de y.
        candidates.append((probability, -abs(y), target))
    probability, _, target = max(candidates, key=lambda item: (item[0], item[1]))
    return target, clamp(probability, 0.0, 1.0)


def _progress(origin: Point, target: Point, attack: int) -> float:
    return clamp((target[0] - origin[0]) * attack / 2.0, 0.0, 1.0)


def choose_action(world: World, config: PlannerConfig = PlannerConfig()) -> Decision:
    """Compara chute, passe e condução por valor esperado determinístico."""
    if world.attack not in (-1, 1):
        raise ValueError("attack deve ser -1 ou 1")
    candidates: list[Decision] = []
    field_obstacles = world.opponents + tuple(robot for robot in world.teammates if not robot.goalkeeper)
    shot_target, shot_probability = goal_probability(world.ball, field_obstacles, world.attack, config)
    shot_utility = shot_probability - (1.0 - shot_probability) * 0.12
    candidates.append(Decision("shoot", shot_target, None, shot_utility,
                               (("goal_probability", shot_probability),)))

    for receiver in sorted(world.teammates, key=lambda item: item.robot_id):
        if receiver.goalkeeper:
            continue
        target, _, reach_probability = predict_receiver(world.ball, receiver, config)
        progress = _progress(world.carrier.position, target, world.attack)
        forward_from_ball = (target[0] - world.ball[0]) * world.attack
        if progress < 0.06 or forward_from_ball < -0.03:
            continue
        pass_obstacles = world.opponents + tuple(
            robot for robot in world.teammates
            if robot.robot_id != receiver.robot_id and not robot.goalkeeper
        )
        risk = interception_probability(world.ball, target, pass_obstacles,
                                        speed=config.ball_speed, config=config)
        receive_probability = reach_probability * (1.0 - risk)
        future_obstacles = world.opponents + tuple(
            robot for robot in world.teammates
            if robot.robot_id != receiver.robot_id and not robot.goalkeeper
        )
        next_shot, next_goal_probability = goal_probability(target, future_obstacles, world.attack, config)
        utility = receive_probability * (0.20 + 0.24 * progress + 0.56 * next_goal_probability) \
            - (1.0 - receive_probability) * 0.08
        candidates.append(Decision(
            "pass", target, receiver.robot_id, utility,
            (("receive_probability", receive_probability),
             ("goal_probability_after_receive", next_goal_probability),
             ("progress", progress),
             ("next_shot_y", next_shot[1])),
        ))

    for lateral in (-0.48, 0.0, 0.48):
        target = (
            clamp(world.carrier.position[0] + world.attack * 0.58,
                  -config.field_half_length + 0.55, config.field_half_length - 0.55),
            clamp(world.carrier.position[1] + lateral,
                  -config.field_half_width + 0.38, config.field_half_width - 0.38),
        )
        carry_obstacles = world.opponents + tuple(
            robot for robot in world.teammates if not robot.goalkeeper
        )
        risk = interception_probability(world.carrier.position, target, carry_obstacles,
                                        speed=config.carry_speed, config=config)
        keep_probability = 1.0 - risk
        progress = _progress(world.carrier.position, target, world.attack)
        _, next_goal_probability = goal_probability(target, carry_obstacles, world.attack, config)
        utility = keep_probability * (0.22 + 0.17 * progress + 0.55 * next_goal_probability) \
            - (1.0 - keep_probability) * 0.12
        candidates.append(Decision(
            "advance", target, None, utility,
            (("keep_probability", keep_probability),
             ("goal_probability_after_advance", next_goal_probability),
             ("progress", progress)),
        ))

    pressure = min((distance(world.carrier.position, robot.position) for robot in world.opponents), default=math.inf)
    if pressure < 0.78:
        # Protect is a hold action, not a repeated sideways/backward retreat.
        candidates.append(Decision("protect", world.carrier.position, None, 0.0,
                                   (("nearest_opponent_distance", pressure),)))

    # Empates resolvidos por prioridade documentada e identificador crescente.
    priority = {"shoot": 3, "pass": 2, "advance": 1, "protect": 0}
    return max(candidates, key=lambda item: (
        round(item.utility, 12), priority[item.action],
        -(item.receiver_id if item.receiver_id is not None else -1),
        -item.target[1], -item.target[0],
    ))


def predict_goalkeeper_target(
    goalkeeper: Robot,
    ball: Point,
    ball_velocity: Point,
    own_goal_x: float,
    *,
    config: PlannerConfig = PlannerConfig(),
    horizon: float = 1.2,
) -> Point:
    """Projeta o cruzamento da linha e limita o deslocamento à velocidade do goleiro."""
    delta_x = own_goal_x - ball[0]
    vx, vy = ball_velocity
    crossing_time = delta_x / vx if abs(vx) > 1e-6 else math.inf
    if 0.0 <= crossing_time <= horizon:
        predicted_y = ball[1] + vy * crossing_time
        reachable_time = crossing_time
    else:
        predicted_y = ball[1]
        reachable_time = horizon
    target_limit = config.goal_half_width - config.goal_margin
    predicted_y = clamp(predicted_y, -target_limit, target_limit)
    max_delta = config.keeper_speed * reachable_time
    target_y = goalkeeper.position[1] + clamp(predicted_y - goalkeeper.position[1], -max_delta, max_delta)
    inward_x = own_goal_x - math.copysign(config.keeper_depth, own_goal_x)
    return inward_x, clamp(target_y, -target_limit, target_limit)


def _threat_score(opponent: Robot, ball: Point, own_goal_x: float, attack_to_own_goal: int) -> float:
    goal_distance = abs(opponent.position[0] - own_goal_x)
    goal_threat = 1.0 / (1.0 + goal_distance)
    ball_threat = 1.0 / (1.0 + distance(opponent.position, ball))
    centrality = 1.0 - min(1.0, abs(opponent.position[1]) / 3.0)
    toward_goal = max(0.0, opponent.velocity[0] * attack_to_own_goal)
    velocity_threat = min(1.0, toward_goal / 2.0)
    return 0.38 * goal_threat + 0.30 * ball_threat + 0.20 * centrality + 0.12 * velocity_threat


def mark_target(opponent: Robot, own_goal_x: float,
                config: PlannerConfig = PlannerConfig()) -> Point:
    """Retorna o ponto de contenção entre a ameaça e a própria meta."""
    dx = own_goal_x - opponent.position[0]
    length = math.hypot(dx, -opponent.position[1]) or 1.0
    return (
        clamp(opponent.position[0] + dx / length * 0.55,
              -config.field_half_length + 0.25, config.field_half_length - 0.25),
        clamp(opponent.position[1] - opponent.position[1] / length * 0.55,
              -config.field_half_width + 0.25, config.field_half_width - 0.25),
    )


def assign_dynamic_marks(
    defenders: tuple[Robot, ...],
    opponents: tuple[Robot, ...],
    ball: Point,
    own_goal_x: float,
    *,
    attack_to_own_goal: int,
    config: PlannerConfig = PlannerConfig(),
) -> dict[int, int]:
    """Atribui ameaças por custo global; no máximo cinco defensores de linha.

    Para a escala SSL usada aqui, enumerações exatas (até 5! combinações) são
    pequenas, simples de auditar e evitam uma dependência externa de Hungarian.
    O goleiro é mantido fora da atribuição.
    """
    available = sorted((robot for robot in defenders if not robot.goalkeeper), key=lambda r: r.robot_id)
    threats = sorted(opponents, key=lambda r: (-_threat_score(r, ball, own_goal_x, attack_to_own_goal), r.robot_id))
    count = min(len(available), len(threats), 5)
    if count == 0:
        return {}
    available = available[:count]
    threats = threats[:count]
    scores: dict[int, float] = {}
    for threat in threats:
        scores[threat.robot_id] = _threat_score(threat, ball, own_goal_x, attack_to_own_goal)
    best_cost = math.inf
    best_assignment: tuple[int, ...] | None = None
    for ordering in permutations(threats, count):
        cost = 0.0
        for defender, threat in zip(available, ordering):
            travel_time = distance(defender.position, mark_target(threat, own_goal_x, config)) / config.robot_speed
            urgency_bonus = 0.24 * scores[threat.robot_id]
            cost += travel_time - urgency_bonus
        signature = tuple(threat.robot_id for threat in ordering)
        if cost < best_cost - 1e-12 or (abs(cost - best_cost) <= 1e-12 and
                                        (best_assignment is None or signature < best_assignment)):
            best_cost, best_assignment = cost, signature
    assert best_assignment is not None
    return {defender.robot_id: opponent_id
            for defender, opponent_id in zip(available, best_assignment)}


def support_target(
    supporter: Robot,
    carrier: Robot,
    other_teammates: tuple[Robot, ...],
    opponents: tuple[Robot, ...],
    attack: int,
    config: PlannerConfig = PlannerConfig(),
) -> Point:
    """Escolhe uma posição livre para abrir linha de passe e manter espaçamento."""
    candidates: list[tuple[float, Point]] = []
    for forward in (0.65, 1.15):
        for lateral in (-1.15, -0.58, 0.58, 1.15):
            target = (
                clamp(carrier.position[0] + attack * forward,
                      -config.field_half_length + 0.35, config.field_half_length - 0.35),
                clamp(carrier.position[1] + lateral,
                      -config.field_half_width + 0.35, config.field_half_width - 0.35),
            )
            lane_clearance = min((distance_to_segment(robot.position, carrier.position, target)
                                  for robot in opponents), default=2.0)
            opponent_clearance = min((distance(target, robot.position) for robot in opponents), default=2.0)
            teammate_spacing = min((distance(target, robot.position) for robot in other_teammates
                                    if robot.robot_id != supporter.robot_id), default=1.5)
            lane_score = min(1.0, lane_clearance / 0.8)
            clearance_score = min(1.0, opponent_clearance / 1.2)
            spacing_score = min(1.0, teammate_spacing / 1.2)
            progress_score = _progress(carrier.position, target, attack)
            utility = 0.38 * lane_score + 0.34 * clearance_score + 0.18 * spacing_score + 0.10 * progress_score
            candidates.append((utility, target))
    return max(candidates, key=lambda item: (round(item[0], 12), -item[1][1], -item[1][0]))[1]


class PossessionTracker:
    """Estimador geométrico de controle; não equivale a sensor de contato físico."""

    def __init__(self, confirm_seconds: float = 0.20, lost_grace_seconds: float = 0.15,
                 visibility_grace_seconds: float = 0.15):
        self.confirm_seconds = confirm_seconds
        self.lost_grace_seconds = lost_grace_seconds
        self.visibility_grace_seconds = visibility_grace_seconds
        self.phase: Literal["approach", "align", "acquire", "control", "contest", "lost"] = "approach"
        self._stable = 0.0
        self._loss = 0.0
        self._invisible = 0.0

    def update(self, *, dt: float, ball_visible: bool, distance_to_ball: float,
               heading_error: float, relative_speed: float,
               rival_distance: float = math.inf) -> str:
        dt = max(0.0, dt)
        if not ball_visible:
            self._invisible += dt
            if self._invisible > self.visibility_grace_seconds:
                self.phase = "lost"
                self._stable = 0.0
            return self.phase
        self._invisible = 0.0
        if distance_to_ball > 0.13:
            self._stable = 0.0
            self._loss += dt
            if self._loss > self.lost_grace_seconds:
                self.phase = "lost" if distance_to_ball > 0.24 else "approach"
            return self.phase
        self._loss = 0.0
        if rival_distance <= distance_to_ball + 0.02:
            self.phase = "contest"
            self._stable = 0.0
        elif heading_error > 0.22:
            self.phase = "align"
            self._stable = 0.0
        elif relative_speed > 0.65:
            self.phase = "acquire"
            self._stable = 0.0
        else:
            self._stable += dt
            self.phase = "control" if self._stable >= self.confirm_seconds else "acquire"
        return self.phase
