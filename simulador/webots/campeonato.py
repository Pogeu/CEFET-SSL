"""Bateria Webots 6×6 com retomada por manifesto e auditoria integral."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random

from .jogo_aberto import panel, report
from .temporada import execute, ROOT

SEEDS = tuple(range(20001, 22501, 100))


def cases(policy):
    return [case for s in SEEDS for case in panel(policy, s, 300)]


def completed(policy):
    found = {}
    for path in (ROOT/"execucoes").glob(f"partida-liga-{policy}-*"):
        if not (path/"resumo.json").exists():
            continue
        manifest = json.loads((path/"manifesto.json").read_text())
        case, = manifest["cases"]
        key = case["seed"],case["id"]
        if key in found or case not in cases(policy) or not (path/"concluido").exists():
            raise ValueError(f"Caso inesperado ou repetido em {path}")
        found[key] = path
    return found


def interval(diffs):
    """IC percentil de 95% com reamostragem de blocos de quatro jogos."""
    rng = random.Random(7391)
    n = len(diffs)
    values = sorted(sum(rng.choices(diffs,k=n))/(20*n) for _ in range(10000))
    return [values[249],values[9749]]


def audit(paths, policy):
    data = report(paths)
    if len(paths) != 100 or sorted((g["case"]["seed"], g["case"]["id"], g["case"]["seconds"])
            for g in data["games"]) != [(s,i,300) for s in SEEDS for i in range(4)]:
        raise ValueError("Painel incompleto")
    by_seed = defaultdict(Counter)
    for g in data["games"]:
        c = g["case"]
        for goal in g["goals"]:
            by_seed[c["seed"]][c["policies"][goal["team"]]] += int(goal["aberto"])
    diffs = [by_seed[s][policy] - by_seed[s]["ofensivo"] for s in SEEDS]
    data.update(complete=True, delta_min=sum(diffs)/500, ci95=interval(diffs), differences=diffs)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--politica", choices=["apoio","aprendido"],default="apoio")
    parser.add_argument("--processos", type=int, default=8)
    parser.add_argument("--conferir", action="store_true")
    args = parser.parse_args()
    policy = args.politica
    found = completed(policy)
    todo = [c for c in cases(policy) if (c["seed"],c["id"]) not in found]
    if not args.conferir:
        with ThreadPoolExecutor(max_workers=args.processos) as pool:
            list(pool.map(execute, todo, ["liga-"+policy]*len(todo)))
    paths = list(completed(policy).values())
    data = audit(paths, policy)
    out = ROOT/f"docs/validacao/liga-{policy}.json"
    if args.conferir:
        if json.loads(out.read_text()) != data:
            raise ValueError("Painel divergente")
    else:
        with out.open("x") as file:
            json.dump(data, file, indent=2)
    print(data["groups"],data["ci95"])


if __name__ == "__main__":
    main()
