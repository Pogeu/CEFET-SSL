"""Supervisor de experimentos, executado em mundo exclusivo do Webots."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from controller import Supervisor
from simulador.webots.fisica import (
    BALL, COVERAGE, DEPTH, DRAG, DT, KEEPERS, Control, boundary, guard, rolling, unit,
)


class Pitch:
    def __init__(self):
        self.sim = Supervisor()
        self.ms = int(self.sim.getBasicTimeStep())
        assert self.ms == round(DT * 1000)
        self.ball = self.sim.getFromDef("BOLA")
        self.players = {(color, i): self.sim.getFromDef(f"{color.upper()}_{i}")
                        for color in ("blue", "yellow") for i in range(6)}
        for node in [self.ball, *self.players.values()]:
            node.enableContactPointsTracking(self.ms)

    def step(self):
        if self.sim.step(self.ms) == -1:
            raise RuntimeError("Webots encerrou antes do fim do ensaio")

    def touches(self):
        # O ID retornado identifica o sólido consultado. Cruzar os pontos globais
        # dos dois corpos no mesmo passo e ignorar o plano do piso.
        ball_points = [p.point for p in self.ball.getContactPoints() if p.point[2] > .003]
        if not ball_points:
            return set()
        return {key for key, node in self.players.items()
                if any(math.dist(p.point, q) < 1e-5
                       for p in node.getContactPoints() for q in ball_points)}

    def reset(self, ball, formation):
        for j, (key, player) in enumerate(self.players.items()):
            x, y, angle = formation.get(key, (-4.4 + .8 * j, -3.6, 0.))
            player.getField("translation").setSFVec3f([x, y, .055])
            player.getField("rotation").setSFRotation([0., 0., 1., angle])
            player.resetPhysics()
        self.ball.getField("translation").setSFVec3f([*ball, BALL])
        self.ball.resetPhysics()
        self.step()

    def set_ball_speed(self, v):
        # Velocidade planar. O motor continua responsável pela gravidade e impactos.
        self.ball.setVelocity([*v, self.ball.getVelocity()[2], 0., 0., 0.])

    def ball_state(self):
        return tuple(self.ball.getPosition()[:2]), tuple(self.ball.getVelocity()[:2])


def roll_test(pitch, speed):
    pitch.reset((-2., 0.), {})
    frames = []
    for tick in range(100):
        b, v = pitch.ball_state()
        pitch.set_ball_speed((speed, 0.) if tick == 0 else rolling(v))
        pitch.step()
        b, v = pitch.ball_state()
        frames.append([round((tick + 1) * DT, 3), *b, *v])
    return dict(speed=speed, displacement=b[0]+2, expected=.8*speed-.5*DRAG*.8**2, frames=frames)


def launch(pitch, case, mode):
    side, ball, target = case["side"], case["start"], case["target"]
    key = ("yellow" if side > 0 else "blue", 0)
    angle = math.pi if side > 0 else 0.
    formation = {} if mode == "ausente" else {key: (side * DEPTH, 0., angle)}
    pitch.reset(ball, formation)
    keeper = pitch.players[key]
    direction = unit(side * 4.5 - ball[0], target - ball[1])
    initial = tuple(case["speed"] * x for x in direction)
    outcome = "sem_desfecho"
    contact_at = recovered = rebound = None
    control = Control()
    frames = []
    peak = 0.
    vx = vy = 0.
    for tick in range(400):
        b, v = pitch.ball_state()
        if tick == 0:
            v = initial
        pitch.set_ball_speed(v if tick == 0 else rolling(v))
        if mode != "ausente":
            vx, vy = guard(mode, side, keeper.getPosition()[:2], (vx, vy), b, v)
            keeper.setVelocity([vx, vy, 0., 0., 0., 0.])
        pitch.step()
        t = round((tick + 1) * DT, 3)
        point, speed = pitch.ball_state()
        peak = max(peak, math.hypot(*speed))
        touch = key in pitch.touches()
        x, y = keeper.getPosition()[:2]
        if touch and contact_at is None:
            contact_at = t
        if contact_at is not None:
            if rebound is None and side * speed[0] < -.1:
                rebound = t
            if control.update(t, distance=math.dist((x,y), point),
                              angle=math.atan2(point[1]-y, -side * (point[0]-x)),
                              relative=math.hypot(speed[0]-vx, speed[1]-vy), touch=touch):
                recovered = recovered or t
        result = boundary(b, point)
        if tick % 4 == 0 or touch or result:
            frames.append([t, *[round(n, 5) for n in (*point, *speed, x, y, vy)], touch])
        if result:
            outcome = result
            break
        if contact_at is not None and t - contact_at >= 1.:
            outcome = "em_campo"
            break
    return dict(case=case["id"], mode=mode, outcome=outcome, contact=contact_at,
                recovery=recovered, rebound=rebound, end=t, peak=peak, frames=frames)


def main():
    pitch = Pitch()
    path = Path("/out")
    try:
        manifest = json.loads((path / "manifesto.json").read_text())
        if manifest["suite"] in ("fisica", "cobertura"):
            modes = KEEPERS if manifest["suite"] == "fisica" else COVERAGE
            rows = [roll_test(pitch, v) for v in (1., 3., 6.3)]
            (path / "rolagem.json").write_text(json.dumps(rows))
            with (path / "defesas.jsonl").open("x") as out:
                for case in manifest["cases"]:
                    for mode in modes:
                        print(json.dumps(launch(pitch, case, mode), separators=(",", ":")), file=out, flush=True)
        elif manifest["suite"] == "recepcao":
            from simulador.webots.recepcao import run
            run(pitch, manifest, path)
        else:
            from simulador.webots.jogo import run
            run(pitch, manifest, path)
        (path / "concluido").touch()
    except Exception:
        traceback.print_exc()
        # Webots pode encerrar antes de esvaziar o stderr do controlador.
        try:
            (path / "erro.log").write_text(traceback.format_exc())
        except OSError:
            pass
        pitch.sim.simulationQuit(1)
        return
    pitch.sim.simulationQuit(0)


if __name__ == "__main__":
    main()
