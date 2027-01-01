"""Confere o experimento registrado e as ações do portador nos replays sem PyTorch."""
from __future__ import annotations

import json
from pathlib import Path

from treinamento.planejador_tatico import Robot, World
from . import ACTIONS, PROGRESSIVE, WEIGHTS, hint, hint_progressive

DATA = Path(__file__).resolve().parents[2] / "execucoes"
ORIGINAL = DATA / "mappo-20270101T170411555067Z"
VARIANTE = DATA / "mappo-20270101T170608362186Z"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_frames(frames, side, actor):
    require([f["t"] for f in frames] == list(range(21)), "Replay incompleto")
    count = 0
    for frame in frames[:-1]:
        team, idx = divmod(frame["owner"], 3)
        if team != side:
            continue
        robots = [[Robot(i, tuple(xy)) for i, xy in enumerate(row)] for row in frame["robots"]]
        carrier = robots[team][idx]
        world = World(carrier, carrier.position, (0., 0.), tuple(r for r in robots[team] if r != carrier),
                      tuple(robots[1 - team]), 1 - 2 * team)
        require(actor(world) == ACTIONS[frame["actions"][team][idx]], "Ação do portador divergente")
        count += 1
    return count


def check(directory, extra):
    params = read(directory / "manifesto.json")["args"]
    suffix = "-extra" if extra else ""
    base = directory == ORIGINAL
    data = read(directory / f"duelos{suffix}.json")
    require(params["seeds"] == [601, 602, 603], "Sementes inesperadas")
    require((directory / "ator-601.json").read_bytes() == (WEIGHTS if base else PROGRESSIVE).read_bytes(),
            "Pesos de inferência divergentes do primeiro ator")
    def key(case):
        return case["layout"], case["opponent"], case["side"], case["scenario_seed"]
    reference = {key(case): case for case in data["baseline"]}
    require(len(reference) == len(data["baseline"]) == 8, "Painel de referência incompleto")
    for r in data["baseline"] + data["mappo"]:
        require(r["wins"] + r["defeats"] + r["draws"] == r["matches"] == 1024, "Contagem de jogos inválida")
        require(0 <= r["received"] <= r["passes"] and 0 <= r["goals"] <= r["shots"], "Contadores inválidos")
    require(len(data["mappo"]) == 24, "Quantidade inesperada de blocos de teste")
    rows = []
    for seed in params["seeds"]:
        history = read(directory / f"treino-{seed}.json")["history"]
        require([r["update"] for r in history] == list(range(1, 161)), "Treino incompleto")
        cases = [c for c in data["mappo"] if c["seed"] == seed]
        require({key(case) for case in cases} == set(reference), "Blocos incomparáveis")
        for c in cases:
            ref = reference[key(c)]
            require(c["delta_total"] == c["goals"] - c["conceded"] - ref["goals"] + ref["conceded"],
                    "Ganho de saldo inconsistente")
            require(c["better"] + c["worse"] + c["equal"] == c["matches"], "Pareamento inválido")
        summary = {k: sum(r[k] for r in cases) for k in ("goals", "conceded", "passes", "received", "delta_total")}
        rows.append(dict(seed=seed, **summary))
    replays = read(directory / f"replays{suffix}.json")["samples"]
    require(len(replays) == 8 and {key(s) for s in replays} == set(reference), "Amostra incompleta")
    count = sum(check_frames(s["frames"], s["side"], hint if base else hint_progressive) for s in replays)
    return reference, rows, count


if __name__ == "__main__":
    count, comparison = 0, []
    for directory, extra in ((ORIGINAL, False), (ORIGINAL, True), (VARIANTE, True)):
        reference, rows, verified = check(directory, extra)
        if extra:
            comparison.append(reference)
        count += verified
        print(directory.name, "painel", 2 if extra else 1, rows)
    require(comparison[0] == comparison[1], "Referências distintas na extensão")
    print(f"{count} ações do portador conferidas nos 24 replays amostrais.")
