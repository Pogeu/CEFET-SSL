"""Comparação sem ajuste dos três conjuntos congelados em amostras pareadas."""
import argparse
from collections import Counter
import json

import torch

from .avaliar import duel, read_actor
from .continuar_ataque import ATTACK, ROOT, SEEDS
from .treinar import save

SOURCES = {"ofensivo":ATTACK, "lento":ROOT/"execucoes/mappo-apoio-20270102T045213047987Z",
           "rapido":ROOT/"execucoes/mappo-ritmo-20270102T045906519992Z"}
FILE = ROOT/"docs/validacao/robustez.json"


def evaluate():
    rows = []
    for seed in SEEDS:
        actors = {k:read_actor(p/f"ator-{seed}.json","cuda") for k,p in SOURCES.items()}
        for noise in (0.,1.):
            for i,layout in enumerate(("alas","estreito")):
                for j,style in enumerate(("marcacao","bloco")):
                    sample = 95000000 + 100*i+j
                    for side in (0,1):
                        for policy,actor in actors.items():
                            stats, diff, _ = duel(actor,side,style,layout,sample,"cuda",
                                                  difficulty=noise,arrival_speed=3.8)
                            if policy=="ofensivo":
                                base = diff
                            rows.append(dict(seed=seed,policy=policy,layout=layout,style=style,
                                             side=side,sample=sample,noise=noise,**stats,
                                             better=int((diff>base).sum()),worse=int((diff<base).sum())))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conferir",action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(8)
    rows = evaluate()
    if args.conferir:
        if rows != json.loads(FILE.read_text()):
            raise ValueError("Avaliação divergente")
    else:
        save(FILE,rows)
    for noise in (0.,1.):
        for policy in SOURCES:
            total = Counter()
            for r in rows:
                if r["policy"] == policy and r["noise"] == noise:
                    total.update({k:r[k] for k in ("matches","goals","conceded","wins","better","worse")})
            print(noise,policy,dict(total))
