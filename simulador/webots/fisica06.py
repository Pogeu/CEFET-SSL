"""Movimento planar e critérios do protocolo V0.6. Distâncias em m, tempo em s."""
from __future__ import annotations

from dataclasses import dataclass
import math

BALL = 0.0215
ROBOT = 0.09
DRAG = 0.6
DT = 0.008
GOAL = 4.5
DEPTH = 4.35
Y_LIMIT = 0.45
KEEPERS = ("ausente", "seguidor", "linha", "plano")
COVERAGE = ("ausente", "plano", "cobertura")
Point = tuple[float, float]


def clamp(x, a, b):
    return min(max(x, a), b)


def unit(x: float, y: float) -> Point:
    norm = math.hypot(x, y)
    return (x / norm, y / norm) if norm > 1e-9 else (0., 0.)


def rolling(v: Point, dt: float = DT) -> Point:
    speed = math.hypot(*v)
    gain = max(0., 1 - DRAG * dt / speed) if speed else 0.
    return v[0] * gain, v[1] * gain


def crossing(ball: Point, velocity: Point, plane: float) -> Point | None:
    """Primeiro (tempo, y) até o plano, sem colisão, com desaceleração escalar."""
    vx, vy = velocity
    if abs(vx) < 1e-6 or (plane - ball[0]) * vx <= 0:
        return None
    scale = (plane - ball[0]) / vx
    speed = math.hypot(vx, vy)
    distance = scale * speed
    delta = speed * speed - 2 * DRAG * distance
    if delta < 0:
        return None
    return 2 * distance / (speed + math.sqrt(delta)), ball[1] + scale * vy


def keeper_velocity(mode: str, side: int, y: float, vy: float, ball: Point,
                    velocity: Point, dt: float = DT) -> float:
    """Velocidade lateral com aceleração limitada e guarda da boca da meta."""
    if mode not in KEEPERS:
        raise ValueError(mode)
    if mode == "ausente":
        return 0.
    target = ball[1]
    hit = crossing(ball, velocity, side * (GOAL if mode == "linha" else DEPTH))
    incoming = hit is not None and hit[0] <= 1.25
    if mode in ("plano", "linha") and incoming:
        target = hit[1]
    elif mode == "plano":
        # Reduz deslocamentos desnecessários com a bola distante ou se afastando.
        target *= min(1., 0.38 / max(0.38, GOAL - side * ball[0]))
    error = clamp(target, -Y_LIMIT, Y_LIMIT) - y
    if mode == "plano" and incoming:
        # Pode cruzar o ponto sem frear. Reavaliar a cada ciclo.
        desired = error / max(dt, hit[0]) * 1.6
    else:
        desired = 5.0 * error
    # Distância de frenagem até o limite, inclusive se o alvo mudar.
    edge = max(0., Y_LIMIT - math.copysign(1., desired) * y)
    limit = min(2.2, math.sqrt(2 * 6. * edge))
    return clamp(vy + clamp(clamp(desired, -limit, limit) - vy, -6 * dt, 6 * dt), -2.2, 2.2)


def guard(mode: str, side: int, position: Point, last: Point, ball: Point, velocity: Point) -> Point:
    """Recua junto à trave se a bola cruzar fora do alcance no plano usual."""
    x, y = position
    if mode != "cobertura":
        return 0., keeper_velocity(mode, side, y, last[1], ball, velocity)
    front = crossing(ball, velocity, side * DEPTH)
    goal = crossing(ball, velocity, side * GOAL)
    narrow = (goal is not None and goal[0] < 1.25 and abs(goal[1]) < .5
              and (front is None or abs(front[1]) > Y_LIMIT + ROBOT + BALL))
    tx = side * (GOAL - ROBOT if narrow else DEPTH)
    dx = tx - x
    vx = math.copysign(min(math.sqrt(12 * abs(dx)), abs(dx) / DT), dx)
    vy = keeper_velocity("plano", side, y, last[1], ball, velocity)
    if narrow:
        remaining = max(DT, goal[0])
        vy = clamp((math.copysign(.43, ball[1]) - y) * 1.6 / remaining, -2.2, 2.2)
    norm = max(1., math.hypot(vx, vy) / 2.2)
    ax, ay = vx/norm - last[0], vy/norm - last[1]
    scale = max(1., math.hypot(ax, ay) / (6. * DT))
    return last[0] + ax/scale, last[1] + ay/scale


def boundary(old: Point, new: Point) -> str | None:
    """Classifica o primeiro cruzamento completo, interpolando no passo."""
    hits = []
    for i, limit in enumerate((GOAL + BALL, 3. + BALL)):
        if abs(new[i]) < limit or abs(old[i]) >= limit:
            continue
        t = (math.copysign(limit, new[i]) - old[i]) / (new[i] - old[i])
        y = old[1] + t * (new[1] - old[1])
        event = "out"
        if i == 0 and abs(y) <= .5 - BALL:
            event = "blue" if new[0] > 0 else "yellow"
        hits.append((t, event))
    return min(hits)[1] if hits else None


@dataclass
class Control:
    """Evidência contínua de controle frontal, independente da ordem de drible."""
    since: float | None = None
    last_touch: float | None = None
    held: bool = False

    def can_damp(self, now: float) -> bool:
        """Só persiste após toque alinhado. update apaga o toque em perda e disputa."""
        return self.last_touch is not None and 0 <= now - self.last_touch <= .0400001

    def update(self, now: float, *, distance: float, angle: float, relative: float,
               touch: bool, contested: bool = False, visible: bool = True) -> bool:
        if touch:
            self.last_touch = now
        recent = self.can_damp(now)
        if (not visible or contested or not recent or distance > .125 or
                abs(angle) > .45 or relative > .65):
            self.since = None
            self.held = False
            if not visible or contested or distance > .125 or abs(angle) > .45:
                self.last_touch = None
        elif self.since is None:
            if touch:
                self.since = now
        else:
            self.held = now - self.since >= .2 - 1e-9
        return self.held


def dribbler(command: Point, heading: float, offset: Point) -> Point:
    """Velocidade alvo planar para amortecer o toque na face frontal do robô."""
    return (command[0] + 32*(.108*math.cos(heading)-offset[0]),
            command[1] + 32*(.108*math.sin(heading)-offset[1]))
