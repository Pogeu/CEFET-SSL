"""Arbitragem local de um subconjunto SSL. Independente das decisões das equipes."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .fisica06 import BALL, ROBOT, boundary, clamp


@dataclass(frozen=True)
class Ruling:
    reason: str
    team: str  # equipe com direito à reposição
    spot: tuple[float,float]
    scorer: str | None = None


def opposite(team):
    return "yellow" if team == "blue" else "blue"


def free_spot(p):
    x, y = p
    # Não colocar o cobrador na área protegida.
    if abs(y) < 1.22:
        x = clamp(x, -3.22, 3.22)
    return clamp(x,-4.3,4.3), clamp(y,-2.8,2.8)


class AutoRef:
    def __init__(self, team, ball, tick):
        self.last = team
        self.first = None
        self.separated = False
        self.origins = {}
        self.anchor = ball
        self.since = tick

    def observe(self, tick, before, after, contacts, positions):
        """Recebe uma observação por passo. Não conhece a política nem o dono declarado."""
        for key in list(self.origins):
            # A colisão discreta pode oscilar. Só separação visível encerra o drible.
            if key not in contacts and math.dist(positions[key],after)>BALL+ROBOT+.025:
                del self.origins[key]
                if key == self.first:
                    self.separated = True
        if len(contacts)==1:
            key = next(iter(contacts))
            self.last = key[0]
            if self.first is None:
                self.first = key
            elif key != self.first:
                self.first = False
            elif self.separated:
                return Ruling("toque_duplo", opposite(self.last), free_spot(after))
            origin = self.origins.setdefault(key, before)
            if math.dist(origin,after) > 1.:
                return Ruling("drible_longo",opposite(self.last),free_spot(after))
        elif contacts:
            self.first = False
            self.origins.clear()
        line = boundary(before,after)
        if line in ("blue","yellow"):
            return Ruling("gol",opposite(line),(0.,0.),line)
        if line == "out":
            x,y = after
            if abs(y) >= 3 + BALL:
                return Ruling("lateral",opposite(self.last),free_spot((x,math.copysign(2.8,y))))
            defending = "yellow" if x>0 else "blue"
            corner = defending == self.last
            spot = math.copysign(4.3 if corner else 3.5,x),math.copysign(2.8,y)
            return Ruling("escanteio" if corner else "tiro_meta", opposite(self.last), spot)
        if math.dist(self.anchor,after) > .05:
            self.anchor, self.since = after,tick
        if tick - self.since >= 625:
            # Não transformar bola presa na área em chute livre à queima-roupa.
            x, y = after
            if abs(x) >= 3.5 and abs(y) <= 1.:
                team = "yellow" if x > 0 else "blue"
                spot = math.copysign(3.5, x), math.copysign(2.8, y)
                return Ruling("parada_area", team, spot)
            return Ruling("bola_parada",opposite(self.last),free_spot(after))
        return None
