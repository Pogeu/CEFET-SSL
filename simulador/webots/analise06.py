"""Analisa as séries de jogo de ambas as equipes, sem modificar os replays."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

from .fisica06 import DT
from .jogo06 import against, summarize
from treinamento.taticas06 import arrival


def passes(row):
    # Um passe termina na primeira posse confirmada, reinício ou fim.
    frames = {f["tick"]: f["ball"] for f in row["frames"]}
    pending = None
    results = []
    for e in row["events"]:
        kind = e["event"]
        if kind in ("out", "restart", "goal", "shoot"):
            pending = None
        if kind == "pass":
            # As primeiras baterias gravaram a origem apenas a cada 80 ms.
            sample = e["tick"] // 10 * 10
            origin = frames[sample]  # mesma resolução temporal nos dois braços
            travel = arrival(math.dist(origin, e["target"]), e["speed"])
            pending = dict(launch=e, flight=travel, result="sem_posse")
            results.append(pending)
        if kind == "possession" and pending:
            launch = pending["launch"]
            if launch["team"] != e["team"]:
                result = "rival"
            elif launch["player"] == e["player"]:
                result = "passador"
            elif launch["receiver"] != e["player"]:
                result = "outro"
            elif (e["tick"] - launch["tick"]) * DT <= pending["flight"] + .5:
                result = "destinatario_rapido"
            else:
                result = "destinatario_tardio"
            pending["result"] = result
            pending = None
    return results


def analyze(directory: Path):
    manifest = json.loads((directory / "manifesto.json").read_text())
    if summarize(directory, manifest) != json.loads((directory/"resumo.json").read_text()):
        raise ValueError("O resumo não coincide com os eventos")
    rows = [json.loads(line) for line in (directory/"jogos.jsonl").read_text().splitlines()]
    scores = {}
    outcomes = Counter()
    cycles = []
    for row in rows:
        case = row["case"]
        team = case["candidate"]
        other = against(team)
        name = case["policies"][team]+"-"+case["policies"][other]
        scope = scores.setdefault(name, Counter())
        goals, against_goals = row["score"][team], row["score"][other]
        scope.update(dict(pro=goals, contra=against_goals))
        scope["vitoria" if goals > against_goals else "empate" if goals==against_goals else "derrota"] += 1
        outcomes.update(x["result"] for x in passes(row))
        cycles.extend(row["us"])
    cycles.sort()
    return dict(cases=len(rows), scores=scores, passes=dict(outcomes),
                cycles=len(cycles), over_8ms=sum(i>8000 for i in cycles),
                p95_us=cycles[math.ceil(.95*len(cycles))-1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", type=Path, nargs="+")
    for directory in parser.parse_args().directories:
        print(directory.name, json.dumps(analyze(directory), ensure_ascii=False))
