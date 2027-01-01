"""Previsão fora dos três recortes históricos. Usa o decodificador Protobuf do projeto."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "dados/The-Bots-ITAndroids.prefixo.gz"
HORIZONS = (100, 240, 400, 600)
WINDOW = 6000
EXCLUDED = {12000, 18000, 126000}
JUMP = 10.0  # mm/ms = m/s. Limiar diagnóstico, não rótulo da liga.


def read_log() -> list[dict]:
    data = subprocess.check_output(["node", "recortes.js", str(LOG), "--bolas-jsonl"], cwd=ROOT)
    return [json.loads(line) for line in data.splitlines()]


def forecast_data(frames: list[dict]) -> tuple[dict, dict, list[int]]:
    rows = {h: [] for h in HORIZONS}
    jumps = []
    windows = {}
    for start in range(0, frames[-1]["ms"] - WINDOW + 1, WINDOW):
        if start in EXCLUDED:
            continue
        clip = [f for f in frames if start <= f["ms"] < start + WINDOW]
        positions = [(f["ms"], f["bolas"][0]["x"], f["bolas"][0]["y"]) for f in clip]
        over_limit = set()
        for i in range(1, len(clip)):
            t, x, y = positions[i]
            u, a, b = positions[i - 1]
            if math.hypot(x - a, y - b) > JUMP * (t - u):
                over_limit.add(i)
                jumps.append(t)
        windows[start] = 0
        for i in range(2, len(clip)):
            t, x, y = positions[i]
            u, a, b = positions[i - 2]
            if not 0 < t - u <= 150:
                continue
            vx, vy = (x - a) / (t - u), (y - b) / (t - u)
            if not 0.4 <= math.hypot(vx, vy) <= 7:
                continue
            future = {h: next((p for p in positions[i+1:] if h <= p[0] - t <= h + 60), None)
                      for h in HORIZONS}
            if None in future.values():
                continue
            windows[start] += 1
            for h, (target, tx, ty) in future.items():
                dt = target - t
                rows[h].append(dict(window=start, dt=dt, vx=vx, vy=vy, dx=tx-x, dy=ty-y,
                                    base=math.hypot(tx-x, ty-y),
                                    linear=math.hypot(tx-x-vx*dt, ty-y-vy*dt),
                                    suspect=i in over_limit or i-1 in over_limit))
    return rows, windows, jumps


def evaluate(frames: list[dict]) -> dict:
    rows, windows, jumps = forecast_data(frames)
    summary = []
    for h, samples in rows.items():
        if not samples:
            raise ValueError(f"Sem amostras para {h} ms")
        errors = sorted(r["linear"] for r in samples)
        wins = sum(sum(r["linear"] - r["base"] for r in samples if r["window"] == start) < 0
                   for start in windows)
        summary.append(dict(horizon=h, n=len(samples), mean_dt=round(statistics.mean(r["dt"] for r in samples), 1),
                            base_mm=round(statistics.mean(r["base"] for r in samples), 1),
                            linear_mm=round(statistics.mean(errors), 1),
                            median_mm=round(statistics.median(errors), 1),
                            p90_mm=round(errors[math.ceil(0.90 * len(errors))-1], 1),
                            windows_improved=wins,
                            suspect_history=sum(r["suspect"] for r in samples)))
    return dict(samples=len(frames), windows=windows, jumps_ms=jumps, summary=summary,
                example=[f for f in frames if 71329 <= f["ms"] <= 71444])


if __name__ == "__main__":
    result = evaluate(read_log())
    result["sha256"] = hashlib.sha256(LOG.read_bytes()).hexdigest()
    print(json.dumps(result, ensure_ascii=False, indent=2))
