"""Simulador tático reduzido 3 × 3 por eventos, em lotes PyTorch."""
from __future__ import annotations

import torch
from torch import Tensor

PASS_SPEED = 4.5
SHOT_SPEED = 6.3
DRAG = 0.6
CONTACT = 0.09 + 0.0215
HALF_GOAL = 0.5 - 0.0215
HORIZON = 20
TRAIN = "referencia"
UNSEEN = ("pressao", "bloco")
EXTRA_STYLES = ("marcacao", "misto")
EVENTS = ("avanco", "passe", "chute", "recepcao", "gol", "perda")


def norm2(v: Tensor) -> Tensor:
    return v.square().sum(dim=-1)


def gather(points: Tensor, ids: Tensor) -> Tensor:
    return points.gather(1, ids[:, None, None].expand(-1, 1, 2)).squeeze(1)


class Arena:
    """Cada decisão resolve um movimento ou voo. Intervalo variável entre decisões."""

    def __init__(self, n: int, device: str, seed: int, layout: str = "treino",
                 progress_bonus: float = 0., difficulty: float = 0., arrival_speed: float = 1.65):
        self.n, self.device = n, device
        self.rng = torch.Generator(device=device).manual_seed(seed)
        self.sign = torch.tensor([1., -1.], device=device)
        self.ids = torch.arange(6, device=device)
        self.xy = torch.tensor([4.5, 3.], device=device)
        self.extent = self.xy - .1
        self.diag = torch.eye(3, device=device) * 1000.
        self.mates = torch.tensor([[1, 2], [0, 2], [0, 1]], device=device)
        self.goal = torch.tensor([4.5, 0.], device=device)
        layouts = {
            "ruptura": [[1.2, -.35], [.8, 2.], [-3.05, -1.2]],
            "inversao": [[.75, 1.82], [.3, -1.2], [-2.3, .35]],
            "flancos07": [[-.65, -1.7], [-.15, 1.3], [-2.6, .2]],
            "centro07": [[.35, .1], [-1.6, -.95], [-2.9, 1.55]],
            "treino": [[-.3, .0], [-1.4, 1.6], [-2.5, -1.3]],
            "alas": [[-.7, 2.2], [-.5, -2.2], [-3.1, 0.]],
            "estreito": [[-.4, .1], [-2.1, .5], [-3.7, -.5]],
            "diagonal": [[.2, 1.65], [-1.8, 0.], [-3.5, -1.65]],
            "transicao": [[1.45, .9], [-.8, -1.65], [-3.4, .3]],
        }
        base = torch.tensor(layouts[layout], device=device)
        self.pos = (base + .65 * (self.rand(n, 2, 3, 2) - .5)) * self.sign[None, :, None, None]
        self.owner = (self.rand(n) * 6).long()
        self.tick = 0
        self.progress_bonus = progress_bonus
        if not 0 <= difficulty <= 1:
            raise ValueError("Dificuldade fora do intervalo [0,1]")
        self.arrival_speed = arrival_speed
        self.difficulty = difficulty
        if difficulty:
            self.drag = DRAG * (1 + difficulty * .25 * (2*self.rand(n)-1))
            self.kick = 1 + difficulty * .08 * (2*self.rand(n)-1)
            self.quality_credit = torch.ones(n, device=device, dtype=torch.bool)
        self.credit = torch.ones(n, device=device, dtype=torch.bool)

    def rand(self, *shape: int) -> Tensor:
        return torch.rand(shape, device=self.device, generator=self.rng)

    def delayed(self, obs: Tensor, previous: Tensor | None) -> Tensor:
        """Uma decisão de atraso para as duas equipes, independente da ação."""
        if not self.difficulty or previous is None:
            return obs
        mask = self.rand(self.n, 1, 1, 1) < .15*self.difficulty
        return torch.where(mask, previous, obs)

    def observe(self) -> tuple[Tensor, Tensor]:
        """Ator local compartilhado, crítico global da equipe que ataca à direita."""
        n = self.n
        ball = gather(self.pos.view(n, 6, 2), self.owner)
        own = (self.owner[:, None] == self.ids).float()
        team = own.view(n, 2, 3).sum(-1, keepdim=True)
        rel = self.pos * self.sign[None, :, None, None]
        rel_ball = ball[:, None, None, :] * self.sign[None, :, None, None] - rel
        relatives = []
        for same in (True, False):
            offsets = (rel if same else -rel.flip(1)).unsqueeze(2) - rel.unsqueeze(3)
            distances = norm2(offsets)
            if same:
                distances = distances + self.diag
            order = distances.argsort(dim=-1, stable=True)[..., :(2 if same else 3)]
            delta = offsets.gather(3, order.unsqueeze(-1).expand(-1, -1, -1, -1, 2))
            relatives.append((delta / (2 * self.xy)).flatten(3))
        actors = torch.cat([rel / self.xy, rel_ball / (2 * self.xy),
                            own.view(n, 2, 3, 1), team.unsqueeze(-1).expand(-1, -1, 3, 1),
                            *relatives], dim=-1)
        clock = torch.full((n, 1), self.tick / HORIZON, device=self.device)
        critic = torch.cat([(self.pos / self.xy).flatten(1), own, clock], dim=-1)
        return actors, critic

    @staticmethod
    def scripted(obs: Tensor, style: str = TRAIN) -> Tensor:
        """Controle sem treino com perfis de pressão e bloco reservados para teste."""
        carrying, attacking = obs[..., 4] > .5, obs[..., 5] > .5
        x, y = obs[..., 0] * 4.5, obs[..., 1] * 3
        closest = (obs[..., 10] * 9).square() + (obs[..., 11] * 6).square()
        if style == TRAIN:
            defense = torch.where(obs[..., 2].abs() < .22, 0, 2)
            support = torch.where(y.abs() < .8, 1, 0)
            shoot = (x > 2.) & (y.abs() < 1.6)
        elif style == "pressao":
            defense, support = torch.zeros_like(x, dtype=torch.long), 2
            shoot = x > 1.25
        elif style == "bloco":
            defense = torch.where(x < -1., 2, 1)
            support = 1
            shoot = (x > 2.45) & (y.abs() < 1.2)
        elif style == "marcacao":
            defense = torch.ones_like(x, dtype=torch.long)
            support = torch.where(y.abs() > 1.5, 2, 0)
            shoot = (x > 1.6) & (y.abs() < 1.75)
        elif style == "misto":
            near = (obs[..., 2] * 9).square() + (obs[..., 3] * 6).square() < 2.25
            defense = torch.where(near, 0, torch.where(x < -2.4, 2, 1))
            support = torch.where(x < 0., 0, 1)
            shoot = x > 2.1
        else:
            raise ValueError(style)
        front = torch.maximum(obs[..., 6], obs[..., 8]) > .05
        carrier = torch.where(shoot, 2, torch.where((closest < .8) & front, 1, 0))
        return torch.where(carrying, carrier, torch.where(attacking, support, defense))

    def step(self, choices: Tensor) -> tuple[Tensor, Tensor]:
        n = self.n
        current = self.owner
        team = current // 3
        attack = (1 - 2 * team).float()
        flat = self.pos.view(n, 6, 2)
        ball = gather(flat, current)
        act = choices.flatten(1).gather(1, current[:, None]).squeeze(1)
        supporting = (self.ids // 3 == team[:, None])[:, :, None]
        action = choices.reshape(n, 6, 1)
        sign = self.sign[:, None].expand(2, 3).reshape(1, 6, 1)
        # Papéis relativos. Aliados avançam, abrem ou cortam para o centro.
        rel = flat * sign
        by = rel[..., 1:2]
        width = torch.where(by >= 0, 1., -1.)
        attack_target = torch.cat([rel[..., :1] + 1.,
                                   torch.where(action == 0, by, torch.where(action == 1, width * 2., 0.))], -1)
        # Defensores pressionam, marcam o vizinho de menor distância ou recuam.
        idx_rival = ((self.ids // 3 == team[:, None]) & (self.ids != current[:, None]))
        cost = norm2(flat[:, None] - flat[:, :, None]) + (~idx_rival[:, None]).float() * 1000.
        rival = flat.gather(1, cost.argmin(-1).unsqueeze(-1).expand(-1, -1, 2))
        shield = torch.cat([torch.full_like(by, -4.),
                            (ball[:, None, 1:2] * sign * .36).clamp(-.4, .4)], dim=-1)
        defense_target = torch.where(action == 0, ball[:, None],
                                     torch.where(action == 1, rival, shield * sign))
        targets = torch.where(supporting, attack_target * sign, defense_target)
        is_owner = (self.ids == current[:, None]).unsqueeze(-1)
        targets = torch.where(is_owner, sign * self.goal, targets)
        delta = targets - flat
        moved = flat + delta * (.55 / norm2(delta).sqrt().clamp_min(.55)).unsqueeze(-1)
        moved = torch.where(is_owner & (action != 0), flat, moved)
        moved = torch.maximum(torch.minimum(moved, self.extent), -self.extent)

        # Destinatário com avanço e folga na chegada. Critérios iguais nas políticas.
        mate_ids = self.mates[current % 3] + 3 * team[:, None]
        receivers = moved.gather(1, mate_ids.unsqueeze(-1).expand(-1, -1, 2))
        opp_ids = self.ids[None, :3] + 3 * (1 - team[:, None])
        opp = moved.gather(1, opp_ids.unsqueeze(-1).expand(-1, -1, 2))
        space = norm2(receivers[:, :, None] - opp[:, None]).amin(2).sqrt()
        score = receivers[..., 0] * attack[:, None] + .55 * space
        target_id = mate_ids.gather(1, score.argmax(1, keepdim=True)).squeeze(1)
        # Desvio estocástico só no chute. Sorteio por ambiente e turno, independente da ação.
        scale = .04 + .115 * (4.5 - ball[:, 0] * attack) + .06 * ball[:, 1].abs()
        jitter = (self.rand(n) + self.rand(n) - 1.) * scale * 2.
        goal = torch.stack([4.522 * attack, jitter], dim=1)
        receiver = gather(moved, target_id)
        aim = torch.where((act == 1)[:, None], receiver, goal)
        segment = aim - ball
        length = norm2(segment).sqrt().clamp_min(.001)
        speed = torch.where(act == 1, PASS_SPEED, SHOT_SPEED)
        if self.difficulty:
            launch = torch.maximum((self.arrival_speed**2 + 2*DRAG*length).sqrt(), length/1.25 + DRAG*1.25/2)
            speed = torch.where(act == 1, launch.clamp_max(PASS_SPEED), speed) * self.kick
            drag = self.drag[:, None]
        else:
            drag = DRAG
        # Interpola a defesa durante a primeira reação, sem antecipar o passo inteiro.
        initial_opp = flat.gather(1, opp_ids.unsqueeze(-1).expand(-1, -1, 2))
        reacting = torch.lerp(initial_opp, opp, .3)
        frac = ((reacting - ball[:, None]) * segment[:, None]).sum(-1) / length.square()[:, None]
        frac = frac.clamp(0., 1.)
        fraction_dist = frac * length[:, None]
        residual = speed.square()[:, None] - 2 * drag * fraction_dist
        travel = (speed[:, None] - residual.clamp_min(0.).sqrt()) / drag
        closest = ball[:, None] + segment[:, None] * frac[..., None]
        clearance = norm2(reacting - closest).sqrt() - CONTACT - .88 * (travel - .12).clamp(0., .75)
        reach, blocker = clearance.min(1)
        blocked = reach < 0
        gap, tackler = norm2(opp - gather(moved, current)[:, None]).min(1)
        tackle = (act == 0) & (gap < .24 ** 2)
        passed = (act == 1) & ~blocked & (speed.square() >= 2 * (self.drag if self.difficulty else DRAG) * length)
        goal_ok = (act == 2) & ~blocked & (jitter.abs() < HALF_GOAL)
        lost = tackle | ((act != 0) & ~passed & ~goal_ok)
        recovery = torch.where(act == 0, tackler,
                               torch.where(blocked, blocker, norm2(opp - aim[:, None]).argmin(1)))
        receiver_side = (1 - team) * 3 + recovery
        new = torch.where(passed, target_id, torch.where(lost | goal_ok, receiver_side, current))
        # Após gol, saída adversária com reposicionamento simétrico na própria metade.
        reset = torch.stack([-.4 - .85 * (self.ids % 3).float(),
                             1.5 * ((self.ids + 1) % 3 - 1).float()], -1) * sign
        reset = torch.where((self.ids == new[:, None]).unsqueeze(-1), 0., reset)
        moved = torch.where(goal_ok[:, None, None], reset, moved)
        # Recompensa conjunta e antissimétrica. Bônus opcional uma vez por posse.
        next_ball = gather(moved, new)
        progress = (next_ball[:, 0] - ball[:, 0]) * attack
        shaping = .035 * progress - .08 * lost.float()
        if self.progress_bonus:
            rewarded = self.credit & passed & (progress >= .8)
            shaping = shaping + self.progress_bonus * rewarded
            self.credit = (self.credit & ~rewarded) | lost | goal_ok
        if self.difficulty:
            # Recompensar uma única criação de chance por posse, sem ciclos de passes.
            distance = 4.5 - next_ball[:, 0]*attack
            open_space = space.gather(1, score.argmax(1, keepdim=True)).squeeze(1)
            quality = ((3.5-distance)/3).clamp(0,1) * (1-next_ball[:,1].abs()/2).clamp(0,1)
            quality = quality * (open_space/.8).clamp(0,1)
            created = self.quality_credit & passed & (progress > 0) & (quality > .15)
            shaping = shaping + .12 * quality * created - .055 * (lost & (act != 2))
            self.quality_credit = (self.quality_credit & ~created) | lost | goal_ok
        reward = attack * torch.where(goal_ok, 1., shaping)
        self.pos, self.owner = moved.view(n, 2, 3, 2), new
        self.tick += 1
        events = torch.stack([act == 0, act == 1, act == 2, passed, goal_ok, lost], -1)
        return reward, events
