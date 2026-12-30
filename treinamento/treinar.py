#!/usr/bin/env python3
"""Treina um seletor tático tabular e exporta política consumida pelo simulador web."""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path


ACTIONS = ("intercept", "align", "advance", "pass", "shoot", "protect")
DT = 0.1
MAX_STEPS = 90
ALPHA = 0.16
GAMMA = 0.96
HEURISTIC_PRIOR = 1.25
GOAL_REWARD = 40.0
EVALUATION_EPISODES = 500


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def angle_to(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.atan2(b[1] - a[1], b[0] - a[0])


def angle_error(a: float, b: float) -> float:
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def state_key(
    has_ball: bool,
    robot: tuple[float, float],
    heading: float,
    ball: tuple[float, float],
    defender: tuple[float, float],
    attack: int = 1,
) -> str:
    d = distance(robot, ball)
    db = 0 if d < 0.18 else 1 if d < 0.7 else 2
    progress = ball[0] * attack
    xb = 0 if progress < -1.0 else 1 if progress < 1.7 else 2
    pressure = int(distance(robot, defender) < 0.7)
    target = (4.5 * attack, 0.0) if has_ball else ball
    error = angle_error(heading, angle_to(robot, target))
    ab = 0 if error < 0.25 else 1 if error < 0.7 else 2
    return f"h{int(has_ball)}-d{db}-x{xb}-p{pressure}-a{ab}"


class Episode:
    """2D synthetic drill: one attacker, one moving defender, ball and goal."""

    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.reset()

    def reset(self) -> str:
        self.ball = (self.rng.uniform(-3.0, 2.8), self.rng.uniform(-2.0, 2.0))
        self.robot = (self.rng.uniform(-4.0, self.ball[0] - 0.1), self.rng.uniform(-2.5, 2.5))
        self.heading = self.rng.uniform(-math.pi, math.pi)
        self.defender = (
            min(4.0, self.ball[0] + self.rng.uniform(0.15, 1.4)),
            max(-2.8, min(2.8, self.ball[1] + self.rng.uniform(-0.8, 0.8))),
        )
        self.has_ball = False
        self.steps = 0
        self.total_reward = 0.0
        self.goal = False
        return self.state()

    def state(self) -> str:
        return state_key(self.has_ball, self.robot, self.heading, self.ball, self.defender)

    def move_toward(self, target: tuple[float, float], speed: float) -> None:
        d = distance(self.robot, target)
        if d <= 1e-9:
            return
        self.heading = angle_to(self.robot, target)
        amount = min(d, speed * DT)
        ratio = amount / d
        self.robot = (
            self.robot[0] + (target[0] - self.robot[0]) * ratio,
            self.robot[1] + (target[1] - self.robot[1]) * ratio,
        )

    def step(self, action: str) -> tuple[str, float, bool]:
        self.steps += 1
        reward = -0.025
        ball_before = self.ball
        pressure = distance(self.robot, self.defender) < 0.7

        if not self.has_ball:
            if action == "intercept":
                old_distance = distance(self.robot, self.ball)
                self.move_toward(self.ball, 2.5)
                new_distance = distance(self.robot, self.ball)
                reward += min(0.24, max(0.0, old_distance - new_distance) * 0.18)
            elif action == "align":
                self.heading += max(-0.24, min(0.24, angle_to(self.robot, self.ball) - self.heading))
                self.move_toward(self.ball, 0.7)
            else:
                reward -= 0.08

            if distance(self.robot, self.ball) <= 0.18 and angle_error(self.heading, angle_to(self.robot, self.ball)) <= 0.75:
                self.has_ball = True
                self.ball = self.robot
                reward += 1.2
        else:
            if action == "advance":
                new_x = min(4.42, self.ball[0] + 0.18)
                new_y = self.ball[1] * 0.86
                self.ball = (new_x, new_y)
                self.robot = (new_x - 0.14, new_y)
                self.heading = 0.0
                reward += 0.18 + max(0.0, new_x - ball_before[0]) * 0.45
            elif action == "pass":
                new_x = min(4.1, self.ball[0] + max(0.65, (4.2 - self.ball[0]) * 0.28))
                new_y = self.ball[1] * 0.35
                risk = distance(self.defender, self.ball) < 0.38
                if risk and self.rng.random() < 0.68:
                    self.has_ball = False
                    reward -= 1.3
                else:
                    self.ball = (new_x, new_y)
                    self.robot = (new_x - 0.14, new_y)
                    reward += 0.42 + max(0.0, new_x - ball_before[0]) * 0.35
            elif action == "shoot":
                clear = self.ball[0] >= 1.8 and abs(self.ball[1]) < 1.05 and not pressure
                if clear and self.rng.random() < 0.78:
                    self.goal = True
                    reward += GOAL_REWARD
                else:
                    self.has_ball = False
                    reward -= 1.45 if pressure else 0.35
            elif action == "protect":
                reward += 0.10 if pressure else 0.025
                if pressure and self.rng.random() < 0.025:
                    self.has_ball = False
                    reward -= 0.8
            else:
                reward -= 0.12

        if self.has_ball:
            # Defender closes slowly so standing still has a cost.
            dx = self.robot[0] - self.defender[0]
            dy = self.robot[1] - self.defender[1]
            d = math.hypot(dx, dy) or 1.0
            self.defender = (self.defender[0] + dx / d * 0.035, self.defender[1] + dy / d * 0.035)
        done = self.goal or self.steps >= MAX_STEPS
        self.total_reward += reward
        return self.state(), reward, done


def heuristic_action(state: str) -> str:
    values = {part[0]: int(part[1:]) for part in state.split("-")}
    if values["h"] == 0:
        return "align" if values["d"] == 0 and values["a"] > 0 else "intercept"
    if values["x"] == 2 and values["p"] == 0 and values["a"] < 2:
        return "shoot"
    if values["p"]:
        return "pass"
    return "advance"


def greedy_action(q: dict[str, list[float]], state: str) -> str:
    values = q.get(state)
    return ACTIONS[max(range(len(ACTIONS)), key=lambda i: values[i])] if values else heuristic_action(state)


def initial_action_values(state: str) -> list[float]:
    """Start from the safe reference action, then let Q-learning revise it."""
    preferred = heuristic_action(state)
    return [HEURISTIC_PRIOR if action == preferred else 0.0 for action in ACTIONS]


def train(episodes: int, seed: int) -> tuple[dict[str, list[float]], list[float]]:
    rng = random.Random(seed)
    q: dict[str, list[float]] = {}
    returns: list[float] = []
    for episode in range(episodes):
        env = Episode(rng.randrange(2**31))
        state = env.state()
        epsilon = max(0.025, 0.28 * (1.0 - episode / max(1, episodes)))
        for _ in range(MAX_STEPS):
            values = q.setdefault(state, initial_action_values(state))
            if rng.random() < epsilon:
                action_index = rng.randrange(len(ACTIONS))
            else:
                action_index = max(range(len(ACTIONS)), key=lambda i: values[i])
            next_state, reward, done = env.step(ACTIONS[action_index])
            next_values = q.setdefault(next_state, initial_action_values(next_state))
            target = reward if done else reward + GAMMA * max(next_values)
            values[action_index] += ALPHA * (target - values[action_index])
            state = next_state
            if done:
                break
        returns.append(env.total_reward)
    return q, returns


def evaluate(q: dict[str, list[float]], episodes: int, seed: int, learned: bool) -> dict[str, float | int]:
    goals = 0
    rewards: list[float] = []
    for i in range(episodes):
        env = Episode(seed + i)
        for _ in range(MAX_STEPS):
            state = env.state()
            action = greedy_action(q, state) if learned else heuristic_action(state)
            _, _, done = env.step(action)
            if done:
                break
        goals += int(env.goal)
        rewards.append(env.total_reward)
    return {
        "episodes": episodes,
        "goals": goals,
        "goal_rate": goals / episodes if episodes else 0.0,
        "mean_return": statistics.fmean(rewards) if rewards else 0.0,
    }


def make_policy(q: dict[str, list[float]], episodes: int, seed: int, training_returns: list[float]) -> dict:
    action_map = {state: ACTIONS[max(range(len(ACTIONS)), key=lambda i: values[i])] for state, values in q.items()}
    baseline = evaluate(q, EVALUATION_EPISODES, 100000, learned=False)
    trained = evaluate(q, EVALUATION_EPISODES, 100000, learned=True)
    return {
        "format": "cefet-ssl-tabular-q-v1",
        "trainer": "Python 3 standard library; tabular Q-learning",
        "seed": seed,
        "training_episodes": episodes,
        "states_learned": len(q),
        "learning": {
            "alpha": ALPHA,
            "gamma": GAMMA,
            "epsilon_initial": 0.28,
            "epsilon_floor": 0.025,
            "heuristic_prior": HEURISTIC_PRIOR,
            "goal_reward": GOAL_REWARD,
            "gpu": "not used: CPU training and inference take under 2 seconds for this small tabular model",
        },
        "actions": action_map,
        "q_values": q,
        "evaluation": {
            "scenario": "two-dimensional synthetic attack drill; one attacker, one defender",
            "evaluation_seed_start": 100000,
            "baseline_heuristic": baseline,
            "trained_policy": trained,
            "goal_delta": trained["goals"] - baseline["goals"],
            "goal_rate_delta_percentage_points": round((trained["goal_rate"] - baseline["goal_rate"]) * 100, 2),
            "mean_return_delta": round(trained["mean_return"] - baseline["mean_return"], 3),
            "mean_training_return_first_10pct": statistics.fmean(training_returns[: max(1, episodes // 10)]),
            "mean_training_return_last_10pct": statistics.fmean(training_returns[-max(1, episodes // 10) :]),
        },
    }


def write_run(policy: dict, output_root: Path, export_path: Path | None = None) -> Path:
    output_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = output_root / f"treinamento-q-{stamp}"
    suffix = 1
    while run_dir.exists():
        run_dir = output_root / f"treinamento-q-{stamp}-{suffix}"
        suffix += 1
    run_dir.mkdir()
    policy_path = run_dir / "politica.json"
    policy_path.write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (run_dir / "metricas.json").write_text(json.dumps(policy["evaluation"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    baseline = policy["evaluation"]["baseline_heuristic"]
    trained = policy["evaluation"]["trained_policy"]
    report = (
        "# Treinamento Python da política tática\n\n"
        "Treinamento tabular Q-learning em exercício sintético 2D, sem conexão ao grSim.\n\n"
        f"- Episódios: {policy['training_episodes']}\n"
        f"- Estados aprendidos: {policy['states_learned']}\n"
        f"- Semente: {policy['seed']}\n"
        f"- Gols em {EVALUATION_EPISODES} avaliações: heurística {baseline['goals']}/{EVALUATION_EPISODES}; "
        f"política treinada {trained['goals']}/{EVALUATION_EPISODES} ({policy['evaluation']['goal_rate_delta_percentage_points']:+.2f} p.p.)\n"
        f"- Retorno médio: heurística {baseline['mean_return']:.3f}; política treinada {trained['mean_return']:.3f}\n"
        f"- Estados de origem: retorno médio {policy['evaluation']['mean_training_return_first_10pct']:.3f}; "
        f"estados finais {policy['evaluation']['mean_training_return_last_10pct']:.3f}\n\n"
        "A política atua como seletor tático no simulador HTML. O restante da partida usa regras geométricas. "
        "Não representa treinamento de uma equipe oficial nem contato físico.\n"
    )
    (run_dir / "relatorio.md").write_text(report, encoding="utf-8")
    if export_path:
        export_path.parent.mkdir(parents=True, exist_ok=True)
        export_path.write_text(policy_path.read_text(encoding="utf-8"), encoding="utf-8")
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=12000)
    parser.add_argument("--seed", type=int, default=20261230)
    parser.add_argument("--export", type=Path, help="caminho da política consumida pelo simulador")
    args = parser.parse_args()
    if args.episodes < 100:
        parser.error("use pelo menos 100 episódios")
    start = time.perf_counter()
    q, returns = train(args.episodes, args.seed)
    policy = make_policy(q, args.episodes, args.seed, returns)
    root = Path(__file__).resolve().parents[1]
    run_dir = write_run(policy, root / "execucoes", args.export)
    print(json.dumps({"run": str(run_dir), "export": str(args.export) if args.export else None,
                      "seconds": round(time.perf_counter() - start, 3),
                      **policy["evaluation"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
