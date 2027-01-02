"""Reconstrói indicadores de cada confronto usando os replays locais auditados."""
import argparse
from collections import Counter
import json
from statistics import median

from .analise import ROOT, breakdown
from .campeonato import pilots, completed, audit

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conferir",action="store_true")
    args = parser.parse_args()
    liga = audit(list(completed("apoio").values()),"apoio")
    data = metrics(liga)
    for mode in ("ritmo","triangulo"):
        data.update(metrics(pilots(True,mode)))
    if args.conferir:
        if data != json.loads(OUTPUT.read_text()):
            raise ValueError("Indicadores divergentes")
    else:
        with OUTPUT.open("x") as output:
            json.dump(data,output,indent=2,allow_nan=False)
    for name,series in data.items():
        print(name,series["games"],dict(series["results"]))


if __name__ == "__main__":
    main()
