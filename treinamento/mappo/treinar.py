"""MAPPO com ator compartilhado e crítico central. Execute a partir da raiz do projeto."""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform
import random
import statistics
from time import perf_counter

import torch
from torch import nn

from simulador.proveniencia import revision
from . import ACTIONS, INPUTS
from .arena import Arena, HORIZON, TRAIN

ROOT = Path(__file__).resolve().parents[2]
GAMMA = .98
LAMBDA = .95
CLIP = .2
EPOCHS = 3
PER_BATCH = 16384
LR = .001
ENTROPY = .015
LAG = 10


def network(inputs: int, outputs: int) -> nn.Sequential:
    return nn.Sequential(nn.Linear(inputs, 32), nn.Tanh(), nn.Linear(32, 32), nn.Tanh(), nn.Linear(32, outputs))


def export(actor: nn.Module, seed: int, steps: int) -> dict:
    return dict(format="cefet-mappo-v1", actions=ACTIONS, seed=seed, steps=steps,
                layers=[dict(weight=m.weight.tolist(), bias=m.bias.tolist())
                        for m in actor if isinstance(m, nn.Linear)])


def save(path: Path, obj: dict) -> None:
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def sample(logits: torch.Tensor) -> torch.Tensor:
    # Amostragem categórica pelo máximo após somar ruído de Gumbel.
    return (logits - torch.empty_like(logits).exponential_().log()).argmax(-1)


@torch.no_grad()
def rollout(actor, critic, opponent, n, device, seed, progress_bonus, style=TRAIN,
            goal_weight=1., layout="treino", assisted_bonus=0., difficulty=0., arrival_speed=1.65):
    env = Arena(n, device, seed, layout=layout, progress_bonus=progress_bonus,
                difficulty=difficulty, arrival_speed=arrival_speed)
    previous = None
    combined = torch.zeros(n, device=device, dtype=torch.bool)
    local_list, global_list, actions, logp, rewards, scores = [], [], [], [], [], []
    for _ in range(HORIZON):
        obs, state = env.observe()
        if difficulty and previous is not None:
            # Uma observação atrasada para ambas as equipes. O crítico vê o estado corrente.
            delayed = env.rand(n, 1, 1, 1) < .15*difficulty
            previous, obs = obs, torch.where(delayed, previous, obs)
        else:
            previous = obs
        local = obs[:, 0]
        logits = actor(local)
        act = sample(logits)
        other = sample(opponent(obs[:, 1])) if opponent is not None else env.scripted(obs[:, 1], style)
        side = 1 - 2 * (env.owner // 3)
        reward, events = env.step(torch.stack((act, other), dim=1))
        scores.append(events[:, 4] * side)
        local_list.append(local)
        global_list.append(state)
        actions.append(act)
        logp.append(logits.log_softmax(-1).gather(-1, act.unsqueeze(-1)).squeeze(-1))
        weight = goal_weight - 1.
        if assisted_bonus:
            weight = weight + assisted_bonus * combined
            combined = (combined | events[:, 3]) & ~(events[:, 4] | events[:, 5])
        rewards.append(reward + weight * scores[-1])
    states = torch.stack(global_list)
    values = critic(states).squeeze(-1)
    # O fim do horizonte é terminal na definição do jogo de 20 decisões.
    next_value = torch.zeros_like(values[0])
    gae = torch.zeros_like(next_value)
    advantages = torch.empty_like(values)
    for i in reversed(range(HORIZON)):
        delta = rewards[i] + GAMMA * next_value - values[i]
        gae = delta + GAMMA * LAMBDA * gae
        advantages[i] = gae
        next_value = values[i]
    returns = advantages + values
    normed = (advantages - advantages.mean()) / (advantages.std() + 1e-6)
    batch = [torch.stack(local_list), states, torch.stack(actions), torch.stack(logp), normed, returns]
    stats = torch.stack((torch.stack(scores).float().sum(0).mean(), torch.stack(rewards).sum(0).mean()))
    return [v.flatten(0, 1) for v in batch], stats


def optimize(actor, critic, optimizer, batch):
    n = len(batch[0])
    diagnostics = []
    for _ in range(EPOCHS):
        order = torch.randperm(n, device=batch[0].device)
        for idx in order.split(PER_BATCH):
            obs, state, acts, old, adv, target = [v.index_select(0, idx) for v in batch]
            log_probs = actor(obs).log_softmax(-1)
            new = log_probs.gather(-1, acts.unsqueeze(-1)).squeeze(-1)
            ratio = (new - old).exp()
            bound = ratio.clamp(1 - CLIP, 1 + CLIP)
            policy_loss = -torch.minimum(ratio * adv[:, None], bound * adv[:, None]).mean()
            entropy = -(log_probs.exp() * log_probs).sum(-1).mean()
            value_loss = (target - critic(state).squeeze(-1)).square().mean()
            loss = policy_loss + .5 * value_loss - ENTROPY * entropy
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_([*actor.parameters(), *critic.parameters()], .5)
            optimizer.step()
            diagnostics.append(torch.stack([policy_loss, value_loss, entropy]).detach())
    return torch.stack(diagnostics).mean(0)


def sync(device: str) -> None:
    if device == "cuda":
        torch.cuda.synchronize()


def train(seed: int, device: str, n: int, updates: int, progress_bonus: float = 0.,
          *, initial=None, goal_weight=1., layouts=("treino",), assisted_bonus=0., curriculum=False, rivals=(),
          arrival_speed=1.65) -> tuple[nn.Module, list[dict]]:
    torch.manual_seed(seed)
    choose = random.Random(seed)
    actor = network(INPUTS, len(ACTIONS)).to(device) if initial is None else initial.train().requires_grad_(True)
    critic = network(19, 1).to(device)
    optimizer = torch.optim.Adam([*actor.parameters(), *critic.parameters()], lr=LR)
    archive = {-(i+1): rival.eval().requires_grad_(False) for i,rival in enumerate(rivals)}
    history = []
    for update in range(1, updates + 1):
        if (update - 1) % LAG == 0 and update > 1:
            archive[update - 1] = copy.deepcopy(actor).eval().requires_grad_(False)
        # Currículo inicial só contra referência. Depois mistura com o próprio histórico.
        generation = choose.choice(list(archive)) if archive and update % 4 else None
        style = "bloco" if initial is not None and update % 8 == 0 else TRAIN
        stage = min(3,1 + 3*(update-1)//updates) if curriculum else 0
        if stage == 1:
            generation = None
        available = layouts[:stage] if stage else layouts
        layout = available[(update-1) % len(available)]
        sync(device)
        start = perf_counter()
        batch, metrics = rollout(actor, critic, archive.get(generation), n, device,
                                 seed * 10000 + update, progress_bonus, style, goal_weight,
                                 layout, assisted_bonus, stage/3, arrival_speed)
        losses = optimize(actor, critic, optimizer, batch)
        sync(device)
        elapsed = perf_counter() - start
        saldo, reward, policy_loss, value_loss, entropy = torch.cat([metrics, losses]).tolist()
        if not all(map(math.isfinite, [saldo, reward, policy_loss, value_loss, entropy])):
            raise ArithmeticError("Treino MAPPO com valores não finitos")
        history.append(dict(update=update, scenario=style if not generation else f"snapshot-{generation}",
                            seconds=elapsed, goal_diff=saldo, reward=reward, policy_loss=policy_loss,
                            value_loss=value_loss, entropy=entropy))
        if curriculum:
            history[-1].update(layout=layout, stage=stage)
        if update % 20 == 0:
            print(f"seed {seed} atualização {update} saldo {saldo:+.3f} entropia {entropy:.3f}", flush=True)
    return actor, history


def benchmark(n: int) -> dict:
    timings = {}
    for device, threads in (("cpu", 1), ("cpu", 8), ("cuda", 8)):
        torch.set_num_threads(threads)
        _, records = train(123, device, n, 4)
        samples = [r["seconds"] for r in records[1:]]
        key = f"cpu-{threads}" if device == "cpu" else "cuda"
        timings[key] = dict(seconds=samples, steps_per_second=HORIZON * n / statistics.median(samples))
        print(key, timings[key], flush=True)
    return timings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--updates", type=int, default=100)
    parser.add_argument("--seeds", type=int, nargs="+", default=[601, 602, 603])
    parser.add_argument("--medir", action="store_true")
    parser.add_argument("--bonus-progressao", type=float, default=0.)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args()
    if args.updates <= 0 or args.batch <= 0 or len(set(args.seeds)) != len(args.seeds):
        parser.error("Use parâmetros positivos e sementes distintas")
    if not 0 <= args.bonus_progressao <= 1 or (args.medir and args.bonus_progressao):
        parser.error("Bônus de 0 a 1 apenas no treino")
    if (args.medir or args.device == "cuda") and not torch.cuda.is_available():
        parser.error("CUDA indisponível")
    prefix = "mappo-medicao" if args.medir else "mappo"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT / "execucoes" / f"{prefix}-{stamp}"
    path.mkdir(parents=True)
    print(path.relative_to(ROOT), flush=True)
    torch.set_num_threads(8)
    save(path / "manifesto.json", dict(git=revision(), args=vars(args), python=platform.python_version(), torch=torch.__version__,
                                     cuda=torch.version.cuda, gpu=torch.cuda.get_device_name() if torch.cuda.is_available() else None,
                                     horizon=HORIZON, gamma=GAMMA, lam=LAMBDA, clip=CLIP, lr=LR, entropy=ENTROPY,
                                     epochs=EPOCHS, minibatch=PER_BATCH, lag=LAG))
    if args.medir:
        save(path / "custo.json", benchmark(args.batch))
        return
    for seed in args.seeds:
        actor, history = train(seed, args.device, args.batch, args.updates, args.bonus_progressao)
        save(path / f"treino-{seed}.json", dict(history=history))
        save(path / f"ator-{seed}.json", export(actor, seed, args.updates * args.batch * HORIZON))


if __name__ == "__main__":
    main()
