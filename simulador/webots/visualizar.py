"""Gera uma página autônoma ou serve somente os replays no IP local escolhido."""
import argparse
import base64
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

from .jogo_aberto import classify
from .analise import MODEL, annotate, heatmap
from .replays import historical

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "execucoes"
TEMPLATE = Path(__file__).with_name("campo.html")
PUBLIC_EVENTS = {"goal", "out", "pass", "shoot", "restart", "possession", "referee", "infraction", "save"}


def catalog(data=DATA, compact=False, routes=None, only=None):
    weights = json.loads(MODEL.read_text())["weights"]
    items = []
    for path in ([only] if only else data.glob("*/jogos.jsonl")):
        directory = path.parent
        if not (directory / "resumo.json").is_file() or not path.resolve().is_relative_to(data):
            continue
        file = directory / "manifesto.json"
        if not file.is_file() or not file.resolve().is_relative_to(data):
            continue
        manifest = json.loads(file.read_text())
        mode = manifest.get("modalidade", manifest.get("suite"))
        if mode == "longa":  # As primeiras gravações guardavam a modalidade só no caminho.
            mode = directory.name.partition("-")[2].partition("-")[0]
        if not mode or (mode == "piloto" and manifest.get("suite") == "longa"):
            continue
        batch, _, mode = mode.rpartition(".")
        commit = manifest.get("git", {}).get("commit")
        legacy = directory.name.partition("-")[0]
        prefix = f"V0.{legacy[2:]}" if legacy.startswith("v0") else "Local"
        if commit:
            prefix = commit[:8] + ("*" if manifest["git"].get("dirty") else "")
        for index,line in enumerate(path.read_text().splitlines()):
            remote = routes is not None and manifest.get("suite") == "longa"
            # O formato compacto grava case, score e events antes de frames e us.
            header, sep, _ = line.partition(',"frames":') if remote else ("","","")
            if sep and ',"events":' in header and ',"score":' in header:
                row = json.loads(header+'}')
                row["frames"] = None
            else:
                row = json.loads(line)
            case = row["case"]
            label = {"exibicao": "Exibição", "rodada": "Partida"}.get(mode, mode.capitalize())
            title = f"{prefix} · {label}"
            if mode == "exibicao" and case.get("check_area"):
                title = f"Exibição · {case['policies']['blue']} × {case['policies']['yellow']}"
            if mode != "exibicao":
                title += f" {case['id']+1}"
            analysis = manifest.get("suite") == "longa" and bool(row["frames"])
            if analysis:
                annotate(row,weights)
            events = [e for e in row["events"] if e["event"] in PUBLIC_EVENTS
                      or (analysis and e["event"] == "loss")]
            category = "Partidas" if manifest.get("suite") == "longa" else "Laboratório"
            if mode == "aberto" or mode.startswith("liga-") or mode in ("ritmo","triangulo"):
                category = "Liga" if mode.startswith("liga-") else "Jogo aberto"
                title = f"{case['policies']['blue']} × {case['policies']['yellow']} · {case['seed']} · {case['id']+1}"
            if batch:
                title += f" · {batch}"
            if manifest.get("suite") == "longa":
                _, goals = classify(row["events"])
                live = {g["tick"] for g in goals if g["aberto"]}
                for event in events:
                    if event["event"] == "goal":
                        event["open"] = event["tick"] in live
            extra = {}
            if analysis:
                extra["heat"] = heatmap(row["frames"])
            if remote:
                key = "/replay/" + hashlib.sha256(f"{directory.name}/{index}".encode()).hexdigest()
                routes[key] = (path,index)
                extra = {"url":key}
                events = [e for e in events if e["event"]=="goal"]
                row["frames"] = None
            elif compact and analysis:
                packed = json.dumps(row["frames"],separators=(",",":"),allow_nan=False).encode()
                extra["packed"] = base64.b64encode(gzip.compress(packed,compresslevel=1,mtime=0)).decode()
                row["frames"] = None
            items.append(dict(**extra,source=category, name=title, seconds=case["seconds"], policies=case["policies"],
                              frames=row["frames"], events=events, score=row["score"],
                              date=path.parent.name.rsplit("-",1)[1][:15]))
    if not items:
        raise ValueError("Nenhum replay concluído")
    return sorted(items, key=lambda r: (r["seconds"], r["date"], sum(r["score"].values())), reverse=True)


def page(routes=None):
    games = catalog(compact=True, routes=routes) + list(historical(ROOT))
    data = json.dumps(games, ensure_ascii=False, separators=(",",":"),allow_nan=False).replace("<", "\\u003c")
    return TEMPLATE.read_text().replace("/*ANALISE*/", TEMPLATE.with_name("mapas.js").read_text()).replace("/*REPLAYS*/", data).encode()


class Handler(BaseHTTPRequestHandler):
    routes = {}

    def do_GET(self):
        url = self.path.split("?")[0]
        if url in ("/", "/index.html"):
            data = page(self.routes)
            media = "text/html"
        elif url in self.routes:
            path,index = self.routes[url]
            if not path.is_file() or not path.resolve().is_relative_to(DATA):
                self.send_error(404)
                return
            item = catalog(only=path)[index]
            data = json.dumps(item, separators=(",",":"),allow_nan=False).encode()
            media = "application/json"
        else:
            self.send_error(404)
            return
        compress = "gzip" in self.headers.get("Accept-Encoding", "")
        if compress:
            data = gzip.compress(data, compresslevel=1)
        self.send_response(200)
        if compress:
            self.send_header("Content-Encoding","gzip")
        self.send_header("Content-Type",media+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self,*args):
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--servir", type=ipaddress.IPv4Address, help="IP de loopback, Tailscale ou LAN")
    parser.add_argument("--porta", type=int, default=8765)
    args = parser.parse_args()
    if args.servir:
        if not any(args.servir in ipaddress.ip_network(net) for net in
                   ["127.0.0.0/8", "100.64.0.0/10", "10.0.0.0/8", "192.168.0.0/16","172.16.0.0/12"]):
            parser.error("Informe o IP privado da interface, sem curinga")
        with ThreadingHTTPServer((str(args.servir),args.porta), Handler) as server:
            print(f"http://{args.servir}:{args.porta}/", flush=True)
            server.serve_forever()
    else:
        file = DATA / datetime.now(timezone.utc).strftime("campo-%Y%m%dT%H%M%S%fZ.html")
        with file.open("xb") as output:
            output.write(page())
        print(file)
