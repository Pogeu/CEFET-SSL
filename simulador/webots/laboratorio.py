"""Executa e audita os ensaios no mundo de laboratório do Webots."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import nullcontext
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from simulador.proveniencia import revision
from .fisica import COVERAGE, DT, KEEPERS
from .run import IMAGE, ROOT

COMMAND = """
set -eu
Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp -ac >/tmp/x.log 2>&1 &
export DISPLAY=:99
for n in $(seq 1 50); do
  if [ -S /tmp/.X11-unix/X99 ]; then break; fi
  sleep .1
done
exec webots --batch --stdout --stderr --no-rendering --mode=fast /workspace/simulador/webots/worlds/laboratorio.wbt
"""


def shots(extra=False):
    result = []
    scenarios = [("frontal", 2.3, 0., .34), ("diagonal", 2., 1.2, -.26),
                 ("curto", 3.45, .55, .06), ("lateral", 3.928, 2.613, .43),
                 ("fora", 2.3, .25, .84)]
    if extra:
        scenarios.extend([("agudo1", 3.82, 2.52, .38), ("agudo2", 3.69, 2.14, .36),
                          ("agudo3", 3.95, 2.7, .32), ("frontal2", 2.95, 0., -.19)])
    for name, x, y, aim in scenarios:
        for side in (1, -1):
            for sign in (1, -1):
                for speed in (4.5, 6.3):
                    result.append(dict(id=len(result), geometry=name, start=[side*x, sign*y],
                                       side=side, target=sign*aim, speed=speed))
    return result


def summarize_shots(path, extra=False):
    modes = COVERAGE if extra else KEEPERS
    cases = shots(extra)
    rolls = json.loads((path / "rolagem.json").read_text())
    if [r["speed"] for r in rolls] != [1., 3., 6.3] or any(len(r["frames"]) != 100 for r in rolls):
        raise ValueError("Rolagens incompletas")
    rows = [json.loads(line) for line in (path / "defesas.jsonl").read_text().splitlines()]
    by_id = {(r["case"], r["mode"]): r for r in rows}
    expected = {(c["id"], m) for c in cases for m in modes}
    if set(by_id) != expected or len(expected) != len(rows):
        raise ValueError("Ensaios ausentes ou duplicados")
    report = {"rolling_error_mm": [round(1000*(r["displacement"]-r["expected"]), 3) for r in rolls]}
    goals = ("blue", "yellow")
    for m in modes:
        group = [r for r in rows if r["mode"] == m]
        eligible = [r for r in group if by_id[r["case"], "ausente"]["outcome"] in goals]
        saves = [r for r in eligible if r["contact"] is not None and r["outcome"] in ("em_campo", "out")]
        report[m] = dict(on_target=len(eligible), outcomes=dict(Counter(r["outcome"] for r in group)),
                         saves=len(saves), by_geometry=dict(Counter(cases[r["case"]]["geometry"] for r in saves)),
                         rebounds=sum(r["rebound"] is not None for r in saves),
                         retained=sum(r["recovery"] is not None and r["recovery"]-r["contact"] <= 1. for r in saves),
                         goals_after_contact=sum(r["outcome"] in goals and r["contact"] is not None for r in group),
                         peak_m_s=round(max(r["peak"] for r in group), 4))
    return report


def audit(path: Path, *, create=False):
    manifest = json.loads((path / "manifesto.json").read_text())
    if manifest["step"] != DT or manifest["official"] != (manifest["suite"] == "arbitro"):
        raise ValueError("Passo ou modo de arbitragem divergente")
    if manifest["suite"] in ("fisica", "cobertura"):
        extra = manifest["suite"] == "cobertura"
        if manifest["cases"] != shots(extra):
            raise ValueError("Condições diferentes do protocolo")
        result = summarize_shots(path, extra)
    elif manifest["suite"] == "recepcao":
        from .recepcao import summarize
        result = summarize(path, manifest)
    else:
        from .jogo import summarize
        result = summarize(path, manifest)
    report = path / "resumo.json"
    if report.exists():
        if result != json.loads(report.read_text()):
            raise ValueError("Resumo não coincide com os replays")
    elif create:
        with report.open("x") as file:
            file.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    else:
        raise FileNotFoundError("Sem resumo salvo para comparar")
    print(json.dumps(result, ensure_ascii=False))


def execute(suite, official=False):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT / "execucoes" / f"laboratorio-{suite}-{stamp}"
    path.mkdir(parents=True)
    print(path.relative_to(ROOT), flush=True)
    image = subprocess.check_output(["docker", "image", "inspect", IMAGE, "-f", "{{.Id}}"], text=True).strip()
    context = nullcontext()
    if official:
        from .arbitro import controller_container
        context = controller_container()
    if suite in ("fisica", "cobertura"):
        cases = shots(suite == "cobertura")
    elif suite == "recepcao":
        from .recepcao import trials
        cases = trials()
    else:
        from .jogo import matches
        cases = matches(suite)
    manifest = dict(suite=suite, official=official, image=image, step=DT, cases=cases, git=revision())
    (path / "manifesto.json").write_text(json.dumps(manifest, indent=2) + "\n")
    container = "ssl-" + path.name.lower()
    with context as gc, (path / "console.log").open("xb") as log:
        network = "container:" + gc if gc else "none"
        command = ["docker", "run", "--rm", "--name", container, "--network", network,
                   "-v", f"{ROOT}:/workspace:ro", "-v", f"{path}:/out:rw",
                   "-w", "/workspace", image, "sh", "-c", COMMAND]
        try:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "stop", container], check=False, timeout=30)
            raise
    if not (path / "concluido").exists():
        raise RuntimeError(f"Execução interrompida. Consulte {path}/console.log")
    audit(path, create=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["fisica", "cobertura", "recepcao", "piloto", "duelos",
                                            "transicao", "aproximacao", "arbitro", "reserva",
                                            "reserva-freio"], default="fisica")
    parser.add_argument("--conferir", type=Path)
    args = parser.parse_args()
    if args.conferir:
        audit(args.conferir)
    else:
        execute(args.suite, args.suite == "arbitro")


if __name__ == "__main__":
    main()
