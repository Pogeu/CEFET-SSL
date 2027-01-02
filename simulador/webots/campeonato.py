"""Bateria Webots 6×6 com retomada por manifesto e auditoria integral."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import random

from .jogo_aberto import panel, report
from .temporada import execute, ROOT

SEEDS = tuple(range(20001, 22501, 100))


def seeds_for(policy):
    # O sorteio da reposição soma o número da rodada à semente base.
    if policy in ("triangulo","triangulo_rl"):
        return tuple(range(40001,65001,1000))
    return SEEDS


def cases(policy):
    return [case for s in seeds_for(policy) for case in panel(policy, s, 300)]


def batch_name(value):
    if not re.fullmatch("[a-z0-9_]{1,32}",value):
        raise argparse.ArgumentTypeError("Use 1 a 32 letras minúsculas sem acento, dígitos ou _")
    return value


def label_for(mode, batch):
    return f"{batch}.{mode}" if batch else mode


def completed(policy, batch=None):
    label = label_for("liga-"+policy,batch)
    found = {}
    for path in (ROOT/"execucoes").glob(f"partida-{label}-*"):
        if not (path/"resumo.json").exists():
            continue
        manifest = json.loads((path/"manifesto.json").read_text())
        case, = manifest["cases"]
        key = case["seed"],case["id"]
        if key in found or case not in cases(policy):
            raise ValueError(f"Caso inesperado ou repetido em {path}")
        found[key] = path
    return found


def interval(diffs):
    """IC percentil de 95% com reamostragem de blocos de quatro jogos."""
    rng = random.Random(7391)
    n = len(diffs)
    values = sorted(sum(rng.choices(diffs,k=n))/(20*n) for _ in range(10000))
    return [values[249],values[9749]]


def audit(paths, policy):
    data = report(paths)
    seeds = seeds_for(policy)
    if set(data["groups"]) != {policy} or len(paths) != 100 or sorted((g["case"]["seed"], g["case"]["id"], g["case"]["seconds"])
            for g in data["games"]) != [(s,i,300) for s in seeds for i in range(4)]:
        raise ValueError("Painel incompleto")
    by_seed = defaultdict(Counter)
    for g in data["games"]:
        c = g["case"]
        for goal in g["goals"]:
            by_seed[c["seed"]][c["policies"][goal["team"]]] += int(goal["aberto"])
    diffs = [by_seed[s][policy] - by_seed[s]["ofensivo"] for s in seeds]
    data.update(complete=True, delta_min=sum(diffs)/500, ci95=interval(diffs), differences=diffs)
    return data


def pilots(check, label="ritmo", batch=None):
    seeds = (31001,) if label == "ritmo" else (32001,33001)
    scenarios = [c for policy in (label,label+"_rl") for s in seeds for c in panel(policy,s,120)]
    label = label_for(label,batch)
    paths = list((ROOT/"execucoes").glob(f"partida-{label}-*"))
    done = [p for p in paths if (p/"resumo.json").exists()]
    existing = [json.loads((p/"resumo.json").read_text())["case"] for p in done]
    if not check:
        todo = [c for c in scenarios if c not in existing]
        with ThreadPoolExecutor(max_workers=2*len(seeds)) as pool:
            done.extend(pool.map(execute,todo,[label]*len(todo)))
    data = report(done)
    if len(done) != len(scenarios) or any(g["case"] not in scenarios for g in data["games"]):
        raise ValueError("Piloto incompleto")
    return dict(data,complete=True)


def run_pending(todo, label, workers):
    """Concluir os demais casos mesmo se um processo terminar sem replay."""
    failed = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        tasks = {pool.submit(execute, c, label): c for c in todo}
        for task in as_completed(tasks):
            case = tasks[task]
            try:
                task.result()
            except Exception as exc:
                key = case["seed"], case["id"]
                print("Falha no caso",key,repr(exc),flush=True)
                failed.append(key)
    if failed:
        raise RuntimeError(f"Casos sem validação, retome a bateria: {sorted(failed)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--politica", choices=["apoio","aprendido","ritmo","ritmo_rl","triangulo","triangulo_rl"],default="apoio")
    parser.add_argument("--processos", type=int, default=8)
    parser.add_argument("--lote",type=batch_name,help="Nome de uma execução independente e retomável")
    parser.add_argument("--conferir", action="store_true")
    parser.add_argument("--pilotos",nargs="?",const="ritmo",choices=("ritmo","triangulo"))
    args = parser.parse_args()
    policy = args.politica
    label = "pilotos-"+args.pilotos if args.pilotos else "liga-"+policy
    out = ROOT/"docs/validacao"/f"{label_for(label,args.lote)}.json"
    check = args.conferir or out.exists()
    if args.pilotos:
        data = pilots(check,args.pilotos,args.lote)
    else:
        found = completed(policy,args.lote)
        todo = [c for c in cases(policy) if (c["seed"],c["id"]) not in found]
        if not check and todo:
            run_pending(todo,label_for(label,args.lote),args.processos)
        paths = list(completed(policy,args.lote).values())
        data = audit(paths,policy)
    if check:
        if json.loads(out.read_text()) != data:
            raise ValueError("Painel divergente")
    else:
        with out.open("x") as file:
            json.dump(data,file,indent=2)
    print(json.dumps(data["groups"],ensure_ascii=False),data.get("ci95",""))


if __name__ == "__main__":
    main()
