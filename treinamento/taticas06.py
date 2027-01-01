"""Táticas SSL V0.6. Coordenadas em m, tempos em s e ângulos em radianos."""
from __future__ import annotations

import math
from itertools import permutations

from simulador.webots.fisica06 import BALL as BALL_RADIUS, DRAG, ROBOT as ROBOT_RADIUS
from treinamento.planejador_tatico import Decision, Point, Robot, World, clamp, distance, distance_to_segment

CONTACT = ROBOT_RADIUS + BALL_RADIUS
PASS_SPEED = 4.5
SHOT_SPEED = 6.3
# Intercepto, comprimento, folga no corredor e distância do receptor ao alvo.
PASS_COEF = (1.9409654830146792, -1.340337404981334, 0.625400397676628, 0.045428792983428466)


def arrival(length: float, speed: float) -> float:
    """Primeira raiz de d = vt − at²/2, com rejeição além da distância de parada."""
    delta = speed * speed - 2 * DRAG * length
    if delta < 0 or speed <= 0:
        return math.inf
    return 2 * length / (speed + math.sqrt(delta))


def _project(robot: Robot, t: float) -> Point:
    vx, vy = robot.velocity
    # Limita a influência de saltos de velocidade registrados após colisões.
    t *= 1.65 / max(1.65, math.hypot(vx, vy))
    return robot.position[0] + vx * t, robot.position[1] + vy * t


def _legal(point: Point) -> bool:
    x, y = map(abs, point)
    return x <= 4.4 and y <= 2.9 and (x <= 3.4 or y >= 1.1)


def predict(ball: Point, receiver: Robot) -> Point | None:
    """Ponto futuro do aliado, em movimento uniforme durante o passe."""
    target = receiver.position
    for _ in range(10):
        t = arrival(distance(ball, target), PASS_SPEED)
        if t > 1.4:
            return None
        future = _project(receiver, t)
        if distance(future, target) < .002:
            return future if _legal(future) else None
        target = future
    return None


def features(start: Point, target: Point, receiver: Point,
             opponents: tuple[Point, ...]) -> tuple[float, ...]:
    gap = min((distance_to_segment(p, start, target) for p in opponents), default=2.)
    return 1., distance(start, target), min(gap, 2.), distance(receiver, target)


def probability(inputs: tuple[float, ...], coef: tuple[float, ...] = PASS_COEF) -> float:
    value = sum(a * b for a, b in zip(inputs, coef))
    return 1 / (1 + math.exp(-clamp(value, -30., 30.)))


def _predicted_blocker(robot: Robot, start: Point, target: Point, speed: float) -> Point:
    """Projeta o obstáculo no instante da maior aproximação ao corredor."""
    dx, dy = target[0] - start[0], target[1] - start[1]
    length = max(1e-9, math.hypot(dx, dy))
    along = ((robot.position[0] - start[0]) * dx + (robot.position[1] - start[1]) * dy) / length
    return _project(robot, min(.6, arrival(clamp(along, 0., length), speed)))


def shot(ball: Point, obstacles: tuple[Robot, ...], attack: int) -> Decision | None:
    """Subtrai sombras angulares da boca do gol e avalia o centro das janelas livres."""
    depth = 4.5 - attack * ball[0]
    if depth < .05:
        return None
    # O centro deve passar entre as traves tanto no plano quanto após a
    # travessia da bola inteira. Em ângulo rasante os limites são distintos.
    post = .5 - BALL_RADIUS - .02
    planes = (depth, depth + BALL_RADIUS)
    low = max(math.atan2(-post - ball[1], x) for x in planes)
    high = min(math.atan2(post - ball[1], x) for x in planes)
    if high - low <= .008:
        return None
    windows = [(low, high)]
    center = (4.5 * attack, 0.)
    for robot in obstacles:
        x, y = _predicted_blocker(robot, ball, center, SHOT_SPEED)
        dx, dy = attack * (x - ball[0]), y - ball[1]
        if dx <= 0 or dx > depth + CONTACT:
            continue
        bearing = math.atan2(dy, dx)
        radius = math.asin(min(1., (CONTACT + .012) / max(1e-9, math.hypot(dx, dy))))
        left, right = bearing - radius, bearing + radius
        windows = [(a, b) for start, end in windows
                   for a, b in ((start, min(end, left)), (max(start, right), end))
                   if b - a > .008]
        if not windows:
            return None
    best = None
    for left, right in windows:
        target = (center[0], ball[1] + depth * math.tan(.5 * (left + right)))
        if any(distance_to_segment(_predicted_blocker(o, ball, target, SHOT_SPEED), ball, target)
               <= CONTACT for o in obstacles):
            continue
        t = arrival(distance(ball, target), SHOT_SPEED)
        # Tamanho aparente e tempo de reação. Escore heurístico, sem calibração xG.
        width = right - left
        score = (1 - math.exp(-5. * width)) * math.exp(-1.05 * t)
        if best is None or (round(score, 12), -attack * target[1]) > (
                round(best.utility, 12), -attack * best.target[1]):
            best = Decision("shoot", target, None, score, (("open_rad", width), ("flight_s", t)))
    return best


def _pass(world: World, receiver: Robot) -> Decision | None:
    target = predict(world.ball, receiver)
    if target is None:
        return None
    progress = (target[0] - world.ball[0]) * world.attack
    if progress < -.25 or distance(world.ball, target) < .4:
        return None
    obstacles = world.opponents + tuple(r for r in world.teammates if r.robot_id != receiver.robot_id)
    if any(distance_to_segment(_predicted_blocker(r, world.ball, target, PASS_SPEED), world.ball, target)
           <= CONTACT + .02 for r in obstacles):
        return None
    x = features(world.ball, target, receiver.position, tuple(r.position for r in world.opponents))
    estimate = probability(x)
    t = arrival(x[1], PASS_SPEED)
    # O modelo pontua só comandos históricos. Vetar também o alvo que já está coberto.
    if estimate < .28 or any(distance(target, _project(r, t)) < .23 for r in world.opponents):
        return None
    future_shot = shot(target, obstacles, world.attack)
    threat = future_shot.utility if future_shot else 0.
    score = estimate * (.22 + .24 * clamp(progress, 0., 1.5) + .44 * threat) - (1 - estimate) * .14
    return Decision("pass", target, receiver.robot_id, score,
                    (("receive_probability", estimate), ("flight_s", t), ("progress", progress),
                     ("next_shot_score", threat)))


def choose(world: World, action_hint: str | None = None) -> Decision:
    """Classifica ações viáveis. Uma sugestão aprendida só desempata opções próximas."""
    if world.attack not in (-1, 1):
        raise ValueError("attack deve ser -1 ou 1")
    if action_hint not in (None, "shoot", "pass", "advance"):
        raise ValueError(f"Sugestão inválida: {action_hint}")
    obstacles = world.teammates + world.opponents
    candidates = []
    goal = shot(world.ball, obstacles, world.attack)
    if goal:
        candidates.append(goal)
    for receiver in sorted(world.teammates, key=lambda r: r.robot_id):
        if receiver.goalkeeper or receiver.robot_id == world.carrier.robot_id:
            continue
        option = _pass(world, receiver)
        if option:
            candidates.append(option)
    x, y = world.carrier.position
    steps = ((.4, 0.), (.4, -.36), (.4, .36))
    if not _legal((x + world.attack * .4, y)):
        steps += ((0., -.36), (0., .36))
    for forward, lateral in steps:
        target = (x + world.attack * forward, y + world.attack * lateral)
        if not _legal(target):
            continue
        gap = min((distance_to_segment(_project(r, .2), (x, y), target)
                   for r in obstacles), default=1.)
        if gap <= 2 * ROBOT_RADIUS:
            continue
        utility = .13 + .19 * min(gap, 1.) - .08 * abs(lateral) - .07 * (forward == 0.)
        candidates.append(Decision("advance", target, None, utility, (("gap", gap),)))
    if not candidates:
        return Decision("protect", (x, y), None, 0., ())
    return max(candidates, key=lambda c: c.utility + .075 * (c.action == action_hint))


def mark_target(opponent: Robot, own_goal_x: float) -> Point:
    """Entre o adversário projetado e a meta, respeitando a área do goleiro."""
    x, y = _project(opponent, .16)
    dx = own_goal_x - x
    length = math.hypot(dx, y) or 1.
    point = (clamp(x + .36 * dx / length, -4.4, 4.4), clamp(y - .36 * y / length, -2.9, 2.9))
    return point if _legal(point) else (math.copysign(3.4, point[0]), point[1])


def assign(defenders: tuple[Robot, ...], threats: tuple[Robot, ...], ball: Point,
           own_goal_x: float, previous: dict[int, int], *, switch_cost: float = .12) -> dict[int, int]:
    """Minimiza tempo ponderado pela urgência e custo de trocar de marca."""
    def urgency(r: Robot) -> float:
        x, y = _project(r, .16)
        return .55 / (1 + distance((x, y), ball)) + .45 / (1 + math.hypot(own_goal_x - x, y))

    available = sorted((d for d in defenders if not d.goalkeeper), key=lambda d: d.robot_id)[:5]
    ranked = sorted((r for r in threats if not r.goalkeeper), key=lambda r: (-urgency(r), r.robot_id))
    selected = ranked[:len(available)]
    if not selected:
        return {}
    ids = [d.robot_id for d in available]
    costs = []
    for opponent in selected:
        target = mark_target(opponent, own_goal_x)
        weight = 1 + 1.5 * urgency(opponent)
        costs.append({
            d.robot_id: weight * distance(_project(d, .12), target) / 1.5
            + switch_cost * (d.robot_id in previous and previous[d.robot_id] != opponent.robot_id)
            for d in available
        })
    best = min(permutations(ids, len(selected)),
               key=lambda order: sum(row[i] for row, i in zip(costs, order)))
    return {i: r.robot_id for i, r in zip(best, selected)}
