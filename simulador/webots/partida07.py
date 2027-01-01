"""Partida contínua com reposições automáticas e relógio de jogo ativo."""
import json
import math
import random
from pathlib import Path
import time

from treinamento import mappo, planejador_tatico as old, taticas06 as tactics
from .arbitro import RefereeClient
from .autoref07 import AutoRef
from .jogo06 import Game, STEP, TEAMS, sign
from .fisica06 import unit


def free_formation(team, ball, seed=0):
    """Distribuição simétrica por cor, com corredor livre para a cobrança."""
    s = sign(team)
    x, y = ball
    rng = random.Random(seed)
    # Variar a orientação inicial e os apoios, mantendo a bola no local da falta.
    dx, dy = unit(s * 4.5 - x, -y)
    turn = rng.uniform(-.23, .23)
    dx, dy = dx*math.cos(turn)-dy*math.sin(turn), dy*math.cos(turn)+dx*math.sin(turn)
    dy = max(-.96,min(.96,dy))
    dx = math.copysign(math.sqrt(1-dy*dy),dx)
    if abs(x-.113*dx) > 4.41:
        dx = math.copysign(.97, dx)
        dy = math.copysign(math.sqrt(1-dx*dx), dy)
    players = {(team, 1): (x-.113*dx, y-.113*dy, math.atan2(dy, dx))}
    for color in TEAMS:
        own = color == team
        slots = ((-4.35, 0.), (0., 0.), (-1.8, -.8), (-1.8, .8), (2.6, -1.3), (2.6, 1.3)) if own else (
            (4.35, 0.), (2.35, 0.), (1.85, -1.45), (1.85, 1.45), (-.6, -.8), (-.6, .8))
        for i, (u, v) in enumerate(slots):
            if own and i == 1:
                continue
            a, b = s*u, s*v
            if i:
                a += s * rng.uniform(-.33, .33)
                b += s * rng.uniform(-.38, .38)
                if own and s*x > 1. and abs(y) > 1.6 and i in (4,5) and b*y > 0:
                    a, b = s*rng.uniform(3.,3.25), math.copysign(rng.uniform(.32,.8), y)
            if i:
                offsets = (0., .68, -.68, 1.05, -1.05, 1.5, -1.5, 2., -2., 2.45, -2.45)
                b = next(v for d in offsets if abs(v := b + s*d) <= 2.85
                         and math.dist((a,v), ball) >= .65
                         and all(math.dist((a,v), p[:2]) >= .23 for p in players.values()))
            players[color, i] = (a, b, math.atan2(y-b, x-a))
    return ball, players


def aim(world, window):
    """Entre alvos livres, exigir mais deslocamento do goleiro no plano de defesa."""
    s = world.attack
    depth = 4.5 - s*world.ball[0]
    keeper = next((r for r in world.opponents if r.goalkeeper), None)
    if keeper is None or depth < .25:
        return window
    targets = [window.target]
    for y in (-.42, .42):
        target = (4.5*s, y)
        if abs(y + .0215*(y-world.ball[1])/depth) > .47:
            continue
        if all(old.distance_to_segment(tactics._predicted_blocker(r, world.ball, target, tactics.SHOT_SPEED),
                                       world.ball, target) > tactics.CONTACT + .012
               for r in world.teammates + world.opponents):
            targets.append(target)

    def displacement(point):
        t = tactics.arrival(math.dist(world.ball, point), tactics.SHOT_SPEED)
        hit = point[1] + .15*(world.ball[1]-point[1])/depth
        return abs(hit - keeper.position[1] - t*keeper.velocity[1])

    target = max(targets, key=displacement)
    return old.Decision("shoot", target, None, window.utility, (("displacement", displacement(target)),))


def attack(world, carried=0.):
    actor = mappo.load_actor(Path(mappo.__file__).with_name("politica_ataque.json"))
    scores = mappo.logits(mappo.features(world), actor)
    hint = mappo.ACTIONS[scores.index(max(scores))]
    decision = tactics.choose(world, hint)
    window = tactics.shot(world.ball, world.teammates + world.opponents, world.attack)
    depth = 4.5-world.attack*world.ball[0]
    if depth < 3.6 and abs(world.ball[1]) > 1.6:
        for r in world.teammates:
            if r.position[0]*world.attack > 2.85 and abs(r.position[1]) < 1.1:
                target = tactics.predict(world.ball, r)
                if target and all(old.distance_to_segment(o.position, world.ball, target) > .16
                                  for o in world.opponents):
                    return hint, old.Decision("pass",target,r.robot_id,.5,())
    if window and (decision.action == "shoot" or depth < (4.7 if hint == "shoot" else 3.4)):
        decision = aim(world, window)
    if carried > .48 and decision.action in ("advance", "protect"):
        passes = [p for r in world.teammates if not r.goalkeeper and (p := tactics._pass(world, r))]
        if passes:
            decision = max(passes, key=lambda p: p.utility)
        elif window:
            decision = aim(world, window)
    return hint, decision


class LongGame(Game):
    def reset(self, team, *, free=None):
        super().reset(team, free=free)
        self.judge = AutoRef(team, self.start_ball, self.tick)
        self.events.append(dict(tick=self.tick, round=self.round, event="placement",
                                team=team, spot=self.start_ball))

    def decide(self):
        color, number = self.owner
        if self.case["policies"][color] != "ofensivo":
            return super().decide()
        world = old.World(self.robots[self.owner], self.ball, self.speed,
                          tuple(r for k,r in self.robots.items() if k[0] == color and k[1] != number),
                          tuple(r for k,r in self.robots.items() if k[0] != color), sign(color))
        origin = self.judge.origins.get(self.owner, self.dribble_start)
        hint, self.plan = attack(world, math.dist(origin, self.ball))
        self.log("decision", self.owner, action=self.plan.action, hint=hint,
                 target=self.plan.target, receiver=self.plan.receiver_id)

    def positioning(self):
        super().positioning()
        if not self.owner:
            return
        color = self.owner[0]
        if self.case["policies"][color] != "ofensivo":
            return
        s = sign(color)
        keys = [k for k in self.robots if k[0] == color and k != self.owner and k[1]]
        if len(keys) != 4:
            return
        x = min(3.23, max(1.3, self.ball[0]*s + 1.7))
        lanes = [(x*s, -1.15), (x*s, 1.15), (-1.5*s, -.7), (-1.5*s, .7)]
        if self.plan and self.plan.action == "shoot":
            lanes[0 if self.ball[1] > 0 else 1] = (3.22*s, -math.copysign(.5, self.ball[1]))
        for point in lanes:
            key = min(keys, key=lambda k: math.dist(self.robots[k].position, point))
            if self.plan and self.plan.action == "pass" and key[1] == self.plan.receiver_id:
                self.targets[key] = self.plan.target
            else:
                self.targets[key] = point
            keys.remove(key)

    def play(self):
        for self.tick in range(self.case["seconds"] * STEP):
            start = time.perf_counter_ns()
            self.observe()
            if self.tick % 2 == 0 and not self.referee().playing:
                raise RuntimeError("Jogo sem autorização do GC")
            if self.tick % 10 == 0:
                self.frames.append(dict(tick=self.tick, ball=[round(n,4) for n in self.ball],
                           players=[[round(n,4) for n in r.position] for r in self.robots.values()]))
            self.act()
            self.cycles.append((time.perf_counter_ns()-start)//1000)
            self.pitch.step()
            after = tuple(self.pitch.ball.getPosition()[:2])
            contacts = self.pitch.touches()
            positions = {k: n.getPosition()[:2] for k,n in self.pitch.players.items()
                         if k in self.judge.origins or k in contacts}
            ruling = self.judge.observe(self.tick, self.ball, after, contacts, positions)
            if not ruling:
                continue
            if ruling.scorer:
                self.score[ruling.scorer] += 1
                self.log("goal", team=ruling.scorer, before=self.ball, after=after)
            else:
                foul = ruling.reason in ("toque_duplo", "drible_longo")
                self.log("infraction" if foul else "out", team=self.judge.last, restart=ruling.team,
                         reason=ruling.reason, before=self.ball, after=after)
            self.wait(ruling.scorer or "out")
            free = None if ruling.scorer else free_formation(ruling.team, ruling.spot, self.case["seed"] + self.round)
            self.reset(ruling.team, free=free)
        final = self.referee("HALT")
        if final.command != "HALT" or [final.blue, final.yellow] != list(self.score.values()):
            raise ValueError("Divergência no encerramento")
        return dict(case=self.case, score=self.score, events=self.events, frames=self.frames, us=self.cycles)


def run(pitch, manifest, path):
    ref = RefereeClient()
    try:
        case, = manifest["cases"]
        replay = LongGame(pitch, case, ref).play()
        with (path / "jogos.jsonl").open("x") as out:
            print(json.dumps(replay, separators=(",", ":")), file=out)
    finally:
        ref.close()
