"""Controlador Python da partida SSL em Webots (somente simulação)."""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from controller import Keyboard, Supervisor

from simulador.webots.estrategia import (
    choose_action,
    choose_shot_target,
    distance,
    predictive_pass_target,
    state_key,
)
from treinamento.planejador_tatico import (
    Robot as TacticalRobot,
    World as TacticalWorld,
    assign_dynamic_marks,
    choose_action as choose_tactical_action,
    mark_target,
    predict_goalkeeper_target,
    support_target,
)

FIELD_X = 4.5
FIELD_Y = 3.0
GOAL_HALF = 0.55
BALL_RADIUS = 0.045
BALL_HEIGHT = BALL_RADIUS + 0.002
ROBOT_HEIGHT = 0.055
ROBOT_SPEED = 1.65
KICK_SPEED = 8.0
KICKER_OFFSET = 0.28
PLAYER_IDS = range(6)
CONTROLLED_ID = 1
TEAMS = ("blue", "yellow")
KEYS = {
    ord("W"): (0.0, 1.0),
    ord("w"): (0.0, 1.0),
    ord("S"): (0.0, -1.0),
    ord("s"): (0.0, -1.0),
    ord("A"): (-1.0, 0.0),
    ord("a"): (-1.0, 0.0),
    ord("D"): (1.0, 0.0),
    ord("d"): (1.0, 0.0),
}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def attack_direction(team: str) -> int:
    return 1 if team == "blue" else -1


class Match:
    def __init__(self) -> None:
        self.supervisor = Supervisor()
        self.time_step = int(self.supervisor.getBasicTimeStep())
        self.dt = self.time_step / 1000.0
        self.mode = os.environ.get("SSL_MODE", "manual")
        self.policy_mode = os.environ.get("SSL_POLICY_MODE", "trained")
        self.batch = os.environ.get("SSL_BATCH", "0") == "1"
        self.trial = json.loads(os.environ["SSL_TRIAL"]) if self.batch and "SSL_TRIAL" in os.environ else None
        self.policies = {team: self.policy_mode for team in TEAMS}
        self.shot_speed = KICK_SPEED
        self.freeze_after_shot = True
        self.kickoff_y = 0.0
        self.step_us: list[int] = []
        self.shot_team: str | None = None
        if self.trial:
            self.policies = self.trial["policies"]
            self.shot_speed = self.trial["shot_speed"]
            self.freeze_after_shot = self.trial["freeze"]
            self.kickoff_y = self.trial["offset"]
            self.policy_mode = "duel"
        self.smoke_test = os.environ.get("SSL_SMOKE_TEST", "0") == "1"
        self.goal_limit = int(os.environ.get("SSL_GOAL_LIMIT", "0"))
        self.max_seconds = float(os.environ.get("SSL_MAX_SECONDS", "120"))
        self.replay_path = Path(os.environ.get("SSL_REPLAY_PATH", "/tmp/cefet-ssl-webots-replay.json"))
        self.score = {"blue": 0, "yellow": 0}
        self.goals = 0
        self.shots = 0
        self.passes = 0
        self.possession_changes = 0
        self.round_number = 0
        self.owner: tuple[str, int] | None = None
        self.ball_cooldown = 0.0
        self.pending_pass: tuple[str, int, tuple[float, float]] | None = None
        self.pending_kick: list[float] | None = None
        self.goal_freeze = 0.0
        self.next_team = "blue"
        self.done = False
        self.decision = "Aguardando início"
        self.last_planner_actions: dict[tuple[str, int], tuple[str, int | None]] = {}
        self.events: list[dict] = []
        self.frames: list[dict] = []
        self.last_snapshot = -1.0
        self.started_at = self.supervisor.getTime()
        self.players: dict[tuple[str, int], dict] = {}
        for team in TEAMS:
            for player_id in PLAYER_IDS:
                node = self.supervisor.getFromDef(f"{team.upper()}_{player_id}")
                if node is None:
                    raise RuntimeError(f"DEF ausente no mundo Webots: {team.upper()}_{player_id}")
                self.players[(team, player_id)] = {
                    "node": node,
                    "translation": node.getField("translation"),
                    "rotation": node.getField("rotation"),
                    "team": team,
                    "id": player_id,
                    "keeper": player_id == 0,
                    "direction": (attack_direction(team), 0.0),
                }
        self.ball = self.supervisor.getFromDef("BOLA")
        if self.ball is None:
            raise RuntimeError("DEF BOLA ausente no mundo Webots")
        self.ball_translation = self.ball.getField("translation")
        self.policy_actions = self.load_policy() if "trained" in self.policies.values() else {}
        if self.trial and "trained" in self.policies.values() and not self.policy_actions:
            raise RuntimeError("Ensaio sem tabela treinada válida")
        if self.policy_mode == "heuristic":
            print("Política Q-learning desativada; heurística V0.4 ativa.")
        elif self.policy_mode == "planner":
            print("Política Q-learning desativada; planejador tático V0.5 ativo.")
        self.keyboard = self.supervisor.getKeyboard()
        self.keyboard.enable(self.time_step)
        self.start_round(self.trial["kickoff"] if self.trial else "blue")

    def load_policy(self) -> dict[str, str]:
        policy_path = Path(os.environ.get("SSL_POLICY_FILE", PROJECT_ROOT / "simulador" / "politica.json"))
        try:
            policy = json.loads(policy_path.read_text(encoding="utf-8"))
            actions = policy.get("actions", {})
            if isinstance(actions, dict):
                print(f"Política Python carregada: {policy_path} ({len(actions)} estados)")
                return {str(state): str(action) for state, action in actions.items()}
        except FileNotFoundError:
            print(f"Política treinada não encontrada em {policy_path}; fallback heurístico ativo.")
        except (OSError, json.JSONDecodeError, AttributeError) as error:
            print(f"Falha ao ler política {policy_path}: {error}; fallback heurístico ativo.")
        return {}

    def log_event(self, event: str, **details: object) -> None:
        item = {"time": round(self.supervisor.getTime(), 3), "round": self.round_number, "event": event}
        item.update(details)
        self.events.append(item)
        print(json.dumps(item, ensure_ascii=False, sort_keys=True))

    def set_player_position(self, player: dict, x: float, y: float, direction: tuple[float, float]) -> None:
        player["translation"].setSFVec3f([x, y, ROBOT_HEIGHT])
        player["rotation"].setSFRotation([0.0, 0.0, 1.0, math.atan2(direction[1], direction[0])])
        player["node"].resetPhysics()
        player["node"].setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        player["direction"] = direction

    def player_position(self, player: dict) -> tuple[float, float]:
        position = player["node"].getPosition()
        return float(position[0]), float(position[1])

    def ball_position(self) -> tuple[float, float]:
        position = self.ball.getPosition()
        return float(position[0]), float(position[1])

    def set_ball_position(self, x: float, y: float, *, stop: bool) -> None:
        self.ball_translation.setSFVec3f([x, y, BALL_HEIGHT])
        if stop:
            self.ball.resetPhysics()
            self.ball.setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

    def start_round(self, kickoff_team: str) -> None:
        self.round_number += 1
        self.shot_team = None
        self.last_planner_actions.clear()
        self.owner = (kickoff_team, CONTROLLED_ID)
        self.next_team = kickoff_team
        attack = attack_direction(kickoff_team)
        y_offsets = (0.0, -1.45, 0.0, 1.45, -0.85, 0.85)
        x_offsets = (-4.05, -2.75, -2.75, -2.75, -1.0, -1.0)
        for team in TEAMS:
            sign = attack_direction(team)
            for player_id in PLAYER_IDS:
                player = self.players[(team, player_id)]
                px, py = x_offsets[player_id] * sign, y_offsets[player_id] * sign
                if team == kickoff_team and player_id == CONTROLLED_ID:
                    px, py = (attack * 3.0, 0.0) if self.smoke_test else (-attack * 0.18, attack * self.kickoff_y)
                direction = (sign, 0.0)
                self.set_player_position(player, px, py, direction)
        carrier_x, carrier_y = (attack * 3.0, 0.0) if self.smoke_test else (-attack * 0.18, attack * self.kickoff_y)
        self.set_ball_position(carrier_x + attack * KICKER_OFFSET, carrier_y, stop=True)
        self.goal_freeze = 0.0
        self.ball_cooldown = 0.0
        self.pending_pass = None
        self.decision = f"Saída de bola: {kickoff_team} #{self.owner[1] + 1}"
        self.log_event("round_started", kickoff_team=kickoff_team, owner_id=self.owner[1] + 1)

    def move_toward(self, player: dict, target: tuple[float, float], speed: float = ROBOT_SPEED) -> None:
        x, y = self.player_position(player)
        dx, dy = target[0] - x, target[1] - y
        length = math.hypot(dx, dy)
        if length < 0.025:
            player["node"].setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            return
        direction = (dx / length, dy / length)
        player["direction"] = direction
        player["rotation"].setSFRotation([0.0, 0.0, 1.0, math.atan2(direction[1], direction[0])])
        current_speed = min(speed, max(0.35, length * 2.4))
        player["node"].setVelocity([direction[0] * current_speed, direction[1] * current_speed, 0.0, 0.0, 0.0, 0.0])
        if (self.trial and self.shot_team and player["keeper"] and player["team"] != self.shot_team
                and self.pending_kick is None and self.ball_cooldown > 0
                and abs(self.ball_position()[0]) < FIELD_X + BALL_RADIUS):
            self.log_event("keeper_command", team=player["team"], speed=round(current_speed, 3))

    def attach_ball(self, player: dict) -> None:
        x, y = self.player_position(player)
        direction = player["direction"]
        self.ball_translation.setSFVec3f([x + direction[0] * 0.16, y + direction[1] * 0.16, BALL_HEIGHT])
        self.ball.setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

    def kick(self, player: dict, target: tuple[float, float], speed: float, kind: str,
             receiver_id: int | None = None) -> None:
        x, y = self.player_position(player)
        direction = player["direction"]
        start = (x + direction[0] * KICKER_OFFSET, y + direction[1] * KICKER_OFFSET)
        dx, dy = target[0] - start[0], target[1] - start[1]
        length = math.hypot(dx, dy) or 1.0
        velocity = [dx / length * speed, dy / length * speed, 0.0, 0.0, 0.0, 0.0]
        self.set_ball_position(*start, stop=True)
        self.pending_kick = velocity
        self.owner = None
        self.pending_pass = (player["team"], receiver_id, target) if kind == "pass" and receiver_id is not None else None
        self.ball_cooldown = 0.0 if kind == "pass" else 0.35
        self.shots += int(kind == "shot")
        self.passes += int(kind == "pass")
        self.decision = "Finalização" if kind == "shot" else "Passe preditivo"
        self.shot_team = player["team"] if kind == "shot" else None
        self.log_event(
            kind, team=player["team"], player_id=player["id"] + 1,
            receiver_id=receiver_id + 1 if receiver_id is not None else None,
            start=[round(start[0], 3), round(start[1], 3)],
            velocity=[round(velocity[0], 3), round(velocity[1], 3)],
            target=[round(target[0], 3), round(target[1], 3)],
        )

    def nearest_player(self, point: tuple[float, float], team: str | None = None, exclude_keeper: bool = False) -> dict:
        candidates = [player for player in self.players.values() if (team is None or player["team"] == team) and not (exclude_keeper and player["keeper"])]
        return min(candidates, key=lambda player: distance(self.player_position(player), point))

    def player_points(self, team: str, exclude_id: int | None = None) -> list[tuple[float, float]]:
        return [self.player_position(player) for player in self.players.values() if player["team"] == team and player["id"] != exclude_id]

    def tactical_robot(self, player: dict) -> TacticalRobot:
        velocity = player["node"].getVelocity()
        direction = player["direction"]
        return TacticalRobot(
            player["id"],
            self.player_position(player),
            (float(velocity[0]), float(velocity[1])),
            math.atan2(direction[1], direction[0]),
            player["keeper"],
        )

    def carrier_action(self, player: dict) -> None:
        policy = self.policies[player["team"]]
        if policy == "planner":
            self.planner_carrier_action(player)
            return
        team = player["team"]
        attack = attack_direction(team)
        x, y = self.player_position(player)
        ball = self.ball_position()
        opposition = "yellow" if team == "blue" else "blue"
        defenders = self.player_points(opposition)
        closest_defender = self.nearest_player((x, y), opposition)
        defender = self.player_position(closest_defender)
        heading = math.atan2(player["direction"][1], player["direction"][0])
        state = state_key(True, (x, y), heading, ball, defender, attack)
        action = choose_action(state, self.policy_actions if policy == "trained" else {})
        target, clearance = choose_shot_target(ball, attack, defenders)
        goal_distance = FIELD_X - x * attack
        lane_y = target[1]
        pressure = distance((x, y), defender) < 0.7

        if action == "pass" and pressure and goal_distance > 2.0:
            teammates = [self.player_position(other) for other in self.players.values() if other["team"] == team and other["id"] not in (0, player["id"])]
            pass_target = predictive_pass_target((x, y), attack, teammates, defenders)
            if pass_target is not None:
                self.kick(player, pass_target, min(6.2, max(4.4, distance((x, y), pass_target) * 1.25)), "pass")
                return

        if action == "protect" and pressure and goal_distance > 2.0:
            target_x = clamp(x - attack * 0.2, -4.0, 4.0)
            target_y = clamp(y + (0.55 if y <= 0 else -0.55), -2.45, 2.45)
            self.move_toward(player, (target_x, target_y), 0.75)
        elif (action == "shoot" and goal_distance <= 2.45 or goal_distance <= 1.55) and clearance >= 0.13 and abs(y - lane_y) <= 0.42:
            self.kick(player, target, self.shot_speed, "shot")
            return
        else:
            progress_target = min(FIELD_X - 1.1, max(2.15, x * attack + 0.18))
            target_x = attack * progress_target
            target_y = clamp(lane_y, -2.2, 2.2)
            self.move_toward(player, (target_x, target_y), 1.45)
        self.attach_ball(player)
        self.decision = f"{action}: condução {team} #{player['id'] + 1}"

    def planner_carrier_action(self, player: dict) -> None:
        team = player["team"]
        teammates = tuple(
            self.tactical_robot(other)
            for other in self.players.values()
            if other["team"] == team and other["id"] != player["id"]
        )
        opponents = tuple(
            self.tactical_robot(other)
            for other in self.players.values()
            if other["team"] != team
        )
        ball_velocity = self.ball.getVelocity()
        world = TacticalWorld(
            self.tactical_robot(player),
            self.ball_position(),
            (float(ball_velocity[0]), float(ball_velocity[1])),
            teammates,
            opponents,
            attack_direction(team),
        )
        decision = choose_tactical_action(world)
        action_signature = (decision.action, decision.receiver_id)
        player_key = (team, player["id"])
        if self.last_planner_actions.get(player_key) != action_signature:
            self.log_event(
                "planner_decision", team=team, player_id=player["id"] + 1,
                action=decision.action, receiver_id=decision.receiver_id,
                target=[round(decision.target[0], 3), round(decision.target[1], 3)],
                utility=round(decision.utility, 4), metrics=dict(decision.metrics),
            )
            self.last_planner_actions[player_key] = action_signature
        if decision.action == "shoot":
            self.kick(player, decision.target, self.shot_speed, "shot")
            return
        if decision.action == "pass" and decision.receiver_id is not None:
            speed = min(6.2, max(4.4, distance(self.player_position(player), decision.target) * 1.25))
            self.kick(player, decision.target, speed, "pass", decision.receiver_id)
            return
        speed = 0.75 if decision.action == "protect" else 1.45
        self.move_toward(player, decision.target, speed)
        self.attach_ball(player)
        self.decision = f"{decision.action}: condução {team} #{player['id'] + 1}"

    def update_support(self, player: dict) -> None:
        team, player_id = player["team"], player["id"]
        attack = attack_direction(team)
        ball = self.ball_position()
        if player["keeper"]:
            if self.policies[team] == "planner":
                ball_velocity = self.ball.getVelocity()
                target = predict_goalkeeper_target(
                    self.tactical_robot(player), ball,
                    (float(ball_velocity[0]), float(ball_velocity[1])),
                    -attack * FIELD_X,
                )
            else:
                target = (-attack * 4.08, clamp(ball[1], -0.44, 0.44))
            self.move_toward(player, target, 1.25)
            return
        if self.owner is None and self.pending_pass is not None:
            receiver_team, receiver_id, receive_target = self.pending_pass
            if player["team"] == receiver_team and player["id"] == receiver_id:
                self.move_toward(player, receive_target, 1.5)
                return
        if self.owner is None:
            chaser = self.nearest_player(ball, team, exclude_keeper=True)
            if chaser["id"] == player_id:
                self.move_toward(player, ball, 1.55)
            else:
                lane = (player_id - 2.5) * 0.46
                self.move_toward(player, (clamp(ball[0] - attack * 0.55, -3.9, 3.9), clamp(ball[1] + lane, -2.35, 2.35)), 0.95)
            return
        carrier = self.players[self.owner]
        carrier_position = self.player_position(carrier)
        if carrier["team"] == team:
            if self.policies[team] == "planner":
                teammates = tuple(
                    self.tactical_robot(other)
                    for other in self.players.values()
                    if other["team"] == team and other["id"] != carrier["id"] and not other["keeper"]
                )
                opponents = tuple(
                    self.tactical_robot(other)
                    for other in self.players.values()
                    if other["team"] != team
                )
                target = support_target(
                    self.tactical_robot(player), self.tactical_robot(carrier),
                    teammates, opponents, attack,
                )
                self.move_toward(player, target, 1.1)
                return
            lane = -1.0 if player_id % 2 else 1.0
            self.move_toward(player, (clamp(carrier_position[0] + attack * (0.65 + player_id * 0.08), -3.95, 3.95), clamp(carrier_position[1] + lane, -2.35, 2.35)), 1.1)
            return
        if self.policies[team] == "planner":
            defenders = tuple(
                self.tactical_robot(other)
                for other in self.players.values()
                if other["team"] == team and not other["keeper"]
            )
            threats = tuple(
                self.tactical_robot(other)
                for other in self.players.values()
                if other["team"] != team and not other["keeper"]
            )
            own_goal_x = -attack * FIELD_X
            assignment = assign_dynamic_marks(
                defenders, threats, ball, own_goal_x,
                attack_to_own_goal=-attack,
            )
            marked_id = assignment.get(player_id)
            if marked_id is not None:
                opponent_team = "yellow" if team == "blue" else "blue"
                threat = self.players[(opponent_team, marked_id)]
                self.move_toward(player, mark_target(self.tactical_robot(threat), own_goal_x), 1.3)
                return
        chaser = self.nearest_player(carrier_position, team, exclude_keeper=True)
        if chaser["id"] == player_id:
            self.move_toward(player, carrier_position, 1.45)
        else:
            lane = (player_id - 2.5) * 0.48
            self.move_toward(player, (clamp(carrier_position[0] + attack * 0.5, -3.9, 3.9), clamp(ball[1] + lane, -2.3, 2.3)), 1.0)

    def manual_control(self, player: dict, keys: set[int]) -> None:
        dx = sum(KEYS.get(key, (0.0, 0.0))[0] for key in keys)
        dy = sum(KEYS.get(key, (0.0, 0.0))[1] for key in keys)
        length = math.hypot(dx, dy)
        if length > 0:
            direction = (dx / length, dy / length)
            player["direction"] = direction
            player["rotation"].setSFRotation([0.0, 0.0, 1.0, math.atan2(direction[1], direction[0])])
            player["node"].setVelocity([direction[0] * 1.7, direction[1] * 1.7, 0.0, 0.0, 0.0, 0.0])
        else:
            player["node"].setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        if self.owner == ("blue", CONTROLLED_ID):
            self.attach_ball(player)
            if ord(" ") in keys:
                ball = self.ball_position()
                target, _ = choose_shot_target(ball, 1, self.player_points("yellow"))
                self.kick(player, target, KICK_SPEED, "shot")
            elif ord("P") in keys or ord("p") in keys:
                target = predictive_pass_target(self.player_position(player), 1, [self.player_position(other) for other in self.players.values() if other["team"] == "blue" and other["id"] not in (0, CONTROLLED_ID)], self.player_points("yellow"))
                if target is not None:
                    self.kick(player, target, 5.2, "pass")

    def capture_keys(self) -> set[int]:
        pressed = set()
        key = self.keyboard.getKey()
        while key != -1:
            pressed.add(key)
            key = self.keyboard.getKey()
        for key in (Keyboard.UP, Keyboard.DOWN, Keyboard.LEFT, Keyboard.RIGHT):
            if key in pressed:
                pressed.update({
                    Keyboard.UP: {ord("W"), ord("w")},
                    Keyboard.DOWN: {ord("S"), ord("s")},
                    Keyboard.LEFT: {ord("A"), ord("a")},
                    Keyboard.RIGHT: {ord("D"), ord("d")},
                }[key])
        return pressed

    def acquire_ball(self) -> None:
        if self.owner is not None or self.ball_cooldown > 0:
            return
        ball_position = self.ball_position()
        ball_speed = math.sqrt(sum(value * value for value in self.ball.getVelocity()[:3]))
        candidate = self.nearest_player(ball_position)
        if distance(self.player_position(candidate), ball_position) <= 0.17 and ball_speed < 3.8:
            self.owner = (candidate["team"], candidate["id"])
            self.pending_pass = None
            self.possession_changes += 1
            self.ball.setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            self.log_event("possession", team=candidate["team"], player_id=candidate["id"] + 1)

    def check_goal(self) -> None:
        x, y = self.ball_position()
        if abs(x) < FIELD_X + BALL_RADIUS or abs(y) > GOAL_HALF or self.goal_freeze > 0:
            return
        scoring_team = "blue" if x > 0 else "yellow"
        self.score[scoring_team] += 1
        self.goals += 1
        self.goal_freeze = 0.7
        self.owner = None
        self.log_event("goal", team=scoring_team, score=dict(self.score), ball=[round(x, 3), round(y, 3)])

    def log_snapshot(self, now: float) -> None:
        if now - self.last_snapshot < 0.1:
            return
        self.last_snapshot = now
        robots = {
            f"{team}_{player_id + 1}": [round(self.player_position(player)[0], 3), round(self.player_position(player)[1], 3)]
            for (team, player_id), player in self.players.items()
        }
        self.frames.append({
            "time": round(now, 3),
            "round": self.round_number,
            "score": dict(self.score),
            "ball": [round(value, 3) for value in self.ball_position()],
            "ball_height": round(float(self.ball.getPosition()[2]), 3),
            "ball_velocity": [round(value, 3) for value in (self.ball.getVelocity()[0], self.ball.getVelocity()[1])],
            "ball_velocity_3d": [round(float(value), 3) for value in self.ball.getVelocity()[:3]],
            "owner": f"{self.owner[0]}_{self.owner[1] + 1}" if self.owner else None,
            "robots": robots,
        })

    def save_replay(self, exit_reason: str) -> None:
        self.replay_path.parent.mkdir(parents=True, exist_ok=True)
        replay = {
            "format": "cefet-ssl-webots-replay-v1",
            "simulator": "Webots R2027a",
            "mode": self.mode,
            "policy_mode": self.policy_mode,
            "field_m": {"x": 9.0, "y": 6.0},
            "score": dict(self.score),
            "goals": self.goals,
            "shots": self.shots,
            "passes": self.passes,
            "possession_changes": self.possession_changes,
            "rounds_started": self.round_number,
            "exit_reason": exit_reason,
            "events": self.events,
            "frames": self.frames,
        }
        if self.trial:
            replay["trial"] = self.trial
            replay["step_us"] = self.step_us
        temporary = self.replay_path.with_suffix(self.replay_path.suffix + ".tmp")
        temporary.write_text(json.dumps(replay, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        temporary.replace(self.replay_path)
        metrics = {key: replay[key] for key in ("format", "simulator", "mode", "policy_mode", "score", "goals", "shots", "passes", "possession_changes", "rounds_started", "exit_reason")}
        metrics["simulated_seconds"] = round(self.supervisor.getTime(), 3)
        metrics["goal_conversion"] = round(self.goals / self.shots, 4) if self.shots else 0.0
        metrics["goals_per_minute"] = round(self.goals * 60 / max(self.supervisor.getTime(), self.dt), 3)
        self.replay_path.with_name("metricas.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def finish(self, exit_reason: str) -> None:
        if self.done:
            return
        self.done = True
        self.save_replay(exit_reason)
        print(f"Replay Webots: {self.replay_path}")

    def step(self) -> bool:
        now = self.supervisor.getTime()
        if self.trial and now - self.started_at >= self.max_seconds:
            self.finish("time_limit_reached")
            self.supervisor.simulationQuit(0)
            return False
        if self.pending_kick is not None:
            self.ball.setVelocity(self.pending_kick)
            self.pending_kick = None
        if self.goal_freeze > 0:
            self.goal_freeze -= self.dt
            for player in self.players.values():
                player["node"].setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            self.ball.setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            if self.goal_freeze <= 0:
                last_goal = next(event for event in reversed(self.events) if event.get("event") == "goal")
                scoring_team = str(last_goal["team"])
                conceding_team = "yellow" if scoring_team == "blue" else "blue"
                self.start_round(conceding_team)
                if self.batch and self.goal_limit > 0 and self.goals >= self.goal_limit:
                    self.log_snapshot(now)
                    self.finish("goal_limit_reached_after_restart")
                    self.supervisor.simulationQuit(0)
                    return False
            self.log_snapshot(now)
            return True

        if self.batch and now - self.started_at >= self.max_seconds:
            self.finish("time_limit_reached")
            self.supervisor.simulationQuit(0)
            return False

        keys = self.capture_keys() if self.mode == "manual" else set()
        self.ball_cooldown = max(0.0, self.ball_cooldown - self.dt)
        self.acquire_ball()
        for player in self.players.values():
            if self.freeze_after_shot and self.owner is None and self.ball_cooldown > 0 and not (self.mode == "manual" and player["team"] == "blue" and player["id"] == CONTROLLED_ID):
                player["node"].setVelocity([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
                continue
            if self.mode == "manual" and player["team"] == "blue" and player["id"] == CONTROLLED_ID:
                self.manual_control(player, keys)
            elif self.owner == (player["team"], player["id"]):
                self.carrier_action(player)
            else:
                self.update_support(player)

        if self.owner is not None and not (self.mode == "manual" and self.owner == ("blue", CONTROLLED_ID)):
            self.attach_ball(self.players[self.owner])
        self.check_goal()
        if abs(self.ball_position()[0]) > FIELD_X + 0.35 or abs(self.ball_position()[1]) > FIELD_Y + 0.35:
            self.log_event("ball_out", position=[round(value, 3) for value in self.ball_position()])
            self.start_round("blue" if self.goals % 2 == 0 else "yellow")
        self.log_snapshot(now)
        return True


def main() -> int:
    match = Match()
    while match.supervisor.step(match.time_step) != -1:
        started = time.perf_counter_ns() if match.trial else 0
        if not match.step():
            break
        if match.trial:
            match.step_us.append((time.perf_counter_ns() - started) // 1000)
    if not match.done:
        match.finish("webots_closed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
