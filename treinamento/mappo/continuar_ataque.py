"""Continua as três políticas progressivas V0.6 e avalia os dois conjuntos congelados."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import json

import torch

from simulador.proveniencia import revision
from .avaliar import duel, read_actor
from .treinar import HORIZON, ROOT, export, save, train

INITIAL = ROOT / "execucoes/mappo-20270101T170608362186Z"
ATTACK = ROOT / "execucoes/mappo07-20270101T222759976605Z"
SEEDS = (601,602,603)
BATCH = 4096
UPDATES = 200


def evaluate(path):
    manifest = json.loads((path/"manifesto.json").read_text())
    transition = manifest.get("assisted_bonus", 0) > 0
    curriculum = manifest.get("curriculum",False)
    source = ATTACK if transition else INITIAL
    layouts = ("ruptura","inversao") if transition else ("flancos07","centro07")
    styles = ("pressao","misto") if transition else ("bloco","misto")
    versions = ("ofensivo","coletivo") if transition else ("v06","v07")
    if curriculum:
        versions = ("ofensivo","aprendido")
    result, replays = [], []
    for seed in SEEDS:
        actors = [read_actor(p / f"ator-{seed}.json", "cuda") for p in (source, path)]
        for i, layout in enumerate(layouts):
            for j, style in enumerate(styles):
                for side in (0,1):
                    sample = (94000000 if curriculum else 93000000 if transition else 92000000) + i*100+j
                    details = dict(seed=seed, layout=layout, style=style, side=side, sample=sample)
                    previous = None
                    for version, actor in zip(versions, actors):
                        stats, diff, frames = duel(actor,side,style,layout,sample,"cuda",replay=seed==601)
                        if previous is not None:
                            stats["better"] = int((diff > previous).sum())
                            stats["worse"] = int((diff < previous).sum())
                        previous = diff
                        result.append(dict(**details, version=version, **stats))
                        if frames:
                            replays.append(dict(**details, version=version, frames=frames))
    return {"avaliacao":result,"amostras":replays}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conferir", type=Path)
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--ritmo", action="store_true", help="Repetir currículo com passe rápido")
    suite.add_argument("--apoio", action="store_true", help="Currículo com atrito, atraso e rivais congelados")
    suite.add_argument("--coletivo", action="store_true", help="Continuar o ataque com bônus por gol assistido")
    args = parser.parse_args()
    if not torch.cuda.is_available():
        parser.error("Treino de ataque requer CUDA")
    torch.set_num_threads(8)
    if args.conferir:
        for key, data in evaluate(args.conferir).items():
            if data != json.loads((args.conferir / f"{key}.json").read_text()):
                raise ValueError(f"Resultados divergentes em {key}")
        print("Painel e replays conferidos")
        return
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    source = ATTACK if args.coletivo else INITIAL
    layouts = ("treino","diagonal","transicao") if args.coletivo else ("treino",)
    offset = 2000 if args.coletivo else 1000
    bonus = .65 if args.coletivo else 0.
    label = "coletivo" if args.coletivo else "ataque"
    curriculum = args.apoio or args.ritmo
    arrival_speed = 3.8 if args.ritmo else 1.65
    if curriculum:
        source, layouts = ATTACK, ("treino","diagonal","transicao")
        offset, bonus, label = 3000, .10, ("ritmo" if args.ritmo else "apoio")
    progress = .035 if curriculum else .10
    path = ROOT/"execucoes"/f"mappo-{label}-{stamp}"
    path.mkdir()
    print(path.relative_to(ROOT),flush=True)
    save(path/"manifesto.json",dict(git=revision(), source=str(source.relative_to(ROOT)), seeds=SEEDS,
         stream_offset=offset, batch=BATCH, updates=UPDATES, horizon=HORIZON,
         layouts=layouts, assisted_bonus=bonus,
         curriculum=curriculum, arrival_speed=arrival_speed, rivals=["ataque","coletivo"] if curriculum else [],
         progress_bonus=progress, goal_weight=1.5, torch=torch.__version__,
         gpu=torch.cuda.get_device_name(), cuda=torch.version.cuda))
    for seed in SEEDS:
        rivals = [read_actor(src/f"ator-{seed}.json","cuda") for src in (
            ATTACK, ROOT/"execucoes/mappo-coletivo-20270102T035520699613Z")] if curriculum else []
        actor, history = train(seed+offset,"cuda",BATCH,UPDATES,progress,curriculum=curriculum, arrival_speed=arrival_speed,
                               rivals=rivals,layouts=layouts,assisted_bonus=bonus,
                               initial=read_actor(source/f"ator-{seed}.json","cuda"), goal_weight=1.5)
        save(path/f"treino-{seed}.json",dict(history=history))
        model = export(actor,seed,BATCH*UPDATES*HORIZON)
        save(path/f"ator-{seed}.json",model)
    for key,data in evaluate(path).items():
        save(path/f"{key}.json",data)


if __name__ == "__main__":
    main()
