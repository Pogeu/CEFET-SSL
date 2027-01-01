#!/usr/bin/env python3
"""Compara autojogos. Para o confronto direto, use simulador.webots.bateria."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from simulador.webots.auditoria import launches, metrics as launch_metrics, read_events

RUNNER = ROOT / "simulador" / "webots" / "run.py"
METRICS = (
    ("goals", "Gols"),
    ("shots", "Chutes"),
    ("passes", "Passes tentados"),
    ("received", "Recepções por outro aliado"),
    ("self", "Recuperações pelo passador"),
    ("intercepted", "Passes interceptados"),
    ("possession_changes", "Aquisições de posse"),
    ("rounds_started", "Rodadas iniciadas"),
    ("goals_per_minute", "Gols por minuto"),
    ("goal_conversion", "Conversão de chutes"),
)


def make_output_dir() -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = ROOT / "execucoes" / f"comparacao-webots-{stamp}"
    candidate = base
    suffix = 1
    while True:
        try:
            candidate.mkdir(parents=True, exist_ok=False)
            return candidate
        except FileExistsError:
            candidate = base.with_name(f"{base.name}-{suffix}")
            suffix += 1


def run_policy(policy: str, seconds: float, output_dir: Path) -> dict:
    command = [
        sys.executable,
        str(RUNNER),
        "--mode",
        "auto",
        "--policy-mode",
        policy,
        "--max-seconds",
        str(seconds),
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    log_path = output_dir / f"{policy}.log"
    log_path.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"Execução {policy} terminou com código {result.returncode}; veja {log_path}")

    replay_line = next((line for line in result.stdout.splitlines() if line.startswith("Replay: ")), None)
    if replay_line is None:
        raise RuntimeError(f"Runner não informou o replay da política {policy}; veja {log_path}")
    replay_path = Path(replay_line.removeprefix("Replay: ").strip())
    metrics_path = replay_path.with_name("metricas.json")
    if not metrics_path.is_file():
        raise RuntimeError(f"Métricas ausentes em {metrics_path}; veja {log_path}")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    audit = launch_metrics(launches(read_events(replay_path)))
    if audit["passes"] != metrics["passes"]:
        raise ValueError("Divergência entre o total de passes e os eventos")
    metrics.update({key: audit[key] for key in ("received", "self", "intercepted")})
    return {
        "policy_mode": policy,
        "replay": str(replay_path.relative_to(ROOT)),
        "metrics_file": str(metrics_path.relative_to(ROOT)),
        "metrics": metrics,
    }


def comparison_document(seconds: float, runs: list[dict], output_dir: Path,
                        baseline_name: str, candidate_name: str) -> dict:
    baseline, candidate = runs
    delta = {
        key: candidate["metrics"].get(key, 0) - baseline["metrics"].get(key, 0)
        for key, _ in METRICS
    }
    return {
        "format": "cefet-ssl-webots-comparison-v2",
        "simulator": "Webots R2027a",
        "mode": "auto",
        "baseline_policy": baseline_name,
        "candidate_policy": candidate_name,
        "simulated_seconds_limit": seconds,
        "randomness": "none; both policies start from the same deterministic scene",
        "runs": runs,
        "delta_candidate_minus_baseline": delta,
        "output_directory": str(output_dir.relative_to(ROOT)),
    }


def render_report(comparison: dict) -> str:
    baseline, candidate = comparison["runs"]
    baseline_name = comparison["baseline_policy"]
    candidate_name = comparison["candidate_policy"]
    lines = [
        f"# Webots: {candidate_name} versus {baseline_name}",
        "",
        f"Limite por execução: {comparison['simulated_seconds_limit']:g} s simulados.",
        "Cada política joga contra si mesma na mesma cena determinística. "
        "Recepção é a primeira posse de outro aliado após o passe na mesma rodada.",
        "",
        f"| Métrica | {baseline_name} | {candidate_name} | Diferença ({candidate_name} − {baseline_name}) |",
        "|---|---:|---:|---:|",
    ]
    for key, label in METRICS:
        before = baseline["metrics"].get(key, 0)
        after = candidate["metrics"].get(key, 0)
        delta = comparison["delta_candidate_minus_baseline"][key]
        lines.append(f"| {label} | {before} | {after} | {delta:+} |")
    lines.extend(
        [
            "",
            "## Replays",
            "",
            f"- {baseline_name}: `{baseline['replay']}`",
            f"- {candidate_name}: `{candidate['replay']}`",
            "",
            "Este par verifica repetibilidade e diferenças nesta cena. Um par de execuções não permite generalizar desempenho para partidas completas ou outras formações.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=30.0, help="limite de tempo simulado em cada execução")
    parser.add_argument("--baseline", choices=("heuristic", "trained", "planner"), default="heuristic")
    parser.add_argument("--candidate", choices=("heuristic", "trained", "planner"), default="trained")
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("--seconds precisa ser maior que zero.")
    if args.baseline == args.candidate:
        parser.error("--baseline e --candidate precisam ser diferentes.")

    output_dir = make_output_dir()
    runs: list[dict] = []
    try:
        for policy in (args.baseline, args.candidate):
            print(f"Executando política {policy} por até {args.seconds:g} s simulados...")
            runs.append(run_policy(policy, args.seconds, output_dir))
    except (OSError, RuntimeError, ValueError) as error:
        partial = {
            "format": "cefet-ssl-webots-comparison-v1",
            "status": "incomplete",
            "error": str(error),
            "completed_runs": runs,
            "simulated_seconds_limit": args.seconds,
        }
        (output_dir / "comparacao.json").write_text(
            json.dumps(partial, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Comparação incompleta. Artefatos preservados em {output_dir}", file=sys.stderr)
        return 1

    comparison = comparison_document(args.seconds, runs, output_dir,
                                     args.baseline, args.candidate)
    (output_dir / "comparacao.json").write_text(
        json.dumps(comparison, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "relatorio.md").write_text(render_report(comparison), encoding="utf-8")
    print(render_report(comparison))
    print(f"Artefatos da comparação: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
