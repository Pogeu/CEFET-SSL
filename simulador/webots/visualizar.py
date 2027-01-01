"""Gera uma página autônoma ou serve somente os replays no IP local escolhido."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "execucoes"
TEMPLATE = Path(__file__).with_name("campo.html")
PUBLIC_EVENTS = {"goal", "out", "pass", "shoot", "restart", "possession", "referee", "infraction", "save"}


def catalog():
    items = []
    for path in DATA.glob("v0[67]-*/jogos.jsonl"):
        if path.parent.name.startswith("v07-piloto-"):
            continue
        if not (path.parent / "resumo.json").is_file() or not path.resolve().is_relative_to(DATA):
            continue
        for line in path.read_text().splitlines():
            row = json.loads(line)
            case = row["case"]
            title = ("V0.7 · Partida " + str(case["id"] + 1) if path.parent.name.startswith("v07-rodada-")
                     else path.parent.name.rsplit("-",1)[0] + " · " + str(case["id"] + 1))
            if path.parent.name.startswith("v07-exibicao-"):
                title = "V0.7 · Exibição"
            events = [e for e in row["events"] if e["event"] in PUBLIC_EVENTS]
            items.append(dict(name=title, seconds=case["seconds"], policies=case["policies"],
                              frames=row["frames"], events=events, score=row["score"],
                              date=path.parent.name.rsplit("-",1)[1][:15]))
    if not items:
        raise ValueError("Nenhum replay concluído")
    return sorted(items, key=lambda r: (sum(r["score"].values())>0, r["seconds"],
                  sum(r["score"].values()), r["date"]), reverse=True)


def page():
    data = json.dumps(catalog(), ensure_ascii=False, separators=(",",":")).replace("<", "\\u003c")
    return TEMPLATE.read_text().replace("/*REPLAYS*/", data).encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] not in ("/", "/index.html"):
            self.send_error(404)
            return
        data = page()
        self.send_response(200)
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
