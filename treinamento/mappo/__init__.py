"""Dica de alto nível ao portador. Inferência pura, sem dependência de PyTorch."""
from __future__ import annotations

from functools import lru_cache
import json
import math
from pathlib import Path

from treinamento.planejador_tatico import World

ACTIONS = ("advance", "pass", "shoot")
INPUTS = 16
WEIGHTS = Path(__file__).with_name("politica.json")
PROGRESSIVE = Path(__file__).with_name("politica_progressao.json")


def features(world: World) -> list[float]:
    """Posição do portador, posse e vizinhos mais próximos no sentido do ataque."""
    x, y = world.carrier.position
    sign = world.attack
    # No simulador vetorizado, a referência de bola é o centro de quem a controla.
    values = [sign * x / 4.5, sign * y / 3, 0., 0., 1., 1.]
    for players, count in ((world.teammates, 2), (world.opponents, 3)):
        nearest = sorted(players, key=lambda p: math.dist(p.position, (x, y)))[:count]
        for p in nearest:
            values.extend((sign * (p.position[0] - x) / 9, sign * (p.position[1] - y) / 6))
        values.extend([0.] * (2 * (count - len(nearest))))
    return values


@lru_cache(maxsize=2)
def load_actor(path: Path = WEIGHTS) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["format"] != "cefet-mappo-v1" or data["actions"] != list(ACTIONS):
        raise ValueError("Formato de política MAPPO incompatível")
    return data


def logits(values: list[float], actor: dict) -> list[float]:
    if len(values) != INPUTS:
        raise ValueError("Dimensão da observação inválida")
    for index, layer in enumerate(actor["layers"]):
        values = [bias + sum(w * x for w, x in zip(row, values, strict=True))
                  for row, bias in zip(layer["weight"], layer["bias"], strict=True)]
        if index + 1 < len(actor["layers"]):
            values = [math.tanh(v) for v in values]
    if len(values) != len(ACTIONS) or not all(map(math.isfinite, values)):
        raise ValueError("Saída MAPPO inválida")
    return values


def hint(world: World) -> str:
    """A estratégia receptora ainda precisa vetar as ações inviáveis."""
    scores = logits(features(world), load_actor())
    return ACTIONS[max(range(len(scores)), key=scores.__getitem__)]


def hint_progressive(world: World) -> str:
    """Variante bonificada por recepção progressiva, mantida em arquivo separado."""
    scores = logits(features(world), load_actor(PROGRESSIVE))
    return ACTIONS[max(range(len(scores)), key=scores.__getitem__)]
