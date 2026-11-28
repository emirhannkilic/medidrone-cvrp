"""M2 demo: Clarke-Wright and the GA on one instance, with an independent feasibility check.

    PYTHONPATH=src .venv/bin/python scripts/demo_m2.py [instance.vrp] [--time 10] [--seed 1]
"""
import argparse

from medidrone.clarke_wright import clarke_wright
from medidrone.ga import run_ga
from medidrone.instance import load_vrp
from medidrone.solution import check, cost


def gap(c, bks):
    return f"{100 * (c - bks) / bks:.2f}%" if bks else "n/a"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("instance", nargs="?", default="data/benchmarks/A-n32-k5.vrp")
    ap.add_argument("--time", type=float, default=10.0, help="GA wall-clock budget in seconds")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)

    inst = load_vrp(a.instance)
    print(f"{inst.name}: n={inst.n} customers, Q={inst.Q}, K={inst.K}, BKS={inst.bks}")

    cw = clarke_wright(inst)
    cw_cost, cw_err = cost(inst, cw), check(inst, cw)
    print(f"Clarke-Wright : cost {cw_cost:.0f}  gap {gap(cw_cost, inst.bks)}  routes {len(cw)}  check: {cw_err or 'OK'}")

    print(f"Running the GA for {a.time:.0f} s (no output until it finishes)...", flush=True)
    r = run_ga(inst, a.seed, a.time)
    if r.best_sol is None:
        print(f"GA ({a.time:.0f}s, seed {a.seed}): no solution with <= K routes found")
        return {"cw": cw_cost, "ga": None}
    ga_err = check(inst, r.best_sol)
    print(f"GA ({a.time:.0f}s, seed {a.seed}) : cost {r.best_cost:.0f}  gap {gap(r.best_cost, inst.bks)}  "
          f"routes {len(r.best_sol)}  generations {r.iters}  check: {ga_err or 'OK'}")
    for i, route in enumerate(r.best_sol, 1):
        print(f"  route {i}: load {sum(int(inst.demand[c]) for c in route):3d}  0 -> {' -> '.join(map(str, route))} -> 0")
    return {"cw": cw_cost, "ga": r.best_cost, "ga_errors": ga_err}


if __name__ == "__main__":
    main()
