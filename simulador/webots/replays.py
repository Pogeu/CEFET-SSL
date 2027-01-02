"""Adapta os registros históricos ao relógio de 8 ms do visualizador comum."""
from collections import defaultdict
import json

from .fisica import DT


def sample(seconds, ball, players, ids=None):
    frame = dict(tick=round(seconds/DT, 4), ball=ball, players=players)
    if ids is not None:
        frame["ids"] = ids
    return frame


def clip(source, name, frames, events=None, score=None, teams=("Azul", "Amarelo")):
    return dict(source=source, name=name, seconds=round(frames[-1]["tick"]*DT,3),
                frames=frames, events=events or [], score=score,
                policies=dict(zip(("blue","yellow"), teams)))


def grsim(path):
    for line in path.read_text().splitlines():
        row = json.loads(line)
        frames = [sample(ms/1000, ball, players) for ms,ball,*players in row["amostra"]]
        variant = "com previsão" if row["prever"] else "sem previsão"
        name = f"Formação {row['k']+1} · {variant} · {row['fim']}"
        if "versao" in row:
            name = f"{path.parent.name} · {row['versao']} · {name}"
        yield clip("grSim", name, frames)


def vision(path):
    # Ler somente o literal JSON exportado por recortes.js. Nunca executar JS.
    clips = json.loads(path.read_text().split("=",1)[1].split(";",1)[0])
    for rows in clips:
        start = rows[0][0]
        frames = [sample(t-start,ball,[[x,y] for _,_,x,y in robots],
                         [[color,i] for color,i,_,_ in robots]) for t,ball,robots in rows]
        yield clip("SSL-Vision", f"The Bots × ITAndroids · {start:g} s", frames)


def webots(path):
    row = json.loads(path.read_text())
    if row.get("format") != "cefet-ssl-webots-replay-v1" or not row["frames"]:
        return
    keys = sorted(row["frames"][0]["robots"])
    ids = [[int(k.startswith("yellow")),int(k.split("_")[1])] for k in keys]
    frames = [sample(f["time"],f["ball"],[f["robots"][k] for k in keys],ids)
              for f in row["frames"]]
    names = {"round_started":"restart","goal":"goal","shot":"shoot","pass":"pass"}
    events = [dict(tick=round(e["time"]/DT,4),event=names[e["event"]],
                   team=e.get("team",e.get("kickoff_team")),player=e.get("player_id"))
              for e in row["events"] if e["event"] in names]
    yield clip("Webots clássico", path.parent.name, frames, events, row["score"])


def measurements(path):
    # Não há coordenadas absolutas nesses casos. Mostrar as medições sem inventar trajetórias.
    groups = defaultdict(list)
    for line in path.read_text().splitlines():
        row = json.loads(line)
        groups[row["caso"]].append(dict(tick=row["t"]/1000/DT, values=row))
    for number, frames in groups.items():
        label = frames[0]["values"]["rotulo"]
        yield clip("Domínio", f"{path.parent.name} · {number} · {label}",frames,
                   teams=("Proximidade","Domínio sustentado"))


def historical(root):
    runs = root/"execucoes"
    yield from grsim(root/"treinos.jsonl")
    yield from vision(root/"lances.js")
    for pattern, reader in (("grsim-*/ensaios.jsonl",grsim), ("v04-*/eventos.jsonl",measurements),
                            ("dominio-*/eventos.jsonl",measurements),
                            ("webots-*/replay.json",webots), ("duelos-*/*/replay.json",webots)):
        for path in sorted(runs.glob(pattern)):
            if path.resolve().is_relative_to(runs):
                yield from reader(path)
