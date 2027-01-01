"""Verifica CI real com um replay V0.5.1 e a sua rotação de 180 graus."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time

from .arbitro import IMAGE, RefereeClient, controller_container
from .run import IMAGE as WEBOTS_IMAGE, ROOT

REPLAY = Path("execucoes/duelos-20270101T021806577017Z/ativo-+0.0-blue-blue/replay.json")


def robot_positions(frame: dict, mirror: bool) -> dict:
    other = {"blue": "yellow", "yellow": "blue"}
    positions = {}
    for key, (x, y) in frame["robots"].items():
        team, number = key.split("_")
        index = (other[team] if mirror else team, int(number) - 1)
        positions[index] = (-x, -y) if mirror else (x, y)
    return positions


def exercise() -> dict:
    replay = json.loads((ROOT / REPLAY).read_text())
    goal = next(e for e in replay["events"] if e["event"] == "goal")
    if goal["team"] != "blue":
        raise ValueError("O replay de referência mudou")
    frames = [f for f in replay["frames"] if f["time"] < goal["time"]]
    trace, costs, confirmed = [], [], []
    client = RefereeClient()
    clock = 0

    def send(command=None, ball=(0., 0.), duration=16):
        nonlocal clock
        clock += duration
        before = client.state
        start = time.perf_counter_ns()
        state = client.step(clock / 1000, ball, robots, command)
        costs.append((time.perf_counter_ns() - start) / 1000)
        if command is not None or before is None or before.counter != state.counter or (
                before.blue, before.yellow) != (state.blue, state.yellow):
            trace.append(dict(ms=clock, request=command, reply=state.command,
                              counter=state.counter, score=[state.blue, state.yellow],
                              restart=state.restart_team, playing=state.playing))
        if command and not command.startswith("GOAL_") and state.command != command:
            raise ValueError(f"{command} recebeu {state.command}")
        return state

    try:
        robots = robot_positions(frames[0], False)
        if send("HALT").playing or send("STOP").playing:
            raise ValueError("Movimento liberado durante suspensão")
        for mirror, team in [(False, "blue"), (True, "yellow")]:
            sign = -1 if mirror else 1
            robots = robot_positions(frames[0], mirror)
            team_upper = team.upper()
            setup = send("PREPARE_KICKOFF_" + team_upper)
            if setup.playing or setup.restart_team != team:
                raise ValueError("Preparação da saída incorreta")
            kickoff = send("NORMAL_START")
            if not kickoff.playing or kickoff.restart_team != team:
                raise ValueError("Reinício incorreto")
            last = 0
            for frame in frames:
                robots = robot_positions(frame, mirror)
                t = round(frame["time"] * 1000)
                ball = tuple(sign * x for x in frame["ball"])
                state = send(ball=ball, duration=t - last)
                if not state.playing:
                    raise ValueError(f"Jogo interrompido no instante {t} ms")
                last = t
            point = tuple(sign * x for x in goal["ball"])
            send("GOAL_" + team_upper, point, round(goal["time"] * 1000) - last)
            goal_at = clock
            expected = (1, int(mirror))
            for _ in range(125):
                state = send(ball=point)
                if (state.blue, state.yellow) == expected and state.command == "STOP":
                    confirmed.append(clock - goal_at)
                    break
            else:
                raise ValueError("Gol sem confirmação no prazo de 2 s simulados")
        if not send("DIRECT_FREE_YELLOW").playing:
            raise ValueError("Falha no tiro livre")
        send("STOP")
        if not send("FORCE_START").playing:
            raise ValueError("Falha na liberação da bola")
        final = send("HALT")
        if final.playing or (final.blue, final.yellow) != (1, 1):
            raise ValueError("Estado final divergente")
    finally:
        client.close()
    costs.sort()
    return dict(gc=IMAGE, client_image=WEBOTS_IMAGE, replay=str(REPLAY),
                frames_per_side=len(frames), calls=len(costs), simulated_ms=clock,
                response_p95_us=costs[(len(costs) * 95 - 1) // 100],
                goal_delay_ms=confirmed, transitions=trace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interno", action="store_true", help=argparse.SUPPRESS)
    if parser.parse_args().interno:
        print(json.dumps(exercise(), allow_nan=False))
        return
    with controller_container() as gc:
        result = subprocess.check_output([
            "docker", "run", "--rm", "--network", "container:" + gc,
            "--volume", f"{ROOT}:/workspace:ro", "--workdir", "/workspace",
            "--entrypoint", "python3", WEBOTS_IMAGE, "-m",
            "simulador.webots.arbitro_experimento", "--interno",
        ], text=True, timeout=90)
    report = json.loads(result)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = ROOT / "execucoes" / f"arbitragem-{stamp}"
    out.mkdir(parents=True)
    (out / "resultado.json").write_text(json.dumps(report, indent=2) + "\n")
    print(out.relative_to(ROOT), report["calls"], "passos, gols em ms", report["goal_delay_ms"])


if __name__ == "__main__":
    main()
