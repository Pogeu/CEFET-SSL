"""Isola o primeiro contato, a aquisição de domínio e a retenção no Webots."""
import json
import math

from .fisica06 import DT, BALL, ROBOT, DRAG, Control, dribbler, rolling, unit

MODES = ("livre", "lento", "amortecido")
FRONTAL = ("parado", "movel")
STEPS = round(1.4 / DT)


def trials():
    return [dict(mode=mode, geometry=g, side=s, speed=v)
            for mode in MODES for g in (*FRONTAL, "lateral", "erro")
            for s in (-1, 1) for v in (3., 4.5)]


def trial(pitch, case):
    side, speed, geometry = case["side"], case["speed"], case["geometry"]
    key = ("blue" if side == 1 else "yellow", 2)
    player = pitch.players[key]
    vy = .35 * side if geometry == "movel" else 0.
    angle = math.pi/2 if geometry == "lateral" else (math.pi if side > 0 else 0.)
    dt = (speed-math.sqrt(speed**2-2*DRAG*(1.8-BALL-ROBOT))) / DRAG
    miss = side*.25 if geometry == "erro" else 0.
    start = (-1.8*side, miss)
    pitch.reset(start, {key: (0., 0., angle)})
    aim = unit((1.8-BALL-ROBOT)*side, vy*dt)
    first, frames = {}, []
    control = Control()
    offset = (0., 0.)
    v = (0., 0.)
    for i in range(STEPS):
        player.setVelocity([0., vy, 0., 0., 0., 0.])
        player.getField("rotation").setSFRotation([0., 0., 1., angle])
        if not i:
            velocity = tuple(u*speed for u in aim)
        elif (control.since is not None and case["mode"] != "livre") or (
                case["mode"] == "amortecido" and control.can_damp(i*DT)):
            velocity = dribbler((0., vy), angle, offset)
        else:
            velocity = rolling(v)
        pitch.set_ball_speed(velocity)
        pitch.step()
        t = (i+1)*DT
        b, v = pitch.ball_state()
        x, y = player.getPosition()[:2]
        offset = b[0]-x, b[1]-y
        distance = math.hypot(*offset)
        delta = math.remainder(math.atan2(offset[1], offset[0])-angle, 2*math.pi)
        contact = key in pitch.touches()
        relative = math.dist(v, player.getVelocity()[:2])
        held = control.update(t, distance=distance, angle=delta, relative=relative, touch=contact)
        for name, success in (("arrival", distance <= .13), ("touch", contact), ("control", held)):
            if success:
                first.setdefault(name, i+1)
        if i%4 == 0 or contact or i+1 == STEPS:
            frames.append([i+1, *map(lambda f: round(f,5), (*b,x,y,relative)), contact, held])
    return dict(case=case, first=first, end=held, frames=frames)


def run(pitch, manifest, path):
    with (path/"recepcoes.jsonl").open("x") as f:
        for case in manifest["cases"]:
            print(json.dumps(trial(pitch, case), separators=(",",":")), file=f, flush=True)


def summarize(path, manifest):
    rows = [json.loads(line) for line in (path/"recepcoes.jsonl").read_text().splitlines()]
    if manifest["cases"] != trials() or [r["case"] for r in rows] != trials():
        raise ValueError("Cenários de recepção divergentes")
    for r in rows:
        if r["frames"][-1][0] != STEPS or r["frames"][-1][-1] != r["end"]:
            raise ValueError("Trajetória de recepção incompleta")
        first = r["first"]
        if "control" in first and ("touch" not in first or first["control"] - first["touch"] < 25):
            raise ValueError("Domínio sem contato ou prematuro")
    stats = {}
    for mode in MODES:
        for frontal in (True, False):
            group = [r for r in rows if r["case"]["mode"] == mode and
                     (r["case"]["geometry"] in FRONTAL) == frontal]
            stats[mode + ("_frontal" if frontal else "_negativo")] = dict(
                n=len(group), retained=sum(r["end"] for r in group),
                **{k:sum(k in r["first"] for r in group) for k in ("arrival","touch","control")})
    return stats
