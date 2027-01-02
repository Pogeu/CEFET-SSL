"""Comparação pareada de políticas congeladas, sem ajuste aos casos reservados."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile

import torch

from . import ACTIONS, INPUTS
from .arena import Arena, EXTRA_STYLES, HORIZON, UNSEEN
from .treinar import network, save

LAYOUTS = ("alas", "estreito")
EPISODES = 1024


def read_actor(path: Path, device: str):
    data = json.loads(path.read_text())
    if data["actions"] != list(ACTIONS) or data["format"] != "cefet-mappo-v1":
        raise ValueError("Formato de ator incompatível")
    actor = network(INPUTS, len(ACTIONS))
    for idx, saved in zip((0, 2, 4), data["layers"], strict=True):
        actor[idx].load_state_dict({k: torch.tensor(v) for k, v in saved.items()})
    return actor.eval().to(device)


@torch.no_grad()
def duel(actor, side, style, layout, seed, device, episodes=EPISODES, replay=False,
         difficulty=0., arrival_speed=1.65):
    env = Arena(episodes, device, seed, layout, difficulty=difficulty, arrival_speed=arrival_speed)
    previous = None
    goals, conceded, decisions, receptions, losses = [], [], [], [], []
    frames = []

    def snapshot():
        return dict(t=env.tick, robots=env.pos[0].tolist(), owner=env.owner[0].item())

    for _ in range(HORIZON):
        obs, _ = env.observe()
        previous, obs = obs, env.delayed(obs,previous)
        our = (env.scripted(obs[:, side]) if actor is None else actor(obs[:, side]).argmax(-1))
        rival = env.scripted(obs[:, 1 - side], style)
        choices = torch.stack((our, rival) if side == 0 else (rival, our), 1)
        attack = (env.owner // 3 == side)
        if replay:
            frame = dict(**snapshot(), actions=choices[0].tolist())
        _, events = env.step(choices)
        if replay:
            frames.append(dict(frame, reception=events[0, 3].item(), goal=events[0, 4].item()))
        goals.append(attack & events[:, 4])
        conceded.append(~attack & events[:, 4])
        decisions.append(attack[:, None] & events[:, :3])
        receptions.append(attack & events[:, 3])
        losses.append(attack & events[:, 5])
    if replay:
        frames.append(snapshot())

    def count(records):
        return torch.stack(records).sum(0)

    gf, ga = count(goals), count(conceded)
    moves = count(decisions).sum(0)
    stats = dict(matches=episodes, goals=gf.sum().item(), conceded=ga.sum().item(),
                 wins=(gf > ga).sum().item(), draws=(gf == ga).sum().item(), defeats=(gf < ga).sum().item(),
                 advances=moves[0].item(), passes=moves[1].item(), shots=moves[2].item(),
                 received=count(receptions).sum().item(), lost=count(losses).sum().item())
    return stats, (gf - ga).cpu(), frames


def evaluate(directory: Path, device: str, extra: bool = False, output: Path | None = None):
    args = json.loads((directory / "manifesto.json").read_text())["args"]
    actors = {s: read_actor(directory / f"ator-{s}.json", device) for s in args["seeds"]}
    baseline, results, replays = [], [], []
    layouts = ("diagonal", "transicao") if extra else LAYOUTS
    styles = EXTRA_STYLES if extra else UNSEEN
    for i, layout in enumerate(layouts):
        for j, style in enumerate(styles):
            env_seed = (91000000 if extra else 90000000) + i * 100 + j
            for side in range(2):
                config = dict(layout=layout, opponent=style, side=side, scenario_seed=env_seed)
                stats, base_diff, _ = duel(None, side, style, layout, env_seed, device)
                baseline.append(dict(**config, **stats))
                for seed, actor in actors.items():
                    info, delta, frames = duel(actor, side, style, layout, env_seed, device,
                                               replay=seed == args["seeds"][0])
                    paired = delta - base_diff
                    results.append(dict(seed=seed, **config, **info, delta_total=paired.sum().item(),
                                        better=(paired > 0).sum().item(), worse=(paired < 0).sum().item(),
                                        equal=(paired == 0).sum().item()))
                    if frames:
                        replays.append(dict(seed=seed, **config, episode=0, frames=frames))
    suffix = "-extra" if extra else ""
    output = output or directory
    save(output / f"duelos{suffix}.json", dict(device=device, baseline=baseline, mappo=results))
    save(output / f"replays{suffix}.json", dict(format="cefet-mappo-replay-v1", actions=ACTIONS, samples=replays))
    for seed in actors:
        rows = [r for r in results if r["seed"] == seed]
        print(seed, {k: sum(r[k] for r in rows) for k in
                     ("matches", "goals", "conceded", "wins", "draws", "defeats", "passes", "received", "shots", "delta_total")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cuda")
    parser.add_argument("--extra", action="store_true", help="segundo painel, reservado à extensão")
    parser.add_argument("--conferir", action="store_true", help="recalcular em pasta temporária e comparar os dois arquivos")
    args = parser.parse_args()
    torch.set_num_threads(8)
    if args.conferir:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            evaluate(args.pasta, args.device, args.extra, output)
            for path in output.glob("*.json"):
                if path.read_bytes() != (args.pasta / path.name).read_bytes():
                    raise ValueError(f"Resultado divergente em {path.name}")
            print("Métricas e replays idênticos aos originais")
    else:
        evaluate(args.pasta, args.device, args.extra)
