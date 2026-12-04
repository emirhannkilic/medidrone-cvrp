"""Main experiment (Task 7): the 4 benchmarks + the MediDrone instance, GA and TS with seeds 1-10, plus the
deterministic Clarke-Wright baseline once per instance.

Protocol (ARCHITECTURE.md D7, 6): 30 s for n <= 50, 60 s above, the same budget for GA and TS; at most one run per
performance core. GA and TS jobs are interleaved so both algorithms run under the same machine load; the longest
jobs start first.

Output, written as each run finishes (an interrupted run can be restarted and skips what is done):
- ``--out`` (default results/runs.csv): one row per run, schema D8, every row through the check() gate;
- ``<out without .csv>/<instance>/<algo>_s<seed>.json``: that run's solution and improvement trace (for the route
  maps and the convergence plots).

    PYTHONPATH=src .venv/bin/python experiments/run_main.py                 # the final run (on the Mac)
    PYTHONPATH=src .venv/bin/python experiments/run_main.py --time 2 --seeds 1 1 --out /tmp/smoke.csv
"""
import argparse
import csv
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from common import (MAIN_INSTANCES, append_rows, budget, check_seeds, default_workers, hardware, load_instance,
                    row_from_result, run_one)

DEFAULT_OUT = "results/runs.csv"
PARAMS_ID = "default"   # GAParams() / TSParams() defaults; a tuned configuration gets its own id


def details_path(out: Path, instance: str, algo: str, seed: int) -> Path:
    return out.with_suffix("") / instance / f"{algo}_s{seed}.json"


def one_run(job: tuple) -> tuple[dict, dict]:
    """Runs in a worker process. Returns the CSV row and the details (solution + trace)."""
    name, algo, seed, time_limit, hw = job
    inst = load_instance(name)
    r = run_one(inst, algo, seed, time_limit, trace=(algo != "cw"))
    row = row_from_result(inst, algo, seed, PARAMS_ID, r, hw)          # raises on an invalid solution
    details = {"instance": name, "algo": algo, "seed": seed, "params_id": PARAMS_ID,
               "cost": None if math.isnan(row["cost"]) else row["cost"], "time_limit": time_limit,
               "solution": None if r.best_sol is None else [[int(c) for c in route] for route in r.best_sol],
               "trace": r.trace}
    return row, details


def done_keys(out: Path) -> set[tuple]:
    if not out.exists():
        return set()
    with out.open(newline="") as f:
        return {(r["instance"], r["algo"], int(r["seed"]), r["params_id"]) for r in csv.DictReader(f)}


def plan(instances: list[str], algos: list[str], seeds: list[int], time_override: float | None, hw: str,
         skip: set[tuple]) -> list[tuple]:
    """CW once per instance (seed 0), then for every seed the long instances first, GA and TS side by side."""
    budgets = {name: budget(load_instance(name)) for name in instances}
    insts = sorted(instances, key=lambda name: -budgets[name])
    jobs = [(name, "cw", 0, 0.0, hw) for name in insts]
    for seed in seeds:
        for name in insts:
            t = time_override if time_override is not None else budgets[name]
            jobs += [(name, algo, seed, t, hw) for algo in algos]
    return [j for j in jobs if (j[0], j[1], j[2], PARAMS_ID) not in skip]


def record(out: Path, row: dict, details: dict) -> None:
    append_rows(out, [row])
    path = details_path(out, row["instance"], row["algo"], row["seed"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(details))


def main(argv=None) -> list[dict]:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instances", nargs="+", default=MAIN_INSTANCES)
    ap.add_argument("--algos", nargs="+", default=["ga", "ts"], choices=["ga", "ts"])
    ap.add_argument("--seeds", type=int, nargs=2, default=[1, 10], metavar=("FIRST", "LAST"))
    ap.add_argument("--time", type=float, default=None, help="override the D7 budget (smoke runs only)")
    ap.add_argument("--workers", type=int, default=default_workers())
    ap.add_argument("--out", default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    if a.time is not None and Path(a.out) == Path(DEFAULT_OUT):
        ap.error(f"--time changes the protocol budget: write to another --out, not {DEFAULT_OUT}")
    seeds = check_seeds(range(a.seeds[0], a.seeds[1] + 1), final=True)

    out = Path(a.out)
    hw = hardware()
    jobs = plan(a.instances, a.algos, seeds, a.time, hw, done_keys(out))
    total = sum(j[3] for j in jobs)
    print(f"{len(jobs)} runs, {total:.0f} s of budget on {a.workers} workers: about {total / a.workers / 60:.1f} min")
    print(f"hardware: {hw}")

    rows, start = [], time.perf_counter()

    def report(k, row, details):
        record(out, row, details)
        rows.append(row)
        gap = "" if math.isnan(row["gap_pct"]) else f" gap {row['gap_pct']:.2f}%"
        print(f"[{k}/{len(jobs)} {time.perf_counter() - start:6.0f}s] {row['instance']:14s} {row['algo']} "
              f"seed {row['seed']:2d}: cost {row['cost']:.1f}{gap}{'' if row['feasible'] else ' (NOT K-feasible)'}",
              flush=True)

    if a.workers == 1:
        for k, job in enumerate(jobs, 1):
            report(k, *one_run(job))
    else:
        with ProcessPoolExecutor(a.workers) as ex:
            futures = [ex.submit(one_run, job) for job in jobs]
            try:
                for k, fut in enumerate(as_completed(futures), 1):
                    report(k, *fut.result())   # an invalid solution raises here and stops the experiment
            except BaseException:
                ex.shutdown(wait=False, cancel_futures=True)   # do not sit through the queued runs first
                raise
    print(f"done: {len(rows)} new rows -> {out}")
    return rows


if __name__ == "__main__":
    main()
