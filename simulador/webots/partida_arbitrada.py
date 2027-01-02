"""Partida contínua com reposições automáticas e relógio de jogo ativo."""
import math
import random
from pathlib import Path

from treinamento import mappo, planejador_tatico as old, taticas as tactics
from . import apoio
from .autoref import AutoRef
from .jogo import Game, TEAMS, sign
from .fisica import unit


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


COLLECTIVE = ("coletivo", "combinacao")


RUNNERS = ("infiltracao","vertical","corredor")


def run_target(s, y, policy):
    return (3.30 if policy == "infiltracao" else 3.20)*s, math.copysign(.54, y)


def safe_outlet(world, plan):
    """Não entregar o centro da defesa. Buscar o companheiro avançado pelo lado da bola."""
    s = world.attack
    x,y = world.ball
    if s*x >= -1.5 or plan.action != "pass" or plan.target[0]*s > -.5:
        return plan
    wing = (s*.75, math.copysign(2.15,y))
    mates = [r for r in world.teammates if not r.goalkeeper]
    runner = min(mates,key=lambda r:math.dist(r.position,wing))
    options = [wing, (s*.6, math.copysign(1.7,y)), (s*.45,math.copysign(2.65,y))]
    def gap(target):
        return min(old.distance_to_segment(tactics._predicted_blocker(
            r, world.ball, target, tactics.PASS_SPEED), world.ball, target) for r in world.opponents)
    free = max(options,key=gap)
    return old.Decision("pass", free, runner.robot_id, .25, (("gap",gap(free)),))


def through_ball(world, policy):
    """Encontra um atacante que pode chegar ao alvo antes da bola."""
    s = world.attack
    x,y = world.ball
    if abs(y) < 1.45 or s*x < .35:
        return None
    target = run_target(s,y,policy)
    flight = tactics.arrival(math.dist(world.ball,target),tactics.PASS_SPEED)
    field = [r for r in world.teammates if not r.goalkeeper]
    if not field:
        return None
    receiver = min(field,key=lambda r:math.dist(r.position,target))
    gap = math.dist(receiver.position,target)
    if gap > 1.65*(flight-.1):
        return None
    for other in world.opponents + tuple(r for r in field if r != receiver):
        future = tactics._predicted_blocker(other,world.ball,target,tactics.PASS_SPEED)
        if old.distance_to_segment(future,world.ball,target) < .15:
            return None
    return old.Decision("pass",target,receiver.robot_id,1.,(("flight_s",flight),))


def cross(world, hint):
    """Na ala, buscar o pé do finalizador com uma linha livre e tempo para frear."""
    s = world.attack
    x,y = world.ball
    if abs(y) < 1.15 or s*x < -.5:
        return None
    candidates = []
    for mate in world.teammates:
        a,b = mate.position
        if mate.goalkeeper or s*a < 1.6 or s*(a-x) < -1.5 or abs(b) > 1.65:
            continue
        # O receptor freia durante o giro do portador, em vez de seguir correndo.
        speed = min(1.65, math.hypot(*mate.velocity))
        target = (max(-3.32,min(3.32,a+mate.velocity[0]*speed/12)), b+mate.velocity[1]*speed/12)
        dist = math.dist(world.ball,target)
        if not .65 < dist < 4.8:
            continue
        others = world.opponents + tuple(r for r in world.teammates if r != mate)
        gap = min((old.distance_to_segment(tactics._predicted_blocker(r,world.ball,target,tactics.PASS_SPEED),
                                           world.ball,target) for r in others), default=math.inf)
        if gap < (.16 if hint == "pass" else .21):
            continue
        quality = s*target[0] - .5*abs(target[1]) - .16*dist + min(.55,gap)
        candidates.append(old.Decision("pass",target,mate.robot_id,quality,(("gap",gap),)))
    return max(candidates,key=lambda d:d.utility,default=None)


def attack(world, carried=0., policy="ofensivo", previous=None, counter=False):
    weights = "politica_coletiva.json" if policy == "coletivo" else "politica_ataque.json"
    if policy in ("aprendido","ritmo_rl"):
        weights = "politica_apoio.json"
    if policy == "triangulo_rl":
        weights = "politica_ritmo.json"
    actor = mappo.load_actor(Path(mappo.__file__).with_name(weights))
    scores = mappo.logits(mappo.features(world), actor)
    hint = mappo.ACTIONS[scores.index(max(scores))]
    window = tactics.shot(world.ball, world.teammates + world.opponents, world.attack)
    if policy in apoio.FAST:
        return hint, apoio.quick(world, carried, hint, window, aim, previous, counter,
                                 policy in apoio.TRIANGLE)
    if policy in apoio.POLICIES:
        return hint, apoio.attack(world, carried, hint, window, aim, previous, counter)
    decision = tactics.choose(world, hint)
    depth = 4.5-world.attack*world.ball[0]
    if policy == "vertical" and depth > 6.0 and decision.action == "pass":
        # Não devolver a bola ao centro da própria defesa em uma linha sob pressão.
        if world.attack*decision.target[0] < -.8 and abs(decision.target[1]) < 1.55:
            if window:
                return hint, aim(world,window)
            return hint, old.Decision("advance", (world.ball[0]+.5*world.attack,world.ball[1]), None, .1, ())
    if policy in RUNNERS:
        option = through_ball(world, policy)
        if option:
            return hint, option
        if window and depth < 2.35 and abs(world.ball[1]) < 1.4:
            return hint, aim(world, window)
    if policy in COLLECTIVE:
        if window and depth < 2.25 and abs(world.ball[1]) < 1.35:
            return hint, aim(world,window)
        option = cross(world,hint)
        if option:
            return hint, option
        if depth > 3.6:
            viable = [p for r in world.teammates if not r.goalkeeper and
                      (p := tactics._pass(world,r)) and p.metric("progress") > .55]
            if viable:
                return hint, max(viable,key=lambda p:p.utility)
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
    check_score = True

    def reset(self, team, *, free=None):
        super().reset(team, free=free)
        self.last_team = self.previous = None
        self.transition_until = -1
        self.judge = AutoRef(team, self.start_ball, self.tick)
        self.events.append(dict(tick=self.tick, round=self.round, event="placement",
                                team=team, spot=self.start_ball))

    def observe(self):
        before, pending = self.owner, self.pending
        super().observe()
        if self.owner and before != self.owner:
            team = self.owner[0]
            if self.last_team and team != self.last_team:
                self.transition_until = self.tick + 250
            self.last_team = team
            self.previous = self.passer if pending and pending[0] == self.owner else None

    def decide(self):
        color = self.owner[0]
        policy = self.case["policies"][color]
        if policy not in ("ofensivo", *RUNNERS, *COLLECTIVE, *apoio.POLICIES):
            return super().decide()
        world = self.world()
        origin = self.judge.origins.get(self.owner, self.dribble_start)
        hint, self.plan = attack(world, math.dist(origin, self.ball), policy,
                                 self.previous, self.tick < self.transition_until)
        if policy == "corredor":
            self.plan = safe_outlet(world,self.plan)
        self.log("decision", self.owner, action=self.plan.action, hint=hint,
                 target=self.plan.target, receiver=self.plan.receiver_id)

    def positioning(self):
        super().positioning()
        if not self.owner and self.kickoff and self.case["policies"][self.kickoff] in (*RUNNERS, *apoio.TRIANGLE):
            x,y = self.ball
            s = sign(self.kickoff)
            if s*x > .35 and abs(y)>1.45:
                point = run_target(s,y,self.case["policies"][self.kickoff])
                player = min(range(2,6),key=lambda i:math.dist(self.robots[self.kickoff,i].position,point))
                self.targets[self.kickoff,player] = point
        if not self.owner:
            if self.pending:
                (color,receiver),point,_ = self.pending
                if self.case["policies"][color] in apoio.FAST and self.passer:
                    # O passador parte para a devolução durante o voo.
                    s = sign(color)
                    self.targets[color,self.passer] = (
                        s*min(3.2, s*point[0]+.85), point[1]-math.copysign(.95,point[1]))
            return
        color = self.owner[0]
        policy = self.case["policies"][color]
        if policy not in ("ofensivo", *RUNNERS, *COLLECTIVE, *apoio.POLICIES):
            return
        if policy in apoio.POLICIES:
            roles = apoio.shape(self.world(), self.plan, self.tick < self.transition_until, self.previous,
                                policy in apoio.TRIANGLE)
            for player, point in roles.items():
                self.targets[color,player] = point
            return
        s = sign(color)
        keys = [k for k in self.robots if k[0] == color and k != self.owner and k[1]]
        if len(keys) != 4:
            return
        x = min(3.23, max(1.3, self.ball[0]*s + 1.7))
        lanes = [(x*s, -1.15), (x*s, 1.15), (-1.5*s, -.7), (-1.5*s, .7)]
        if policy in COLLECTIVE and s*self.ball[0] > -.5:
            lanes[:2] = [(3.18*s, -.55), (3.18*s, .55)]
        if self.plan and self.plan.action == "shoot":
            lanes[0 if self.ball[1] > 0 else 1] = (3.22*s, -math.copysign(.5, self.ball[1]))
        if policy == "corredor" and s*self.ball[0] < -1.5:
            lanes[:2] = [(.75*s, -2.15), (.75*s, 2.15)]
        if policy in RUNNERS and s*self.ball[0] > .35:
            lanes[:2] = [run_target(s,self.ball[1],policy),run_target(s,-self.ball[1],policy)]
        for point in lanes:
            key = min(keys, key=lambda k: math.dist(self.robots[k].position, point))
            if self.plan and self.plan.action == "pass" and key[1] == self.plan.receiver_id:
                self.targets[key] = self.plan.target
            else:
                self.targets[key] = point
            keys.remove(key)

    def after_step(self):
        after = tuple(self.pitch.ball.getPosition()[:2])
        contacts = self.pitch.touches()
        positions = {k: n.getPosition()[:2] for k,n in self.pitch.players.items()
                     if k in self.judge.origins or k in contacts}
        ruling = self.judge.observe(self.tick, self.ball, after, contacts, positions)
        if not ruling:
            return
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
