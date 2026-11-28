"""One-factor-at-a-time GA parameter study around the default configuration.

Tuning seeds are 1000+ (final runs use 1-10, never mix them). Writes one CSV row per run in the
results/runs.csv schema (ARCHITECTURE.md D8), with params_id naming the configuration.

    PYTHONPATH=src .venv/bin/python scripts/tune_ga.py --time 20 --seeds 1000 1004 --workers 6
"""
import argparse
import csv
import os
import platform
from concurrent.futures import ProcessPoolExecutor

from medidrone.clarke_wright import clarke_wright
from medidrone.ga import GAParams, run_ga
from medidrone.instance import load_vrp
from medidrone.solution import check, cost

INSTANCES = ["A-n32-k5", "A-n45-k6"]
# (params_id, overrides on top of the default; "P_mult" scales the automatic penalty = CW average route cost)
CONFIGS = [
    ("default", {}),
    ("pop20", {"pop_size": 20}), ("pop100", {"pop_size": 100}), ("pop200", {"pop_size": 200}),
    ("pm0.05", {"p_mutation": 0.05}), ("pm0.5", {"p_mutation": 0.5}), ("pm0.8", {"p_mutation": 0.8}),
    ("pc0.5", {"p_crossover": 0.5}),
    ("P0.25x", {"P_mult": 0.25}), ("P4x", {"P_mult": 4.0}),
]


def one_run(job):
    pid, overrides, name, seed, time_limit = job
    inst = load_vrp(f"data/benchmarks/{name}.vrp")
    ov = dict(overrides)
    mult = ov.pop("P_mult", None)
    if mult is not None:
        cw = clarke_wright(inst)
        ov["penalty"] = mult * cost(inst, cw) / len(cw)
    r = run_ga(inst, seed, time_limit, GAParams(**ov))
    ok = r.best_sol is not None and check(inst, r.best_sol) == []
    c = r.best_cost if ok else float("nan")
    return {"instance": name, "algo": "ga", "seed": seed, "params_id": pid, "cost": c, "bks": inst.bks,
            "gap_pct": 100 * (c - inst.bks) / inst.bks if ok else float("nan"),
            "time_s": round(r.elapsed, 2), "iters": r.iters, "feasible": ok}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--time", type=float, default=20.0)
    ap.add_argument("--seeds", type=int, nargs=2, default=[1000, 1004], metavar=("FIRST", "LAST"))
    ap.add_argument("--workers", type=int, default=6, help="keep below the number of physical cores")
    ap.add_argument("--out", default="results/ga_tuning.csv")
    a = ap.parse_args(argv)
    if a.seeds[0] < 1000:
        ap.error("tuning seeds must be >= 1000 (1-10 are reserved for the final runs)")

    jobs = [(pid, ov, n, s, a.time) for n in INSTANCES for pid, ov in CONFIGS for s in range(a.seeds[0], a.seeds[1] + 1)]
    hw = f"{platform.platform()} / {os.cpu_count()} logical cores"
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one_run, jobs))
    for r in rows:
        r["hardware"] = hw
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} runs -> {a.out}")


if __name__ == "__main__":
    main()
