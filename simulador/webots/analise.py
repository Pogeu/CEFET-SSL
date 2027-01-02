"""Anota os eventos de replay sem modificar as gravações. Unidades em metros."""
from collections import Counter
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "docs/validacao/xg.json"
END = {"possession", "restart", "out", "infraction", "goal", "pass", "shoot"}


def following(events, index):
    for i in range(index+1, len(events)):
        if events[i]["event"] in END:
            return events[i]
    return {"event":"end"}


def outcome(event, after):
    kind = after["event"]
    if kind == "possession":
        if after["team"] != event["team"]:
            return "interceptado" if event["event"] == "pass" else "desarme"
        return "recebido" if after["player"] == event.get("receiver") else "recuperado"
    if kind == "out":
        return after["reason"]
    if kind == "infraction":
        return after["reason"]
    if kind == "goal":
        return "gol" if event["team"] == after["team"] else "gol_contra"
    return "inconclusivo"


def features(event, frames):
    x,y = event["origin"]
    blue = event["team"] == "blue"
    distance = max(.01, 4.5 - (x if blue else -x))
    angle = math.atan2(.5-y, distance) - math.atan2(-.5-y, distance)
    # Última observação disponível, nunca o quadro seguinte ao disparo.
    frame = frames[event["tick"]//10]
    keeper = frame["players"][6 if blue else 0]
    projected = y * abs(4.5-abs(keeper[0])) / distance
    displacement = min(1., abs(keeper[1]-projected))
    return (1., math.hypot(distance,y)/4, angle*2, displacement*3, abs(y)/2)


def probability(x, weights):
    value = sum(a*b for a,b in zip(x,weights,strict=True))
    return 1/(1+math.exp(-max(-30,min(30,value))))


def samples(game):
    events = game["events"]
    for i,e in enumerate(events):
        if e["event"] == "shoot":
            after = following(events,i)
            yield features(e,game["frames"]), int(outcome(e,after)=="gol")


def calibrate():
    """Ajuste logístico regularizado em partidas antigas. Últimas duas sementes reservadas."""
    games = json.loads((ROOT/"docs/validacao/jogo_aberto.json").read_text())["games"]
    train, test = [], []
    for game in games:
        row = json.loads((ROOT/"execucoes"/game["path"]/"jogos.jsonl").read_text())
        (test if game["case"]["seed"] in (11101,12101) else train).extend(samples(row))
    weights = [0.]*5
    for _ in range(1200):
        grad = [0.] + [.8*w for w in weights[1:]]
        for x,y in train:
            residual = probability(x,weights)-y
            for j,v in enumerate(x):
                grad[j] += v*residual
        weights = [w-.65*g/len(train) for w,g in zip(weights,grad)]
    base = sum(y for _,y in train)/len(train)
    return dict(weights=weights, train=len(train), holdout=len(test), base=base,
                brier=sum((probability(x,weights)-y)**2 for x,y in test)/len(test),
                constant_brier=sum((base-y)**2 for _,y in test)/len(test))


def annotate(row, weights):
    events = row["events"]
    for i,e in enumerate(events):
        if e["event"] in ("pass","loss","shoot"):
            after = following(events,i)
            e["result"] = outcome(e,after)
            if e["event"] == "shoot" and "origin" in e and row["frames"]:
                e["xg"] = round(probability(features(e,row["frames"]),weights),5)


def heatmap(frames):
    """Ocupação dos cinco jogadores de linha por equipe em células de 30 cm."""
    grids = {team:[0]*600 for team in ("blue","yellow")}
    for frame in frames:
        for i,(x,y) in enumerate(frame["players"]):
            if i%6 == 0:
                continue
            col = min(29,max(0,int((x+4.5)/.3)))
            row = min(19,max(0,int((3-y)/.3)))
            grids["blue" if i<6 else "yellow"][30*row+col] += 1
    return grids


def breakdown(paths):
    weights = json.loads(MODEL.read_text())["weights"]
    teams = {}
    for path in sorted(paths):
        game = json.loads((path/"jogos.jsonl").read_text())
        annotate(game,weights)
        for team,policy in game["case"]["policies"].items():
            stats = teams.setdefault(policy,dict(passes=Counter(), losses=Counter(), shots=0,
                                                xg=0., direct=0, tables=0))
            last_pair = None
            for e in game["events"]:
                kind = e["event"]
                if kind == "restart" or (kind == "possession" and e["team"] != team):
                    last_pair = None
                if e.get("team") != team:
                    continue
                if kind == "pass":
                    stats["passes"][e["result"]] += 1
                    pair = e["player"],e["receiver"]
                    stats["tables"] += int(last_pair == pair[::-1] and e["result"] == "recebido")
                    last_pair = pair if e["result"] == "recebido" else None
                elif kind == "loss":
                    stats["losses"][e["result"]] += 1
                elif kind == "shoot":
                    last_pair = None
                    stats["shots"] += 1
                    stats["xg"] += e["xg"]
                    stats["direct"] += int(e["result"]=="gol")
    return teams


if __name__ == "__main__":
    print(json.dumps(calibrate(),indent=2))
