"""Confrontos em malha fechada no Webots. Este módulo não abre conexões com hardware."""
from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
import time

from simulador.webots.fisica import Control, DEPTH, DT, boundary, clamp, dribbler, guard, rolling
from treinamento import planejador_tatico as old
from treinamento import taticas as tactics
from treinamento.mappo import hint, hint_progressive

TEAMS = ("blue", "yellow")
STEP = round(1 / DT)
PAIRS = (("tatico", "v05"), ("hibrido", "tatico"), ("progressivo", "tatico"))


def against(team):
    return "yellow" if team == "blue" else "blue"


def sign(team):
    return 1 if team == "blue" else -1


def inside_area(position):
    x, y = map(abs,position)
    return x > 3.4 and y < 1.1


def matches(suite):
    if suite in ("reserva", "reserva-freio"):
        result = []
        for offset in (-.95, .35):
            for team in TEAMS:
                for kickoff in TEAMS:
                    result.append(dict(id=len(result), offset=offset, kickoff=kickoff, candidate=team,
                                       seconds=16, open_play=True, reserved=True,
                                       brake=suite=="reserva-freio",
                                       policies={team:"progressivo", against(team):"tatico"}))
        return result
    if suite not in ("duelos", "piloto", "arbitro", "transicao", "aproximacao"):
        raise ValueError(suite)
    if suite not in ("duelos", "transicao", "aproximacao"):
        return [dict(id=0, offset=0., kickoff="blue", candidate="blue", seconds=8,
                     policies=dict(blue="hibrido", yellow="tatico"))]
    cases = []
    for candidate, baseline in PAIRS:
        for offset in (0., -.65, .65):
            for team in TEAMS:
                for kickoff in TEAMS:
                    cases.append(dict(id=len(cases), offset=offset, kickoff=kickoff, candidate=team,
                                      seconds=8, policies={team: candidate, against(team): baseline}))
    if suite in ("transicao", "aproximacao"):
        for case in cases:
            case["open_play"] = True
            if suite == "aproximacao":
                case["brake"] = True
    return cases


def formation(team, offset, open_play=False, reserved=False):
    players = {}
    for color in TEAMS:
        s = sign(color)
        for i, (x, y) in enumerate(((-DEPTH, 0.), (-.91, 0.), (-2.6, -1.25), (-2.6, 1.25),
                                    (-.72, -.89), (-.72, .89))):
            if color == team and i == 1:
                x, y = -.113, offset
            if open_play:
                if color == team:
                    if i == 1:
                        x = -1.113
                    if i in (4, 5):
                        x, y = .72, y * 1.6
                elif i == 1:
                    x = -1.55
                elif i in (4, 5):
                    x, y = -1.8, y * 2.4
            if reserved and i == 1:
                x = -.613 if color == team else -1.95
            if reserved and i in (4, 5):
                x = 1.05 if color == team else -1.9
                y = math.copysign(1.15 if color == team else 1.85, y)
            players[color, i] = (s*x, s*y, 0. if s == 1 else math.pi)
    origin = -.5 if reserved else (-1. if open_play else 0.)
    return (sign(team)*origin, sign(team)*offset), players


def angle_diff(a, b):
    return math.remainder(a-b, 2*math.pi)


def move(position, last, target):
    """Limita velocidade e aceleração do comando de linha e evita a área."""
    x, y = position
    tx, ty = clamp(target[0], -4.39, 4.39), clamp(target[1], -2.89, 2.89)
    if abs(ty) < 1.1:
        tx = clamp(tx, -3.4, 3.4)
    vx, vy = tx - x, ty - y
    scale = max(math.hypot(vx, vy)/1.65, .085)
    dx, dy = vx/scale - last[0], vy/scale - last[1]
    scale = max(math.hypot(dx, dy)/(6.*DT), 1.)
    return last[0] + dx/scale, last[1] + dy/scale


def receive(position, last, target, touched):
    """Antecipa a frenagem usando a distância de parada do comando anterior."""
    if touched:
        return move(position, last, position)
    speed = math.hypot(*last)
    # Projeta a posição final com desaceleração de módulo 6 m/s².
    corrected = tuple(p - v * speed / 12 for p, v in zip(target, last))
    return move(position, last, corrected)


def marking(robots, attackers, ball, goal, previous, policy):
    if policy == "v05":
        mapping = old.assign_dynamic_marks(robots, attackers, ball, goal,
                                           attack_to_own_goal=int(math.copysign(1., goal)))
        target = old.mark_target
    else:
        mapping = tactics.assign(robots, attackers, ball, goal, previous)
        target = tactics.mark_target
    by_id = {r.robot_id: r for r in attackers}
    return mapping, {i: target(by_id[j], goal) for i, j in mapping.items()}


class Game:
    check_score = False

    def __init__(self, pitch, case, referee=None):
        self.pitch, self.case, self.ref = pitch, case, referee
        self.tick = self.round = 0
        self.events, self.frames, self.cycles = [], [], []
        self.score = dict.fromkeys(TEAMS, 0)
        self.reset(case["kickoff"])

    def log(self, event, key=None, **data):
        if key is not None:
            data.update(team=key[0], player=key[1])
        self.events.append(dict(tick=self.tick, round=self.round, event=event, **data))

    def reset(self, team, *, free=None):
        self.round += 1
        ball, positions = free or formation(team, self.case["offset"], self.case.get("open_play", False),
                                            self.case.get("reserved", False))
        self.pitch.reset(ball, positions)
        self.heading = {k: a for k, (x,y,a) in positions.items()}
        self.vel = dict.fromkeys(positions, (0., 0.))
        self.controls = {k: Control() for k in positions}
        self.last_touch = team
        self.kickoff = None if self.case.get("open_play") else team
        self.start_ball = ball
        self.pending = self.owner = self.plan = self.dribble_start = None
        self.marks = {c: {} for c in TEAMS}
        self.targets = {}
        self.touched, self.arrived = set(), set()
        self.blocked = {}
        self.log("restart", team=team)
        if self.ref:
            commands = ["STOP", "PREPARE_KICKOFF_" + team.upper(), "NORMAL_START"]
            if free:
                commands = ["STOP", "DIRECT_FREE_" + team.upper()]
            if self.round == 1:
                commands.insert(0, "HALT")
            for cmd in commands:
                state = self.referee(cmd)
                if state.command != cmd or state.playing != (cmd == "NORMAL_START" or cmd.startswith("DIRECT_FREE_")):
                    raise ValueError("Estado inesperado do GC na saída")
                self.pitch.step()
                self.pitch.step()
            if state.restart_team != team:
                raise ValueError("Equipe de reinício divergente")

    def referee(self, command=None):
        positions = {k: (*n.getPosition()[:2], self.heading[k]) for k, n in self.pitch.players.items()}
        before = self.ref.state
        state = self.ref.step(self.pitch.sim.getTime(), self.pitch.ball.getPosition()[:2], positions, command)
        if command or before is None or before.counter != state.counter or (
                state.blue, state.yellow) != (before.blue, before.yellow):
            self.log("referee", request=command, reply=state.command, score=[state.blue, state.yellow])
        return state

    def wait(self, result):
        for node in self.pitch.players.values():
            node.setVelocity([0.]*6)
        self.pitch.set_ball_speed((0., 0.))
        if not self.ref:
            for _ in range(round(.7/DT)):
                self.pitch.step()
            return
        for step in range(100):
            request = "STOP" if result == "out" else "GOAL_" + result.upper()
            state = self.referee(request if step == 0 else None)
            if not state.playing and (state.blue, state.yellow) == (self.score["blue"], self.score["yellow"]):
                return
            self.pitch.step()
            self.pitch.step()
        raise RuntimeError("O árbitro não confirmou a interrupção e o placar")

    def observe(self):
        self.ball, self.speed = self.pitch.ball_state()
        self.robots = {k: old.Robot(k[1], tuple(n.getPosition()[:2]), tuple(n.getVelocity()[:2]),
                                    self.heading[k], k[1] == 0) for k, n in self.pitch.players.items()}
        contacts = self.pitch.touches()
        for key in sorted(contacts - self.touched):
            self.log("touch", key)
            self.last_touch = key[0]
        self.touched = contacts
        close = set()
        held = []
        for key, robot in self.robots.items():
            distance = math.dist(robot.position, self.ball)
            if distance <= .13:
                close.add(key)
                if key not in self.arrived:
                    self.log("arrival", key)
            delta = math.atan2(self.ball[1]-robot.position[1], self.ball[0]-robot.position[0])
            if self.controls[key].update(self.tick*DT, distance=distance,
                    angle=angle_diff(delta, robot.heading), relative=math.dist(robot.velocity, self.speed),
                    touch=key in contacts, contested=len(contacts)>1):
                held.append(key)
        self.arrived = close
        owner = held[0] if len(held) == 1 else None
        if owner != self.owner:
            if self.owner:
                self.log("loss", self.owner)
            if owner:
                self.log("possession", owner)
            self.plan = self.pending = None
            self.owner = owner
            self.dribble_start = self.ball if owner else None
        if self.kickoff and math.dist(self.start_ball, self.ball) >= .05:
            self.kickoff = None

    def world(self):
        color, number = self.owner
        return old.World(self.robots[self.owner], self.ball, self.speed,
                          tuple(r for k,r in self.robots.items() if k[0] == color and k[1] != number),
                          tuple(r for k,r in self.robots.items() if k[0] != color), sign(color))

    def decide(self):
        color = self.owner[0]
        world = self.world()
        policy = self.case["policies"][color]
        suggest = {"hibrido": hint, "progressivo": hint_progressive}.get(policy)
        suggestion = suggest(world) if suggest else None
        decision = old.choose_action(world) if policy == "v05" else tactics.choose(world, suggestion)
        self.plan = decision
        self.log("decision", self.owner, action=decision.action, hint=suggestion,
                 target=decision.target, receiver=decision.receiver_id)

    def positioning(self):
        for team in TEAMS:
            s = sign(team)
            field = tuple(r for k,r in self.robots.items() if k[0]==team and k[1])
            others = tuple(r for k,r in self.robots.items() if k[0]!=team and k[1])
            own = self.owner and self.owner[0] == team
            if own:
                carrier = self.robots[self.owner]
                for r in field:
                    if r.robot_id != carrier.robot_id:
                        self.targets[team, r.robot_id] = old.support_target(r, carrier, field, others, s)
            else:
                self.marks[team], targets = marking(field, others, self.ball, -s*4.5, self.marks[team],
                                                      self.case["policies"][team])
                for r in field:
                    self.targets[team, r.robot_id] = targets.get(r.robot_id, r.position)
                ahead = tuple(p+.15*v for p,v in zip(self.ball, self.speed))
                chaser = min(field, key=lambda r: math.dist(r.position, ahead))
                self.targets[team, chaser.robot_id] = ahead
        if self.pending:
            receiver, point, tick = self.pending
            if self.tick - tick < 1.5*STEP:
                self.targets[receiver] = point
            else:
                self.pending = None

    def act(self):
        if self.owner and (self.plan is None or self.tick % 16 == 0):
            self.decide()
        if not self.targets or self.tick % 8 == 0:
            self.positioning()
        bv = rolling(self.speed)
        for key, r in self.robots.items():
            team, index = key
            s = sign(team)
            x,y = r.position
            dx,dy = self.ball[0]-x, self.ball[1]-y
            face = math.atan2(dy,dx)
            target = self.targets.get(key, r.position)
            kick = False
            receiving = self.case.get("brake") and self.pending and self.pending[0] == key
            damping = receiving and self.controls[key].can_damp(self.tick*DT)
            if key == self.owner:
                plan = self.plan
                target = plan.target
                if plan.action in ("shoot", "pass"):
                    target = r.position
                    face = math.atan2(plan.target[1]-self.ball[1], plan.target[0]-self.ball[0])
                    kick = (abs(angle_diff(face, r.heading)) < .13 and
                            abs(angle_diff(face, math.atan2(dy,dx))) < .27)
            if self.kickoff and team != self.kickoff:
                target = r.position
            if self.case.get("check_area") and index and inside_area(r.position):
                kick = False
                target = (math.copysign(3.25,x),y)
            orient = (self.case["policies"][team] in ("coletivo","combinacao","infiltracao","vertical","corredor","apoio","aprendido","ritmo","ritmo_rl","triangulo","triangulo_rl") and index
                      and self.controls[key].since is not None)
            if orient and key != self.owner:
                target = r.position
                # Preparar a finalização durante a aquisição, sem autorizar o chute antecipado.
                if s*x > 1.6 and not self.kickoff and self.tick*DT-self.controls[key].since >= .08:
                    face = math.atan2(-y, 4.5*s-x)
            # A 9 rad/s, o ponto frontal a 11 cm deslocaria quase 1 m/s.
            # Girar mais devagar ao receber para preservar o domínio.
            turn = 3.6 if self.controls[key].since is not None else 9.
            if orient and s*x > 1.6:
                turn = 4.6  # velocidade tangencial da bola de aproximadamente 0,51 m/s
            heading = r.heading + clamp(angle_diff(face, r.heading), -turn*DT, turn*DT)
            self.heading[key] = heading
            if index == 0:
                command = guard("cobertura", -s, r.position, self.vel[key], self.ball, self.speed)
                heading = 0. if s == 1 else math.pi
                self.heading[key] = heading
            elif receiving:
                command = receive(r.position, self.vel[key], self.pending[1], damping)
            else:
                command = move(r.position, self.vel[key], target)
            if kick:
                speed = tactics.SHOT_SPEED if plan.action == "shoot" else (plan.metric("speed") or tactics.PASS_SPEED)
                bv = (speed*math.cos(face), speed*math.sin(face))
                self.log(plan.action, key, receiver=plan.receiver_id, target=plan.target, speed=speed, origin=self.ball)
                if self.case.get("check_area"):
                    self.events[-1]["position"] = r.position
                if plan.action == "pass":
                    self.passer = index
                    self.pending = ((team, plan.receiver_id), plan.target, self.tick)
                self.blocked[key] = self.tick + 8
                self.controls[key] = Control()
                self.owner = self.plan = self.dribble_start = None
            elif ((self.controls[key].since is not None or damping) and self.blocked.get(key,0) <= self.tick
                  and (not self.kickoff or self.kickoff == team)):
                # Driblador aproximado por servo de velocidade, apenas após contato.
                if self.dribble_start and math.dist(self.dribble_start, self.ball) > .90:
                    self.log("release", key)
                    self.blocked[key] = self.tick + 30
                    self.controls[key] = Control()
                    bv = (2.2*math.cos(heading), 2.2*math.sin(heading))
                else:
                    bv = dribbler(command, heading, (dx,dy))
            self.vel[key] = command
            node = self.pitch.players[key]
            node.getField("rotation").setSFRotation([0., 0., 1., heading])
            node.setVelocity([*command, 0., 0., 0., 0.])
        self.pitch.set_ball_speed(bv)

    def after_step(self):
        result = boundary(self.ball, self.pitch.ball.getPosition()[:2])
        if result:
            if result != "out":
                self.score[result] += 1
                self.log("goal", team=result)
                team = against(result)
            else:
                self.log("out")
                team = against(self.last_touch)
            self.wait(result)
            self.reset(team)

    def play(self):
        for self.tick in range(self.case["seconds"] * STEP):
            start = time.perf_counter_ns()
            self.observe()
            if self.ref and self.tick % 2 == 0 and not self.referee().playing:
                raise RuntimeError("GC não autorizou o passo")
            if self.tick % 10 == 0:
                self.frames.append(dict(tick=self.tick, ball=[round(n,4) for n in self.ball],
                           players=[[round(n,4) for n in r.position] for r in self.robots.values()]))
            self.act()
            self.cycles.append((time.perf_counter_ns()-start)//1000)
            self.pitch.step()
            self.after_step()
        if self.ref:
            final = self.referee("HALT")
            if final.command != "HALT" or (self.check_score and
                                           [final.blue, final.yellow] != list(self.score.values())):
                raise ValueError("Divergência no encerramento")
        return dict(case=self.case, score=self.score, events=self.events, frames=self.frames, us=self.cycles)


def run(pitch, manifest, path: Path):
    from .arbitro import RefereeClient
    game_class = Game
    if manifest["suite"] == "longa":
        from .partida_arbitrada import LongGame
        if not manifest["official"] or len(manifest["cases"]) != 1:
            raise ValueError("Cada partida arbitrada exige um GC exclusivo")
        game_class = LongGame
    ref = RefereeClient() if manifest["official"] else None
    try:
        with (path / "jogos.jsonl").open("x") as out:
            for case in manifest["cases"]:
                replay = game_class(pitch, case, ref).play()
                print(json.dumps(replay, separators=(",", ":")), file=out, flush=True)
    finally:
        if ref:
            ref.close()


def summarize(path, manifest):
    cases = matches(manifest["suite"])
    rows = [json.loads(line) for line in (path / "jogos.jsonl").read_text().splitlines()]
    if manifest["cases"] != cases or [r["case"] for r in rows] != cases:
        raise ValueError("Bateria incompleta")
    totals = {}
    for row in rows:
        case = row["case"]
        pair = case["policies"][case["candidate"]] + "-" + case["policies"][against(case["candidate"])]
        group = totals.setdefault(pair, {})
        length = STEP * case["seconds"]
        if (len(row["us"]) != length or any(x < 0 for x in row["us"])
                or [f["tick"] for f in row["frames"]] != list(range(0, length, 10))
                or any(len(f["players"]) != 12 for f in row["frames"])):
            raise ValueError("Duração incompleta")
        events = row["events"]
        if (not events or events[0]["event"] != "restart"
                or events[0]["team"] != case["kickoff"]
                or any(a["tick"] > b["tick"] for a,b in zip(events, events[1:]))
                or events[-1]["tick"] >= length):
            raise ValueError("Início ou cronologia inválida")
        if manifest.get("official"):
            commands = [e for e in events if e["event"] == "referee"]
            if (not commands or commands[0]["reply"] != "HALT" or commands[-1]["reply"] != "HALT"
                    or commands[-1]["score"] != [row["score"][c] for c in TEAMS]
                    or sum(c["reply"] == "NORMAL_START" and c["request"] == "NORMAL_START"
                           for c in commands) != sum(e["event"] == "restart" for e in events)):
                raise ValueError("Divergência entre reinícios ou placar e o Game Controller")
        for team in TEAMS:
            stats = group.setdefault(case["policies"][team], Counter())
            counts = Counter(e["event"] for e in events if e.get("team") == team)
            if counts["goal"] != row["score"][team]:
                raise ValueError("Placar inválido")
            stats.update(counts)
            stats["episodes"] += 1
        pending = None
        contacts = set()
        for e in events:
            if e["event"] in ("out", "restart", "goal", "shoot"):
                pending = None
                contacts.clear()
            if "team" not in e:
                continue
            team = e["team"]
            stats = group[case["policies"][team]]
            if e["event"] == "touch":
                contacts.add((team,e["player"]))
            elif e["event"] == "pass":
                pending = e
                contacts.clear()
            elif e["event"] == "possession":
                if (team,e["player"]) not in contacts:
                    raise ValueError("Posse sem toque")
                if pending is not None:
                    target = group[case["policies"][pending["team"]]]
                    result = "intercepted" if team != pending["team"] else (
                        "intended" if e["player"] == pending["receiver"] else "other")
                    target[result] += 1
                    pending = None
            elif e["event"] == "decision" and e.get("hint"):
                stats["suggestions"] += 1
                stats["different"] += e["action"] != e["hint"]
    return totals
