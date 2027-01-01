"""Bateria exploratória de confrontos pareados. Executar com python3 -m simulador.webots.bateria."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from .run import IMAGE, ROOT

DURATION = 16
PROFILES = {"legado": (True, 8.0), "ativo": (False, 8.0), "limitado": (False, 6.5)}
TEAMS = ("blue", "yellow")


def cases() -> dict[str, dict]:
    result = {}
    for profile, (freeze, speed) in PROFILES.items():
        settings = dict(profile=profile, freeze=freeze, shot_speed=speed)
        result[f"{profile}-controle"] = dict(
            **settings, offset=0.0, kickoff="blue", policies=dict.fromkeys(TEAMS, "trained"),
        )
        for offset in (0.0, -0.8, 0.8):
            for planner in TEAMS:
                policies = {t: "planner" if t == planner else "heuristic" for t in TEAMS}
                for kickoff in TEAMS:
                    name = f"{profile}-{offset:+.1f}-{planner}-{kickoff}"
                    result[name] = dict(**settings, offset=offset, kickoff=kickoff, policies=policies)
    return result


def run_trial(directory: Path, name: str, trial: dict, image: str) -> None:
    output = directory / name
    output.mkdir()
    container = f"ssl-{directory.name.lower()}-{name.replace('+', 'p')}"
    command = [
        "docker", "run", "--rm", "--network=none", "--name", container,
        "--volume", f"{ROOT}:/workspace:ro", "--volume", f"{output}:/out:rw",
        "--workdir", "/workspace", "--env", "SSL_BATCH=1", "--env", "SSL_MODE=auto",
        "--env", f"SSL_MAX_SECONDS={DURATION}", "--env", "SSL_REPLAY_PATH=/out/replay.json",
        "--env", "SSL_TRIAL=" + json.dumps(trial, separators=(",", ":")),
        image, "sh", "/workspace/simulador/webots/run-headless.sh",
    ]
    log = output / "console.log"
    with log.open("xb") as stream:
        try:
            subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=180)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "stop", container], timeout=20, check=False)
            raise
    metrics = json.loads((output / "metricas.json").read_text())
    if metrics["exit_reason"] != "time_limit_reached" or abs(metrics["simulated_seconds"] - DURATION) > 0.016:
        raise ValueError(f"Ensaio interrompido em {output}")
    print(f"{name} {metrics['score']}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--caso", choices=cases(), metavar="NOME",
                        help="repete apenas um caso do manifesto, sem agregar a bateria")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    prefix = "repeticao" if args.caso else "duelos"
    directory = ROOT / "execucoes" / f"{prefix}-{stamp}"
    directory.mkdir(parents=True)
    print(directory, flush=True)
    image = subprocess.check_output(["docker", "image", "inspect", IMAGE, "-f", "{{.Id}}"], text=True).strip()
    planned = cases()
    if args.caso:
        planned = {args.caso: planned[args.caso]}
    manifest = dict(image=image, tag=IMAGE, seconds=DURATION, jobs=args.jobs, cases=planned)
    (directory / "manifesto.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks = [pool.submit(run_trial, directory, name, trial, image)
                 for name, trial in manifest["cases"].items()]
        for task in tasks:
            task.result()
    if args.caso:
        print(f"Reanalisar com python3 -m simulador.webots.auditoria {directory.relative_to(ROOT) / args.caso / 'replay.json'}")
    else:
        print(f"Gerar relatório com python3 -m simulador.webots.auditoria {directory.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
