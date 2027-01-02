"""Reconstrói indicadores de cada confronto usando os replays locais auditados."""
import argparse
from collections import Counter
import json
from statistics import median

from .analise import ROOT, breakdown
from .jogo import inside_area, STEP
from .campeonato import pilots, completed, audit, seeds_for, interval

OUTPUT = ROOT/"docs/validacao/diagnostico.json"


def metrics(data):
    result = {}
    for candidate,group in data["groups"].items():
        games = [g for g in data["games"] if candidate in g["case"]["policies"].values()]
        paths = [ROOT/"execucoes"/g["path"] for g in games]
        teams = breakdown(paths)
        for policy,stats in teams.items():
            counts = group[policy]
            if (stats["passes"]["recebido"] != counts["recepcoes"]
                    or sum(stats["passes"].values()) != counts["passes"]
                    or stats["shots"] != counts["chutes"]):
                raise ValueError(f"Divergência de classificação para {policy}")
            stats["xg"] = round(stats["xg"],5)
            stats["pass_rate"] = counts["recepcoes"]/counts["passes"] if counts["passes"] else None
            stats["goals_per_minute"] = counts["abertos"]*60/counts["segundos"]
            stats["fouls_per_120s"] = counts["infracoes"]*120/counts["segundos"]
            stats["totals"] = counts
        outcomes = Counter()
        commits = Counter()
        timings = []
        for game,path in zip(games,paths):
            commits[json.loads((path/"manifesto.json").read_text())["git"]["commit"]] += 1
            timings.append(json.loads((path/"resumo.json").read_text())["cycle_p95_us"])
            blue,yellow = game["score"]["blue"],game["score"]["yellow"]
            diff = (blue-yellow)*(1 if game["case"]["policies"]["blue"]==candidate else -1)
            outcomes["wins" if diff>0 else "losses" if diff<0 else "draws"] += 1
        result[candidate] = dict(games=len(games),teams=teams,results=outcomes,
                                 commits=commits,median_cycle_p95_us=median(timings))
    return result


def confirmed_recoveries(events, goals):
    """No mesmo lance, exigir domínio adversário anterior ao domínio da equipe que marca."""
    live = {(g["team"],g["tick"]) for g in goals if g["aberto"]}
    held = set()
    recovered = set()
    counts = Counter()
    for e in events:
        if e["event"] == "restart":
            held.clear()
            recovered.clear()
        elif e["event"] == "possession":
            if held - {e["team"]}:
                recovered.add(e["team"])
            held.add(e["team"])
        elif (e["event"] == "goal" and e["team"] in recovered
              and (e["team"],e["tick"]) in live):
            counts[e["team"]] += 1
    return counts


def area_flags(row, goals):
    """Sensibilidade pós-hoc. Amostras de 80 ms da trajetória do finalizador."""
    live = {(g["team"],g["tick"]) for g in goals if g["aberto"]}
    flags = []
    start, shot = 0, None
    for e in row["events"]:
        if e["event"] == "restart":
            start, shot = e["tick"], None
        elif e["event"] == "shoot":
            shot = e
        elif e["event"] == "goal" and (e["team"],e["tick"]) in live:
            if not shot or shot["team"] != e["team"]:
                raise ValueError("Gol aberto sem chute correspondente")
            if not shot["player"]:
                continue
            # O controlador registra os seis azuis por ID, depois os seis amarelos.
            player = shot["player"] + (6 if e["team"]=="yellow" else 0)
            first, end = max(start,shot["tick"]-STEP),shot["tick"]
            samples = row["frames"][(first+9)//10:(end+9)//10]
            hits = [f["tick"] for f in samples if inside_area(f["players"][player])]
            if hits:
                flags.append(dict(team=e["team"],player=shot["player"],goal_tick=e["tick"],
                                  shot_tick=end,first_hit=hits[0],samples=len(hits)))
    return flags


def league_details(panel, policy):
    """Conferência por bloco, com desagregação por cor e saída."""
    seeds = seeds_for(policy)
    sides = (policy, "ofensivo")
    blocks = {s: {name: Counter() for name in sides} for s in seeds}
    splits = {}
    max_round = 0
    manifests = set()
    flagged = {}
    for game in panel["games"]:
        case = game["case"]
        folder = ROOT/"execucoes"/game["path"]
        manifest = json.loads((folder/"manifesto.json").read_text())
        manifests.add((manifest["git"]["commit"],manifest["image"],manifest["step"]))
        row = json.loads((folder/"jogos.jsonl").read_text())
        events = row["events"]
        max_round = max(max_round, max(e["round"] for e in events))
        recovered = confirmed_recoveries(events,game["goals"])
        flags = area_flags(row,game["goals"])
        if flags:
            flagged[game["path"]] = flags
        color = next(c for c,name in case["policies"].items() if name==policy)
        key = f'{color}_{case["policies"][case["kickoff"]]}'
        split = splits.setdefault(key,{name:Counter() for name in sides})
        for team,name in case["policies"].items():
            opened = sum(g["aberto"] for g in game["goals"] if g["team"] == team)
            filtered = opened-sum(f["team"]==team for f in flags)
            counts = dict(games=1,goals=game["score"][team],opened=opened,recovered=recovered[team],
                          outside_before_shot=filtered)
            blocks[case["seed"]][name].update(counts)
            split[name].update(counts)
    if max_round >= min(b-a for a,b in zip(seeds,seeds[1:])):
        raise ValueError("Verificar sobreposição das sementes de reposição")
    if len(manifests) != 1:
        raise ValueError("O código, a imagem ou o passo mudaram durante a liga")
    differences = {}
    for key in ("opened","goals","recovered","outside_before_shot"):
        diffs = [block[policy][key]-block["ofensivo"][key] for block in blocks.values()]
        if key=="opened" and diffs != panel["differences"]:
            raise ValueError("Divergência no saldo por bloco")
        differences[key] = dict(delta_min=sum(diffs)/(20*len(seeds)),ci95=interval(diffs),
                                positive=sum(d>0 for d in diffs),negative=sum(d<0 for d in diffs),
                                equal=diffs.count(0))
    commit,image,step = manifests.pop()
    return dict(blocks={str(seed):v for seed,v in blocks.items()},splits=splits,
                differences=differences,area_flags=flagged,max_round=max_round,commit=commit,image=image,step=step)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conferir",action="store_true")
    parser.add_argument("--liga",choices=["triangulo"],help="Gerar diagnóstico da liga confirmatória")
    args = parser.parse_args()
    policy = args.liga or "apoio"
    liga = audit(list(completed(policy).values()),policy)
    data = metrics(liga)
    output = OUTPUT
    if args.liga:
        data[policy].update(league_details(liga,policy))
        output = OUTPUT.with_name(f"diagnostico-{policy}.json")
    else:
        for mode in ("ritmo","triangulo"):
            data.update(metrics(pilots(True,mode)))
    if args.conferir:
        if data != json.loads(output.read_text()):
            raise ValueError("Indicadores divergentes")
    else:
        with output.open("x") as file:
            json.dump(data,file,indent=2,allow_nan=False)
    for name,series in data.items():
        print(name,series["games"],dict(series["results"]))


if __name__ == "__main__":
    main()
