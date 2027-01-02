"""Painel de ataque sob arbitragem e classificação dos lances após a reposição."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from .temporada import execute, schedule, summarize
from .jogo import inside_area


def classify(events):
    counts = defaultdict(Counter)
    goals = []
    taker = last = shot = receiver = None
    live = turnover = False
    for e in events:
        kind, team = e["event"], e.get("team")
        key = (team, e.get("player"))
        if kind == "restart":
            taker = last = shot = receiver = None
            live = turnover = False
        elif kind == "touch" and taker is None:
            taker = key
        elif kind == "possession":
            if taker is not None and key != taker:
                live = True
                if team != taker[0]:
                    turnover = True
            if receiver == key:
                counts[team]["recepcoes"] += 1
            receiver = shot = None
            last = key
        elif kind == "loss":
            last = None
        elif kind == "pass":
            receiver = (team,e["receiver"])
            counts[team]["passes"] += 1
            shot = None
        elif kind == "shoot":
            shot = team if live and last == key else None
            counts[team]["chutes"] += 1
            if shot:
                counts[team]["chutes_abertos"] += 1
        elif kind == "infraction":
            counts[team]["infracoes"] += 1
        elif kind == "goal":
            counts[team]["gols"] += 1
            if shot == team:
                counts[team]["abertos"] += 1
                if turnover:
                    counts[team]["com_troca"] += 1
            goals.append(dict(team=team, tick=e["tick"], aberto=shot==team, troca=turnover))
    return counts, goals


def panel(policy, seed, seconds):
    cases = schedule(seconds)[:4]
    for c in cases:
        c["seed"] = seed
        if policy in ("vertical","corredor","apoio","aprendido","ritmo","ritmo_rl","triangulo","triangulo_rl"):
            c["check_area"] = True
        c["policies"] = {k:policy if v=="ofensivo" else "ofensivo" for k,v in c["policies"].items()}
    return cases


def report(paths):
    groups = defaultdict(lambda:defaultdict(Counter))
    seen = set()
    games = []
    for path in sorted(paths):
        row = json.loads((path/"jogos.jsonl").read_text())
        case, = json.loads((path/"manifesto.json").read_text())["cases"]
        if summarize(case,row) != json.loads((path/"resumo.json").read_text()):
            raise ValueError(f"Resumo divergente em {path}")
        candidate, = set(case["policies"].values()) - {"ofensivo"}
        key = candidate,case["seed"],case["id"]
        if key in seen or case not in panel(candidate,case["seed"],case["seconds"]):
            raise ValueError(f"Caso inválido ou repetido em {path}")
        seen.add(key)
        if case.get("check_area") and any(e["event"] in ("shoot","pass") and e["player"]
                                          and inside_area(e["position"]) for e in row["events"]):
            raise ValueError("Disparo dentro da área")
        totals, goals = classify(row["events"])
        for team,policy in case["policies"].items():
            groups[candidate][policy].update(totals[team])
            groups[candidate][policy]["segundos"] += case["seconds"]
        games.append(dict(path=path.name,case=case,score=row["score"],goals=goals))
    expected = {(p,s,i) for p in ("coletivo","combinacao") for s in (3101,4101) for i in range(4)}
    second = {("infiltracao",s,i) for s in (5101,6101) for i in range(4)}
    third = {("vertical",s,i) for s in (7101,8101) for i in range(4)}
    fourth = {("corredor",s,i) for s in (9101,10101,11101,12101) for i in range(4)}
    complete = seen in (expected,second,third,fourth,expected|second|third|fourth) and all(
        g["case"]["seconds"]==120 for g in games)
    return dict(complete=complete, groups=groups, games=games)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--piloto", action="store_true")
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--infiltracao", action="store_true")
    suite.add_argument("--vertical", action="store_true")
    suite.add_argument("--corredor", action="store_true")
    suite.add_argument("--conferir", type=Path, nargs="+")
    args = parser.parse_args()
    if args.conferir:
        result = report(args.conferir)
        if not result["complete"]:
            parser.error("Conjunto incompleto ou diferente do protocolo")
        print(json.dumps(result,indent=2))
        return
    if args.piloto:
        policy = "vertical" if args.vertical else "infiltracao" if args.infiltracao else "coletivo"
        cases = panel(policy,2301,60)[:2]
    elif args.corredor:
        cases = [case for seed in (9101,10101,11101,12101) for case in panel("corredor",seed,120)]
    elif args.vertical:
        cases = [case for seed in (7101,8101) for case in panel("vertical",seed,120)]
    elif args.infiltracao:
        cases = [case for seed in (5101,6101) for case in panel("infiltracao",seed,120)]
    else:
        cases = [case for policy in ("coletivo","combinacao") for seed in (3101,4101)
                 for case in panel(policy, seed, 120)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        paths = list(pool.map(execute, cases, ["piloto" if args.piloto else "aberto"]*len(cases)))
    print(json.dumps(report(paths)["groups"]))


if __name__ == "__main__":
    main()
