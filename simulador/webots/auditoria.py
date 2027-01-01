"""Reconstrói desfechos por lançamento e resume blocos completos de simulação."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median

from .bateria import DURATION, PROFILES, TEAMS, cases


def launches(events: list[dict]) -> list[dict]:
    """Atribui uma única primeira resposta a cada passe ou chute na rodada."""
    actions = []
    pending = None
    for e in events:
        kind = e["event"]
        if pending is not None:
            if e["round"] != pending["round"] or kind in ("pass", "shot", "round_started", "ball_out"):
                pending["outcome"] = "out" if kind == "ball_out" else "unresolved"
                pending = None
            elif kind == "keeper_command" and e["team"] != pending["team"]:
                pending["commands"] += 1
            elif kind in ("goal", "possession"):
                pending["elapsed_ms"] = round(1000 * (e["time"] - pending["time"]))
                if kind == "goal":
                    pending["outcome"] = "goal" if e["team"] == pending["team"] else "own_goal"
                elif e["team"] != pending["team"]:
                    pending["outcome"] = "intercepted"
                elif e["player_id"] == pending["player_id"]:
                    pending["outcome"] = "self"
                else:
                    pending["outcome"] = "teammate"
                    pending["actual_receiver"] = e["player_id"]
                pending = None
        if kind in ("shot", "pass"):
            pending = dict(e, outcome="unresolved", commands=0)
            actions.append(pending)
    return actions


def metrics(actions: list[dict]) -> dict:
    passes = [a for a in actions if a["event"] == "pass"]
    shots = [a for a in actions if a["event"] == "shot"]
    times = [a["elapsed_ms"] for a in shots if a["outcome"] == "goal"]
    counts = Counter(a["outcome"] for a in passes)
    return {
        "passes": len(passes), "received": counts["teammate"],
        "self": counts["self"], "intercepted": counts["intercepted"],
        "out": counts["out"], "unresolved": counts["unresolved"],
        "other": len(passes) - sum(counts[k] for k in ("teammate", "self", "intercepted", "out", "unresolved")),
        "addressed": sum(a.get("receiver_id") is not None for a in passes),
        "intended": sum(a.get("receiver_id") is not None and a.get("receiver_id") == a.get("actual_receiver")
                        for a in passes),
        "shots": len(shots), "goals_from_shots": len(times),
        "fast_goals": sum(t < 350 for t in times),
        "shots_with_response": sum(a["commands"] > 0 for a in shots),
        "keeper_commands": sum(a["commands"] for a in shots),
        "min_ms": min(times, default=None), "median_ms": median(times) if times else None,
        "max_ms": max(times, default=None),
    }


def read_events(path: Path) -> list[dict]:
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return json.loads(path.read_text())["events"]


def audit_file(path: Path) -> dict:
    """Distingue a ausência de telemetria no histórico de um zero observado."""
    events = read_events(path)
    result = metrics(launches(events))
    if path.suffix == ".jsonl" or not json.loads(path.read_text()).get("trial"):
        result["shots_with_response"] = result["keeper_commands"] = None
    if not any(e["event"] == "pass" and "receiver_id" in e for e in events):
        result["addressed"] = result["intended"] = None
    return result


def validate(directory: Path, trial: dict) -> dict:
    replay = json.loads((directory / "replay.json").read_text())
    meta = json.loads((directory / "metricas.json").read_text())
    events = replay["events"]
    totals = Counter(e["event"] for e in events)
    if (replay["trial"] != trial or replay["exit_reason"] != "time_limit_reached"
            or meta["exit_reason"] != replay["exit_reason"]
            or not math.isclose(meta["simulated_seconds"], DURATION, abs_tol=0.016)
            or not events or events[0]["event"] != "round_started"
            or events[0]["kickoff_team"] != trial["kickoff"]
            or not replay["frames"] or replay["frames"][-1]["time"] < DURATION - 0.12
            or len(replay["step_us"]) != DURATION * 1000 // 16 - 1
            or any(type(v) is not int or v < 0 for v in replay["step_us"])
            or any(b["time"] < a["time"] for a, b in zip(events, events[1:]))):
        raise ValueError(f"Configuração, ordem ou duração inválida em {directory}")
    for key, event in (("shots", "shot"), ("goals", "goal"), ("passes", "pass"),
                       ("rounds_started", "round_started")):
        if not totals[event] == meta[key] == replay[key]:
            raise ValueError(f"{key} diverge do replay em {directory}")
    for team in TEAMS:
        goals = sum(e["event"] == "goal" and e["team"] == team for e in events)
        if not goals == replay["score"][team] == meta["score"][team]:
            raise ValueError(f"Placar divergente em {directory}")
    return replay


def summarize(directory: Path) -> list[dict]:
    manifest = json.loads((directory / "manifesto.json").read_text())
    if manifest["seconds"] != DURATION or manifest["cases"] != cases():
        raise ValueError("Manifesto incompatível com o protocolo")
    rows = []
    for name, trial in manifest["cases"].items():
        replay = validate(directory / name, trial)
        actions = launches(replay["events"])
        costs = sorted(replay["step_us"])
        for team in TEAMS:
            other = "yellow" if team == "blue" else "blue"
            rows.append(dict(
                case=name, profile=trial["profile"], offset=trial["offset"],
                team=team, policy=trial["policies"][team], kickoff=trial["kickoff"] == team,
                goals=replay["score"][team], conceded=replay["score"][other],
                cycle_p95_us=costs[math.ceil(0.95 * len(costs)) - 1],
                **metrics([a for a in actions if a["team"] == team]),
            ))
    return rows


def timing(directory: Path) -> dict:
    """Agrupa ciclos uma vez por episódio, inclusive ciclos de pausa após gol."""
    groups = {"duelos": [], "controles": []}
    for name in cases():
        group = "controles" if name.endswith("-controle") else "duelos"
        groups[group].extend(json.loads((directory / name / "replay.json").read_text())["step_us"])
    result = {}
    for group, samples in groups.items():
        samples.sort()
        result[group] = dict(cycles=len(samples), over_16ms=sum(s > 16000 for s in samples),
                             **{f"p{q}_us": samples[math.ceil(q * len(samples) / 100) - 1]
                                for q in (50, 95, 99)})
    return result


def report(directory: Path) -> None:
    rows = summarize(directory)
    lines = [
        "# Webots · duelos de 16 s",
        "",
        "O saldo por posição é a média do planejador menos a heurística nas quatro combinações de cor e saída. "
        "Os controles usam a política treinada nas duas cores. São exercícios determinísticos.",
        "",
        "| Perfil | Saldo y=0 | Saldo y=−0,8 | Saldo y=+0,8 | V/E/D do planejador |",
        "|---|---:|---:|---:|---:|",
    ]
    for profile in PROFILES:
        group = [r for r in rows if r["profile"] == profile and r["policy"] == "planner"]
        delta = [r["goals"] - r["conceded"] for r in group]
        blocks = [sum(r["goals"] - r["conceded"] for r in group if r["offset"] == y) / 4
                  for y in (0.0, -0.8, 0.8)]
        results = [sum(d > 0 for d in delta), delta.count(0), sum(d < 0 for d in delta)]
        lines.append(f"| {profile} | " + " | ".join(f"{x:+.2f}" for x in blocks)
                     + " | " + "/".join(map(str, results)) + " |")
    lines += [
        "",
        "| Perfil | Política | Gols no placar | Chutes | Gols rápidos | Chutes com reação | Comandos | Recebidos / tentados | No destinatário / indicados |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for profile in PROFILES:
        for policy in ("planner", "heuristic", "trained"):
            group = [r for r in rows if r["profile"] == profile and r["policy"] == policy]
            def total(key: str) -> int:
                return sum(r[key] for r in group)
            lines.append(
                f"| {profile} | {policy} | {total('goals')} | {total('shots')} | {total('fast_goals')} "
                f"| {total('shots_with_response')} | {total('keeper_commands')} "
                f"| {total('received')}/{total('passes')} | {total('intended')}/{total('addressed')} |"
            )
    lines += [
        "", "Gols rápidos ocorreram em menos de 350 ms após o chute. Reação indica ordem de movimento "
        "ao goleiro adversário durante a trava. Recebido significa posse atribuída a outro aliado. "
        "0/0 indica que não houve tentativas elegíveis.",
        "", "O CSV traz uma linha por equipe e episódio. O p95 em microssegundos mede a rotina do "
        "controlador dos dois times, exclui o avanço do Webots e se repete nas duas linhas.",
        "", "O relógio, a geometria e a posse são do protótipo. Consulte o protocolo e o diário antes de interpretar.",
    ]
    csv_path = directory / "duelos.csv"
    md_path = directory / "relatorio.md"
    if csv_path.exists() or md_path.exists():
        raise FileExistsError("Relatório já existe. Use --conferir para reanalisar os replays.")
    with csv_path.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with md_path.open("x", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")
    print(md_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--conferir", action="store_true", help="recalcula o CSV sem escrever arquivos")
    args = parser.parse_args()
    if args.path.is_file():
        print(json.dumps(audit_file(args.path), indent=2))
    elif args.conferir:
        rows = summarize(args.path)
        with (args.path / "duelos.csv").open(newline="", encoding="utf-8") as file:
            existing = list(csv.DictReader(file))
        if existing != [{k: str(v) if v is not None else "" for k, v in row.items()} for row in rows]:
            raise ValueError("O resumo diverge dos replays")
        print(f"{len(rows) // 2} episódios conferidos")
        print(json.dumps(timing(args.path), indent=2))
    else:
        report(args.path)


if __name__ == "__main__":
    main()
