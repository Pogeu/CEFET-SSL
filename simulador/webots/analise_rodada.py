"""Compara os seis casos previstos, sem misturar pilotos e exibições."""
import argparse
from collections import Counter
import json
from pathlib import Path

from .temporada import schedule, summarize


def compare(paths):
    totals = {"ofensivo": Counter(), "progressivo": Counter()}
    origins = {policy: Counter() for policy in totals}
    results = {}
    interruptions = Counter()
    reference = None
    for path in paths:
        manifest = json.loads((path / "manifesto.json").read_text())
        case, = manifest["cases"]
        index = case["id"]
        if reference is None:
            reference = schedule(case["seconds"])
        if (case not in reference or index in results or manifest["suite"] != "longa"
                or not manifest["official"]):
            raise ValueError(f"Caso duplicado ou incompatível em {path}")
        row = json.loads((path / "jogos.jsonl").read_text())
        stats = summarize(case, row)
        if stats != json.loads((path / "resumo.json").read_text()):
            raise ValueError(f"Resumo divergente em {path}")
        results[index] = dict(run=path.name, score=stats["score"])
        interruptions.update(stats["restarts"])
        policies = case["policies"]
        if policies["blue"] == policies["yellow"]:
            continue
        for team, policy in policies.items():
            totals[policy].update(stats["counts"][team])
        origin = "saida"
        for event in row["events"]:
            if event["event"] == "goal":
                origins[policies[event["team"]]][origin] += 1
                origin = "saida"
            elif event["event"] in ("infraction", "out"):
                origin = event["reason"]
    if set(results) != set(range(6)):
        raise ValueError("É necessário fornecer os seis casos da rodada")
    minutes = reference[0]["seconds"] * 4 / 60
    for stats in totals.values():
        stats["goals_per_minute"] = stats["goal"] / minutes
    return dict(games=[results[i] for i in range(6)], interruptions=interruptions,
                head_to_head=dict(minutes=minutes, totals=totals, last_restart_before_goal=origins))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("partidas", nargs=6, type=Path)
    print(json.dumps(compare(parser.parse_args().partidas), indent=2))
