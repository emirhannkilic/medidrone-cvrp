"""Tiny instances (Task 2c / Task 7): how often GA and TS reach the exact optimum in 10 runs, and how fast.

1. The optimum of every tiny instance is recomputed with exact_cvrp and must equal the value in the file's COMMENT
   line, which the parser stores as inst.bks. So gap_pct == 0 in the CSV means "reached the optimum".
2. The runs go through run_main (same budget rule D7, check() gate, details JSON, resume). Output: results/tiny.csv.
3. The summary counts the runs that reached the optimum and reads the time to reach it from the improvement trace.
   A cost below the optimum is a bug (ARCHITECTURE.md 9) and raises.

    PYTHONPATH=src .venv/bin/python experiments/run_tiny.py
    PYTHONPATH=src .venv/bin/python experiments/run_tiny.py --time 1 --seeds 1 2 --out /tmp/tiny.csv   # smoke run
"""
import argparse
import csv
import json
import math
import statistics
import time
from pathlib import Path

import run_main
from common import TINY, default_workers, load_instance
from medidrone.exact import exact_cvrp
from medidrone.solution import check

DEFAULT_OUT = "results/tiny.csv"
TOL = 1e-9


def verify_optima() -> dict[str, float]:
    """Exact optimum per tiny instance; raises if it differs from the COMMENT line."""
    optima = {}
    for name in TINY:
        inst = load_instance(name)
        start = time.perf_counter()
        opt, sol = exact_cvrp(inst)
        if check(inst, sol) or abs(opt - inst.bks) > TOL:
            raise RuntimeError(f"{name}: exact optimum {opt} does not match the file ({inst.bks}) or is invalid")
        optima[name] = opt
        print(f"{name}: n = {inst.n}, exact optimum {opt:g} (matches the file), {time.perf_counter() - start:.2f} s")
    return optima


def time_to_optimum(details_file: Path, optimum: float) -> float:
    """First time in the run's trace with cost <= optimum; NaN if never reached or no trace was stored."""
    if not details_file.exists():
        return math.nan
    trace = json.loads(details_file.read_text()).get("trace") or []
    return next((t for t, c in trace if c <= optimum + TOL), math.nan)


def summarize(out: str | Path) -> list[dict]:
    """One row per (instance, algo): runs, runs that reached the optimum, median time to reach it, worst cost."""
    out = Path(out)
    with out.open(newline="") as f:
        rows = list(csv.DictReader(f))
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        groups.setdefault((r["instance"], r["algo"]), []).append(r)
    summary = []
    for name, algo in sorted(groups, key=lambda key: (TINY.index(key[0]), key[1])):
        rs = groups[name, algo]
        opt = float(rs[0]["bks"])
        costs = [float(r["cost"]) for r in rs]            # NaN = no K-feasible solution in that run
        if any(c < opt - TOL for c in costs):
            raise RuntimeError(f"{name} {algo}: a cost below the exact optimum {opt}: {costs}")
        reached = [r for r, c in zip(rs, costs) if c <= opt + TOL]
        times = [time_to_optimum(run_main.details_path(out, name, algo, int(r["seed"])), opt) for r in reached]
        times = [t for t in times if not math.isnan(t)]
        valid = [c for c in costs if not math.isnan(c)]
        summary.append({"instance": name, "algo": algo, "optimum": opt, "runs": len(rs), "reached": len(reached),
                        "median_time_to_opt": statistics.median(times) if times else math.nan,
                        "worst_cost": max(valid) if valid else math.nan})
    return summary


def main(argv=None) -> list[dict]:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs=2, default=[1, 10], metavar=("FIRST", "LAST"))
    ap.add_argument("--time", type=float, default=None, help="override the D7 budget (smoke runs only)")
    ap.add_argument("--workers", type=int, default=default_workers())
    ap.add_argument("--out", default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    if a.time is not None and Path(a.out) == Path(DEFAULT_OUT):
        ap.error(f"--time changes the protocol budget: write to another --out, not {DEFAULT_OUT}")

    verify_optima()
    args = ["--instances", *TINY, "--seeds", str(a.seeds[0]), str(a.seeds[1]), "--workers", str(a.workers),
            "--out", a.out]
    run_main.main(args + (["--time", str(a.time)] if a.time is not None else []))

    summary = summarize(a.out)
    print(f"\n{'instance':10s} {'algo':4s} {'optimum':>7s} {'reached':>8s} {'median t (s)':>12s} {'worst':>7s}")
    for s in summary:
        print(f"{s['instance']:10s} {s['algo']:4s} {s['optimum']:7g} {s['reached']:>4d}/{s['runs']:<3d} "
              f"{s['median_time_to_opt']:12.3f} {s['worst_cost']:7g}")
    return summary


if __name__ == "__main__":
    main()
