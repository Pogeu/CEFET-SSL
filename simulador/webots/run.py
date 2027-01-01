#!/usr/bin/env python3
"""Executa o mundo Webots em Docker e preserva cada replay em nova pasta."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORLD = Path("/workspace/simulador/webots/worlds/cefet_ssl.wbt")
IMAGE = "cyberbotics/webots:R2027a-ubuntu26.04"


def make_output_dir() -> Path:
    base = ROOT / "execucoes" / f"webots-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    candidate = base
    suffix = 1
    while True:
        try:
            candidate.mkdir(parents=True, exist_ok=False)
            return candidate
        except FileExistsError:
            candidate = base.with_name(f"{base.name}-{suffix}")
            suffix += 1


def build_command(args: argparse.Namespace, replay_path: Path) -> list[str]:
    command = [
        "docker", "run", "--rm", "--network=none",
        "--volume", f"{ROOT}:/workspace:rw",
        "--workdir", "/workspace",
        "--env", f"SSL_MODE={args.mode}",
        "--env", f"SSL_POLICY_MODE={args.policy_mode}",
        "--env", f"SSL_BATCH={int(not args.gui)}",
        "--env", f"SSL_SMOKE_TEST={int(args.smoke_test)}",
        "--env", f"SSL_GOAL_LIMIT={args.goal_limit}",
        "--env", f"SSL_MAX_SECONDS={args.max_seconds}",
        "--env", f"SSL_REPLAY_PATH=/workspace/{replay_path.relative_to(ROOT)}",
    ]
    if args.gui:
        display = os.environ.get("DISPLAY")
        if not display:
            raise RuntimeError("DISPLAY não está definido; execute no desktop gráfico ou use --headless.")
        command.extend([
            "--env", f"DISPLAY={display}",
            "--env", "QT_X11_NO_MITSHM=1",
            "--volume", "/tmp/.X11-unix:/tmp/.X11-unix:rw",
        ])
        xauthority = Path(os.environ.get("XAUTHORITY", str(Path.home() / ".Xauthority")))
        if xauthority.is_file():
            command.extend(["--volume", f"{xauthority}:/tmp/.Xauthority:ro", "--env", "XAUTHORITY=/tmp/.Xauthority"])
    command.append(IMAGE)
    if args.gui:
        command.extend(["webots", "--stdout", "--stderr", "--mode=realtime", str(WORLD)])
    else:
        command.extend(["sh", "/workspace/simulador/webots/run-headless.sh"])
    return command


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gui", action="store_true", help="abre o Webots no desktop; Azul #2 recebe WASD/setas")
    parser.add_argument("--mode", choices=("manual", "auto"), help="modo manual ou partida automática")
    parser.add_argument("--policy-mode", choices=("heuristic", "trained", "planner"), default="trained", help="heurística V0.4, tabela Q experimental ou planejador tático V0.5")
    parser.add_argument("--smoke-test", action="store_true", help="faz dois gols controlados e valida três rodadas")
    parser.add_argument("--goal-limit", type=int, default=0, help="encerra depois deste número de gols (headless)")
    parser.add_argument("--max-seconds", type=float, default=90.0, help="limite de tempo simulado para execução headless")
    args = parser.parse_args()
    if args.smoke_test and args.gui:
        parser.error("--smoke-test requer execução headless.")
    if args.mode is None:
        args.mode = "manual" if args.gui else "auto"
    if args.smoke_test and args.goal_limit == 0:
        args.goal_limit = 2
    if not shutil.which("docker"):
        print("Docker não encontrado. Instale Docker ou use Webots R2027a localmente.", file=sys.stderr)
        return 2

    output_dir = make_output_dir()
    replay_path = output_dir / "replay.json"
    command = build_command(args, replay_path)
    print(f"Webots: {IMAGE}")
    print(f"Modo: {args.mode}; política: {args.policy_mode}; saída: {output_dir}")
    if args.gui:
        print("Controles: Azul #2 com WASD ou setas; Espaço finaliza; P passa. Escape encerra Webots.")
    print("Comando: " + shlex.join(command))
    result = subprocess.run(command, cwd=ROOT, check=False)
    if not replay_path.is_file():
        print(f"Webots encerrou sem gerar replay. Veja os erros acima. Saída reservada: {output_dir}", file=sys.stderr)
        return result.returncode or 1

    replay = json.loads(replay_path.read_text(encoding="utf-8"))
    print(
        "Resultado: "
        f"política={replay['policy_mode']}, gols={replay['goals']}, chutes={replay['shots']}, passes={replay['passes']}, "
        f"rodadas={replay['rounds_started']}, placar={replay['score']}"
    )
    print(f"Replay: {replay_path}")
    if args.smoke_test:
        started = sum(event.get("event") == "round_started" for event in replay["events"])
        scored = sum(event.get("event") == "goal" for event in replay["events"])
        if scored < 2 or started < 3:
            print(f"Falha: esperado 2 gols e 3 rodadas; observado {scored} gols e {started} rodadas.", file=sys.stderr)
            return 1
        print("Verificação Webots: 2 gols, duas transições automáticas e terceira rodada iniciada.")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
