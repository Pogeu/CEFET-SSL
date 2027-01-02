"""Executa jogos isolados no Webots com o SSL Game Controller em modo CI."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from simulador.proveniencia import revision
from .fisica import DT, boundary
from .arbitro import controller_container
from .laboratorio import COMMAND, IMAGE, ROOT
from .jogo import STEP, TEAMS, against


def schedule(seconds):
    a, b = "ofensivo", "progressivo"
    pairs = [(a,b,k) for k in TEAMS] + [(b,a,k) for k in TEAMS] + [(a,a,"blue"), (b,b,"blue")]
    return [dict(id=i, seconds=seconds, kickoff=k, offset=0., brake=True, seed=707,
                 policies=dict(blue=x, yellow=y)) for i,(x,y,k) in enumerate(pairs)]


def summarize(case, row):
    n = case["seconds"]*STEP
    if row["case"] != case or len(row["us"]) != n or [
            f["tick"] for f in row["frames"]] != list(range(0,n,10)):
        raise ValueError("Partida truncada ou caso incorreto")
    goals = dict.fromkeys(TEAMS, 0)
    reasons = Counter()
    pending = case["kickoff"]
    counts = {t: Counter() for t in TEAMS}
    commands = []
    expected = ["HALT", "STOP", "PREPARE_KICKOFF_"+pending.upper(), "NORMAL_START"]
    spot_team = pending
    for e in row["events"]:
        kind, team = e["event"], e.get("team")
        if kind == "referee":
            if e["request"] and not e["request"].startswith("GOAL_") and e["request"] != e["reply"]:
                raise ValueError("Comando não confirmado")
            if e["request"]:
                commands.append(e["request"])
        elif kind == "placement":
            if team != spot_team or pending or commands != expected:
                raise ValueError("Reposição sem sequência autorizada pelo GC")
            spot_team = None
        elif kind == "restart":
            if team != pending:
                raise ValueError("Reposição divergente")
            pending = None
        elif kind in ("goal","out","infraction"):
            if pending or spot_team or team not in TEAMS:
                raise ValueError("Interrupção inválida")
            pending = ("yellow" if e["after"][0] > 0 else "blue") if e.get("reason") == "parada_area" else against(team)
            if e.get("restart", pending) != pending:
                raise ValueError("Equipe de cobrança divergente")
            spot_team = pending
            if kind == "goal":
                if boundary(e["before"], e["after"]) != team:
                    raise ValueError("Gol sem cruzamento")
                goals[team] += 1
                expected.extend(["GOAL_"+team.upper(), "STOP", "PREPARE_KICKOFF_"+pending.upper(), "NORMAL_START"])
            else:
                reasons[e["reason"]] += 1
                expected.extend(["STOP", "STOP", "DIRECT_FREE_"+pending.upper()])
        if team and kind in ("goal","shoot","pass","loss","infraction","possession"):
            counts[team][kind] += 1
    final = row["events"][-1]
    if (pending or spot_team or commands != expected + ["HALT"] or goals != row["score"]
            or final.get("reply") != "HALT" or final.get("score") != list(goals.values())):
        raise ValueError("Divergência no placar ou nos reinícios")
    return dict(case=case, score=goals, counts=counts, restarts=reasons,
                cycle_p95_us=sorted(row["us"])[int(.95*n)])


def audit(path, create=False):
    case, = json.loads((path/"manifesto.json").read_text())["cases"]
    summary = summarize(case, json.loads((path/"jogos.jsonl").read_text()))
    file = path/"resumo.json"
    if create:
        with file.open("x") as out:
            print(json.dumps(summary, indent=2), file=out)
    elif json.loads(file.read_text()) != summary:
        raise ValueError("Resumo divergente")
    print(path.name, summary["score"], summary["counts"], summary["restarts"], flush=True)


def execute(case, label):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT/"execucoes"/f"partida-{label}-{case['id']+1}-{stamp}"
    path.mkdir(parents=True)
    print(path.name, flush=True)
    image = subprocess.check_output(["docker","image","inspect",IMAGE,"-f","{{.Id}}"],text=True).strip()
    manifest = dict(suite="longa", official=True, image=image, step=DT, cases=[case],
                    modalidade=label, git=revision())
    (path/"manifesto.json").write_text(json.dumps(manifest,indent=2)+"\n")
    container = "ssl-"+path.name.lower()
    with controller_container() as gc, (path/"console.log").open("xb") as log:
        cmd = ["docker","run","--rm","--name",container,"--network","container:"+gc,
               "-v",f"{ROOT}:/workspace:ro","-v",f"{path}:/out:rw","-w","/workspace",image,"sh","-c",COMMAND]
        try:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=max(300,case["seconds"]*6))
        except subprocess.TimeoutExpired:
            subprocess.run(["docker","stop",container], check=False, timeout=30)
            raise
    if not (path/"concluido").exists():
        raise RuntimeError(f"Verifique {path}/console.log")
    audit(path, create=True)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--conferir", type=Path, nargs="+")
    mode.add_argument("--piloto", type=int, choices=range(1,7))
    mode.add_argument("--rodada", action="store_true")
    mode.add_argument("--exibicao", action="store_true", help="Partida livre, sem alterar o protocolo da rodada")
    policies = ("ofensivo","progressivo","coletivo","combinacao","infiltracao","vertical","corredor","apoio","aprendido","ritmo","ritmo_rl","triangulo","triangulo_rl")
    parser.add_argument("--azul",choices=policies)
    parser.add_argument("--amarelo",choices=policies)
    parser.add_argument("--semente",type=int)
    parser.add_argument("--segundos",type=int, default=120)
    args = parser.parse_args()
    if not args.exibicao and any(v is not None for v in (args.azul,args.amarelo,args.semente)):
        parser.error("Use --exibicao para escolher políticas e semente")
    if args.conferir:
        for path in args.conferir:
            audit(path)
        return
    if args.segundos <= 0:
        parser.error("Duração inválida")
    cases = schedule(args.segundos)
    if args.piloto:
        execute(cases[args.piloto-1], "piloto")
    elif args.exibicao:
        seed = 1707 if args.semente is None else args.semente
        case = dict(cases[4], seed=seed, id=0)
        if args.azul or args.amarelo:
            case.update(policies=dict(blue=args.azul or "ofensivo",yellow=args.amarelo or "ofensivo"),
                        check_area=True)
        execute(case, "exibicao")
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(execute, cases, ["rodada"]*len(cases)))


if __name__ == "__main__":
    main()
