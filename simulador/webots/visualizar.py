"""Gera uma página autônoma ou serve somente os replays no IP local escolhido."""
import argparse
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
from datetime import datetime, timezone

from .jogo_aberto import classify
from .replays import historical

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "execucoes"
TEMPLATE = Path(__file__).with_name("campo.html")
PUBLIC_EVENTS = {"goal", "out", "pass", "shoot", "restart", "possession", "referee", "infraction", "save"}


def catalog(data=DATA):
    items = []
    for path in data.glob("*/jogos.jsonl"):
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
        commit = manifest.get("git", {}).get("commit")
        legacy = directory.name.partition("-")[0]
        prefix = f"V0.{legacy[2:]}" if legacy.startswith("v0") else "Local"
        if commit:
            prefix = commit[:8] + ("*" if manifest["git"].get("dirty") else "")
        for line in path.read_text().splitlines():
            row = json.loads(line)
            case = row["case"]
            label = {"exibicao": "Exibição", "rodada": "Partida"}.get(mode, mode.capitalize())
            title = f"{prefix} · {label}"
            if mode == "exibicao" and case.get("check_area"):
                title = f"Exibição · {case['policies']['blue']} × {case['policies']['yellow']}"
            if mode != "exibicao":
                title += f" {case['id']+1}"
            events = [e for e in row["events"] if e["event"] in PUBLIC_EVENTS]
            category = "Partidas" if manifest.get("suite") == "longa" else "Laboratório"
            if mode == "aberto":
                category = "Jogo aberto"
                title = f"{case['policies']['blue']} × {case['policies']['yellow']} · {case['seed']} · {case['id']+1}"
            if manifest.get("suite") == "longa":
                _, goals = classify(row["events"])
                live = {g["tick"] for g in goals if g["aberto"]}
                for event in events:
                    if event["event"] == "goal":
                        event["open"] = event["tick"] in live
            items.append(dict(source=category, name=title, seconds=case["seconds"], policies=case["policies"],
                              frames=row["frames"], events=events, score=row["score"],
                              date=path.parent.name.rsplit("-",1)[1][:15]))
    if not items:
        raise ValueError("Nenhum replay concluído")
    return sorted(items, key=lambda r: (r["seconds"], r["date"], sum(r["score"].values())), reverse=True)


def page():
    games = catalog() + list(historical(ROOT))
    data = json.dumps(games, ensure_ascii=False, separators=(",",":"),allow_nan=False).replace("<", "\\u003c")
    return TEMPLATE.read_text().replace("/*REPLAYS*/", data).encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] not in ("/", "/index.html"):
            self.send_error(404)
            return
        data = page()
        compress = "gzip" in self.headers.get("Accept-Encoding", "")
        if compress:
            data = gzip.compress(data, compresslevel=1)
        self.send_response(200)
        if compress:
            self.send_header("Content-Encoding","gzip")
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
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
