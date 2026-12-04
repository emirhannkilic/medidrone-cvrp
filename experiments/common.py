"""Shared pieces of the experiment scripts (role C).

- The results CSV schema (ARCHITECTURE.md D8) and an append-only writer that refuses a file with another header.
- The check() gate: a row is built only from a solution that the independent checker accepts. A GA/TS solution that
  fails check() is a bug and raises; the run is not recorded. The one tolerated case is a Clarke-Wright baseline that
  is valid except for using more than K routes (A-n45-k6: 7 routes, K = 6): it is recorded with feasible=False so
  the report can say which CW solutions are K-infeasible (ARCHITECTURE.md 4.1).
- Time budgets (D7), seed rules (final 1-10, tuning 1000+), the hardware string and a default worker count.

Scripts in this folder import it as ``from common import ...`` (the script's folder is on sys.path).
"""
import csv
import math
import os
import platform
import subprocess
import time
from dataclasses import replace
from pathlib import Path

from medidrone.clarke_wright import clarke_wright
from medidrone.ga import run_ga
from medidrone.instance import Instance, load_medidrone, load_vrp
from medidrone.solution import Result, Solution, check, cost
from medidrone.tabu import run_ts

FIELDS = ["instance", "algo", "seed", "params_id", "cost", "bks", "gap_pct", "time_s", "iters", "feasible", "hardware"]
BENCHMARKS = ["A-n32-k5", "A-n45-k6", "A-n60-k9", "A-n80-k10"]
MEDIDRONE = "medidrone-n100"
MAIN_INSTANCES = BENCHMARKS + [MEDIDRONE]
TINY = ["T-n8-k3", "T-n9-k3", "T-n10-k3"]
FINAL_SEEDS = range(1, 11)
TUNING_MIN_SEED = 1000
ALGOS = ("cw", "ga", "ts")
COST_TOL = 1e-6


def load_instance(name: str) -> Instance:
    if name == MEDIDRONE:
        return load_medidrone()
    folder = "tiny" if name.startswith("T-") else "benchmarks"
    return load_vrp(f"data/{folder}/{name}.vrp")


def budget(inst: Instance) -> float:
    """Wall-clock seconds per run (D7): 30 s for n <= 50, 60 s above."""
    return 30.0 if inst.n <= 50 else 60.0


def check_seeds(seeds, final: bool) -> list[int]:
    """Final runs use seeds 1-10 only, tuning runs 1000+ only. Never mix them (ARCHITECTURE.md 9)."""
    seeds = list(seeds)
    if final and not set(seeds) <= set(FINAL_SEEDS):
        raise ValueError(f"final seeds must be in 1..10, got {seeds}")
    if not final and min(seeds) < TUNING_MIN_SEED:
        raise ValueError(f"tuning seeds must be >= {TUNING_MIN_SEED}, got {seeds}")
    return seeds


def _sysctl(key: str) -> str | None:
    try:
        return subprocess.run(["sysctl", "-n", key], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def hardware() -> str:
    """One string for the CSV: OS, CPU model, logical cores."""
    chip = (_sysctl("machdep.cpu.brand_string") if platform.system() == "Darwin" else None) or platform.processor()
    return f"{platform.platform()} / {chip or 'unknown CPU'} / {os.cpu_count()} logical cores"


def default_workers() -> int:
    """Parallel runs without oversubscription (ARCHITECTURE.md 6). On Apple Silicon only the performance cores
    count (efficiency cores are slower, so a run placed there would get less work done in the same budget).
    Elsewhere: logical cores / 2, assuming two hardware threads per core. Always overridable with --workers."""
    if platform.system() == "Darwin":
        for key in ("hw.perflevel0.physicalcpu", "hw.physicalcpu"):
            value = _sysctl(key)
            if value and value.isdigit():
                return int(value)
    return max(1, (os.cpu_count() or 2) // 2)


def make_row(inst: Instance, algo: str, seed: int, params_id: str, sol: Solution | None, claimed_cost: float,
             time_s: float, iters: int, hw: str) -> dict:
    """One CSV row, through the check() gate. The cost written is recomputed from scratch, never the claimed one."""
    if algo not in ALGOS:
        raise ValueError(f"unknown algo {algo!r}")
    if sol is None:                                   # the run found no K-feasible solution: recorded as such
        c, feasible = math.nan, False
    else:
        errors = check(inst, sol)
        if errors:
            fleet_only = not check(replace(inst, K=max(inst.K, len(sol))), sol)
            if not (algo == "cw" and fleet_only):
                raise RuntimeError(f"{algo} seed {seed} on {inst.name} returned an invalid solution: {errors}")
        c = cost(inst, sol)
        if abs(c - claimed_cost) > COST_TOL * max(1.0, abs(c)):
            raise RuntimeError(f"{algo} seed {seed} on {inst.name}: claimed cost {claimed_cost} != recomputed {c}")
        feasible = not errors
    gap = 100 * (c - inst.bks) / inst.bks if inst.bks and not math.isnan(c) else math.nan
    return {"instance": inst.name, "algo": algo, "seed": seed, "params_id": params_id, "cost": c, "bks": inst.bks,
            "gap_pct": gap, "time_s": round(time_s, 3), "iters": iters, "feasible": feasible, "hardware": hw}


def run_one(inst: Instance, algo: str, seed: int, time_limit: float, params=None, trace: bool = False) -> Result:
    """Runs one algorithm. For "cw" (deterministic, no budget) best_sol is the CW solution even when it uses more
    than K routes; make_row decides how it is recorded."""
    if algo == "ga":
        return run_ga(inst, seed, time_limit, params, trace=trace)
    if algo == "ts":
        return run_ts(inst, seed, time_limit, params, trace=trace)
    if algo == "cw":
        start = time.perf_counter()
        sol = clarke_wright(inst)
        return Result(sol, cost(inst, sol), 1, time.perf_counter() - start, None)
    raise ValueError(f"unknown algo {algo!r}")


def row_from_result(inst: Instance, algo: str, seed: int, params_id: str, r: Result, hw: str) -> dict:
    return make_row(inst, algo, seed, params_id, r.best_sol, r.best_cost, r.elapsed, r.iters, hw)


def append_rows(path: str | Path, rows: list[dict]) -> None:
    """Appends rows, writing the header only for a new file. Refuses a file whose header is not FIELDS."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    if not new:
        with path.open(newline="") as f:
            header = next(csv.reader(f), [])
        if header != FIELDS:
            raise ValueError(f"{path} has header {header}, expected {FIELDS}")
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="raise")
        if new:
            w.writeheader()
        w.writerows(rows)
