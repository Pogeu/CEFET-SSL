"""Calibra a extrapolação da bola e mede CPU/CUDA. Ver PROTOCOLO_GPU.md."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import time

import torch

from .validar_previsao import HORIZONS, LOG, forecast_data, read_log

SPLIT_MS = 108000
REPEATS = 15
WARMUP = 3


def tensor(rows: list[dict]) -> torch.Tensor:
    # mm/ms = m/s. Deslocamentos observados em metros e tempos em segundos.
    return torch.tensor([[r["vx"], r["vy"], r["dx"] / 1000, r["dy"] / 1000, r["dt"] / 1000]
                         for r in rows], dtype=torch.float32)


def grid(size: int) -> torch.Tensor:
    if size == 1:
        return torch.tensor([[1., 0.]], dtype=torch.float32)
    return torch.cartesian_prod(torch.linspace(0, 1.5, size), torch.linspace(0, 4., size))


def errors(samples: torch.Tensor, params: torch.Tensor) -> torch.Tensor:
    """Erro médio por par (multiplicador da velocidade, desaceleração), em m."""
    vx, vy, dx, dy, dt = samples.unbind(1)
    speed = (vx.square() + vy.square()).sqrt()
    k, drag = params.T.unsqueeze(-1).unbind(0)
    initial = k * speed
    # A seleção de origens exclui velocidade zero. Se a = 0 não há parada.
    stop = torch.where(drag > 0, initial / drag.clamp_min(1e-12), torch.inf)
    t = torch.minimum(dt, stop)
    distance = (initial - drag * t * 0.5) * t
    ex = (vx / speed) * distance - dx
    ey = (vy / speed) * distance - dy
    return (ex.square() + ey.square()).sqrt().mean(dim=1)


def measure(data: torch.Tensor, params: torch.Tensor, device: str) -> tuple[torch.Tensor, dict]:
    if device == "cuda":
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    times = []
    for rep in range(-WARMUP, REPEATS):
        start = time.perf_counter_ns()
        out = errors(data.to(device), params.to(device)).cpu()
        if device == "cuda":
            torch.cuda.synchronize()
        if rep >= 0:
            times.append((time.perf_counter_ns() - start) / 1000)
    return out, dict(median_us=statistics.median(times),
                     p95_us=sorted(times)[math.ceil(0.95 * len(times)) - 1],
                     peak_cuda_bytes=torch.cuda.max_memory_allocated() if device == "cuda" else None,
                     times_us=times)


@torch.inference_mode()
def experiment(cuda: bool) -> dict:
    if cuda and not torch.cuda.is_available():
        raise RuntimeError("CUDA indisponível. Para reproduzir apenas o ajuste use --cpu.")
    rows, windows, _ = forecast_data(read_log())
    train = tensor([r for h in HORIZONS for r in rows[h] if r["window"] < SPLIT_MS])
    info = dict(torch=torch.__version__, python=platform.python_version(),
                gpu=torch.cuda.get_device_name() if cuda else None, cuda=torch.version.cuda if cuda else None,
                sha256=hashlib.sha256(LOG.read_bytes()).hexdigest(), split_ms=SPLIT_MS,
                train_origins=sum(n for t, n in windows.items() if t < SPLIT_MS),
                eval_origins=sum(n for t, n in windows.items() if t >= SPLIT_MS),
                warmup=WARMUP, repeats=REPEATS, tasks=[])
    for size in (1, 33, 129):
        data = train[:1] if size == 1 else train
        params = grid(size)
        runs = {}
        reference = None
        for label in (["cpu1", "cpu8", "cuda"] if cuda else ["cpu1", "cpu8"]):
            torch.set_num_threads(1 if label == "cpu1" else 8)
            scores, stats = measure(data, params, "cuda" if label == "cuda" else "cpu")
            if reference is None:
                reference = scores
            torch.testing.assert_close(scores, reference, rtol=0, atol=1e-5)
            stats["max_delta_mm"] = (scores - reference).abs().max().item() * 1000
            stats["best_index"] = int(scores.argmin())
            runs[label] = stats
        info["tasks"].append(dict(candidates=len(params), observations=len(data), runs=runs))
    # Última grade. Informar o melhor par antes de calcular qualquer erro de avaliação.
    best_index = int(scores.argmin())
    best = params[best_index]
    info["best"] = dict(k=float(best[0]), drag_m_s2=float(best[1]),
                        train_mm=float(scores[best_index]) * 1000)
    test_params = torch.stack([torch.tensor([0., 0.]), torch.tensor([1., 0.]), best])
    evaluation = {}
    for h in HORIZONS:
        part = [r for r in rows[h] if r["window"] >= SPLIT_MS]
        result = errors(tensor(part), test_params) * 1000
        for name, observed in (("base", result[0]), ("linear", result[1])):
            expected = statistics.mean(r[name] for r in part)
            if abs(float(observed) - expected) > 0.01:
                raise ValueError(f"Erro {name} divergente da referência escalar")
        evaluation[h] = dict(zip(("static_mm", "linear_mm", "fit_mm"), result.tolist()))
    info["evaluation"] = evaluation
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", action="store_true", help="executar apenas as comparações CPU")
    print(json.dumps(experiment(not parser.parse_args().cpu), indent=2, allow_nan=False))
