"""Task 6: the measured cost of one GA generation, one TS iteration, and one TS move evaluated by its O(1) delta or by
full re-evaluation, as n grows. Fits log-log slopes and prints them next to the predictions of report Section 4.

Instances: make_medidrone(seed=2000 + r, n), the generator of the team instance with other seeds and sizes (never the
team seed). Algorithm seed 1000 (outside the final seeds 1-10). Everything runs in one process, one measurement at a
time, so measurements do not compete for cores.

What is measured (seconds per unit):
- ga_generation: median time between consecutive generations (run_ga callback); the setup is excluded.
- ts_iteration:  (elapsed with I0 + I iterations - elapsed with I0) / I via TSParams.max_iters; the setup (CW,
                 neighbour lists, tabu matrix) is the same in both runs and cancels.
- ts_move_delta: time to enumerate the whole granular neighbourhood with O(1) deltas (TSState.moves) / its size.
- ts_move_full:  per sampled move, what TS would pay without deltas: copy the state, apply the move, recompute the
                 cost from scratch. Each sampled delta is also checked against that recomputation.

Predictions: GA generation pop * O((K+2) * n * L), K grows with n and L is bounded -> slope 2; TS iteration O(n * m)
moves at O(1) each -> slope 1; ts_move_delta O(1) -> slope 0; ts_move_full O(n) -> slope 1.

    PYTHONPATH=src .venv/bin/python experiments/run_scaling.py                     # the final measurement (Mac)
    PYTHONPATH=src .venv/bin/python experiments/run_scaling.py --ns 25 50 --reps 1 --out /tmp/scaling.csv
"""
import argparse
import csv
import math
import random
import statistics
import time
from pathlib import Path

import numpy as np

from common import hardware
from medidrone.clarke_wright import clarke_wright
from medidrone.ga import GAParams, run_ga
from medidrone.instance import Instance, make_medidrone
from medidrone.solution import cost
from medidrone.tabu import TSParams, TSState, fold_to_k, run_ts

DEFAULT_OUT = "results/scaling.csv"
DEFAULTS = {"ns": [25, 50, 100, 200, 400, 800], "reps": 3, "ga_gens": 3}
FIELDS = ["measure", "n", "instance_seed", "K", "units", "seconds_per_unit", "moves_per_iteration", "hardware"]
PREDICTED = {"ga_generation": 2, "ts_iteration": 1, "ts_move_delta": 0, "ts_move_full": 1}
ALGO_SEED = 1000
INSTANCE_SEED = 2000
TS_WARMUP, TS_TARGET_S = 5, 1.0
FULL_SAMPLE = 200


def ga_generation_time(inst: Instance, gens: int) -> tuple[float, int]:
    stamps = []
    run_ga(inst, ALGO_SEED, math.inf, GAParams(max_generations=gens),
           callback=lambda g, pop, best: stamps.append(time.perf_counter()))
    diffs = [b - a for a, b in zip(stamps, stamps[1:])]
    return statistics.median(diffs), len(diffs)


def ts_iteration_time(inst: Instance) -> tuple[float, int]:
    def elapsed(iters):
        r = run_ts(inst, ALGO_SEED, math.inf, TSParams(max_iters=iters))
        return r.elapsed, r.iters
    e0, i0 = elapsed(TS_WARMUP)
    e1, i1 = elapsed(TS_WARMUP + 10)                     # calibration: how many iterations fill about 1 s
    per = max((e1 - e0) / (i1 - i0), 1e-6)
    extra = min(max(int(TS_TARGET_S / per), 10), 5000)
    e2, i2 = elapsed(TS_WARMUP + extra)
    return (e2 - e0) / (i2 - i0), i2 - i0


def ts_move_times(inst: Instance) -> tuple[float, float, int]:
    """(seconds per move by delta, seconds per move by full re-evaluation, moves in the neighbourhood)."""
    st = TSState(inst, fold_to_k(inst, clarke_wright(inst)), TSParams().n_neighbors)
    best, count = math.inf, 0
    for _ in range(3):                                   # enumeration with deltas, best of 3
        start = time.perf_counter()
        count = sum(1 for _ in st.moves())
        best = min(best, time.perf_counter() - start)
    moves = list(st.moves())
    sample = random.Random(ALGO_SEED).sample(moves, min(FULL_SAMPLE, len(moves)))
    total = 0.0
    for dd, dover, _, _, move in sample:
        start = time.perf_counter()
        c = st.copy()
        c.apply(move, dd, dover)
        full = cost(inst, c.routes)
        total += time.perf_counter() - start
        if abs((full - st.dist) - dd) > 1e-6 * max(1.0, abs(full)):
            raise RuntimeError(f"{inst.name}: delta {dd} != recomputed difference {full - st.dist} for {move}")
    return best / count, total / len(sample), count


def measure(ns, reps, ga_gens, hw, log=print) -> list[dict]:
    rows = []
    for n in ns:
        for r in range(reps):
            inst = make_medidrone(seed=INSTANCE_SEED + r, n=n)
            base = {"n": n, "instance_seed": INSTANCE_SEED + r, "K": inst.K, "hardware": hw}
            ga, ga_units = ga_generation_time(inst, ga_gens)
            ts, ts_units = ts_iteration_time(inst)
            delta, full, moves = ts_move_times(inst)
            rows += [
                {**base, "measure": "ga_generation", "units": ga_units, "seconds_per_unit": ga, "moves_per_iteration": ""},
                {**base, "measure": "ts_iteration", "units": ts_units, "seconds_per_unit": ts, "moves_per_iteration": moves},
                {**base, "measure": "ts_move_delta", "units": moves, "seconds_per_unit": delta, "moves_per_iteration": moves},
                {**base, "measure": "ts_move_full", "units": min(FULL_SAMPLE, moves), "seconds_per_unit": full,
                 "moves_per_iteration": moves},
            ]
            log(f"n={n:4d} K={inst.K:3d} seed {INSTANCE_SEED + r}: GA generation {ga:8.4f} s | TS iteration "
                f"{ts * 1e3:8.2f} ms ({moves} moves) | per move: delta {delta * 1e6:6.2f} us, full {full * 1e6:8.1f} us")
    return rows


def medians_by_n(rows: list[dict], measure_name: str) -> tuple[np.ndarray, np.ndarray]:
    by_n: dict[int, list[float]] = {}
    for r in rows:
        if r["measure"] == measure_name:
            by_n.setdefault(int(r["n"]), []).append(float(r["seconds_per_unit"]))
    ns = sorted(by_n)
    return np.array(ns, dtype=float), np.array([statistics.median(by_n[n]) for n in ns])


def fit_slope(ns: np.ndarray, ts: np.ndarray) -> float:
    """Least-squares slope of log(t) against log(n)."""
    return float(np.polyfit(np.log(ns), np.log(ts), 1)[0])


def slopes(rows: list[dict], min_n: int = 0) -> dict[str, float]:
    out = {}
    for name in PREDICTED:
        ns, ts = medians_by_n(rows, name)
        keep = ns >= min_n
        if keep.sum() >= 2:
            out[name] = fit_slope(ns[keep], ts[keep])
    return out


def read_rows(path: str | Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main(argv=None) -> list[dict]:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ns", type=int, nargs="+", default=DEFAULTS["ns"])
    ap.add_argument("--reps", type=int, default=DEFAULTS["reps"], help="instances per n")
    ap.add_argument("--ga-gens", type=int, default=DEFAULTS["ga_gens"], help="GA generations per measurement")
    ap.add_argument("--out", default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    changed = (a.ns, a.reps, a.ga_gens) != (DEFAULTS["ns"], DEFAULTS["reps"], DEFAULTS["ga_gens"])
    if changed and Path(a.out) == Path(DEFAULT_OUT):
        ap.error(f"a reduced measurement must not overwrite {DEFAULT_OUT}: give another --out")
    if a.ga_gens < 2:
        ap.error("--ga-gens must be >= 2 (the time per generation is a difference of two generations)")

    hw = hardware()
    print(f"hardware: {hw}")
    rows = measure(a.ns, a.reps, a.ga_gens, hw)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    all_n, large_n = slopes(rows), slopes(rows, min_n=100)
    print(f"\n{'measure':14s} {'slope (all n)':>14s} {'slope (n >= 100)':>17s} {'predicted':>10s}")
    for name, pred in PREDICTED.items():
        s1, s2 = all_n.get(name, math.nan), large_n.get(name, math.nan)
        print(f"{name:14s} {s1:14.2f} {s2:17.2f} {pred:10d}")
    print(f"{len(rows)} rows -> {out}")
    return rows


if __name__ == "__main__":
    main()
