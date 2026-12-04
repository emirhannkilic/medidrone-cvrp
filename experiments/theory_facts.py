"""Reproduces the numbers quoted in report/02_complexity.md (Task 1).

For every benchmark and the team instance: capacity slack, how many random giant tours can be cut into <= K
capacity-feasible routes, the number of Clarke-Wright routes, triangle-inequality violations of the distance matrix
and negative Clarke-Wright savings. Deterministic (random tours use random.Random(0)).

    PYTHONPATH=src .venv/bin/python experiments/theory_facts.py
"""
import random

import numpy as np

from medidrone.clarke_wright import clarke_wright
from medidrone.instance import load_medidrone, load_vrp
from medidrone.split import split

BENCHMARKS = ["A-n32-k5", "A-n45-k6", "A-n60-k9", "A-n80-k10"]
N_TOURS = 300


def triangle_violations(d: np.ndarray, tol: float = 1e-9) -> tuple[int, float]:
    """Number of ordered triples (i, k, j) with d[i, j] > d[i, k] + d[k, j], and the largest violation."""
    count, worst = 0, 0.0
    for k in range(d.shape[0]):
        excess = d - (d[:, k][:, None] + d[k, :][None, :])
        count += int((excess > tol).sum())
        worst = max(worst, float(excess.max()))
    return count, worst


def negative_savings(inst) -> int:
    d = inst.dist
    return sum(1 for i in range(1, inst.n) for j in range(i + 1, inst.n + 1) if d[0, i] + d[0, j] - d[i, j] < 0)


def splittable_tours(inst, n_tours: int = N_TOURS, seed: int = 0) -> int:
    rng = random.Random(seed)
    ok = 0
    for _ in range(n_tours):
        tour = list(range(1, inst.n + 1))
        rng.shuffle(tour)
        ok += split(inst, tour, max_routes=inst.K) is not None
    return ok


def min_crossings(inst) -> tuple[int, int]:
    """Lower bound for every feasible solution of an instance with sides (MediDrone): the customers on the side
    without the depot have total demand D, so at least ceil(D / Q) routes must visit that side, and each of them
    crosses the strait at least twice (out and back). Returns (routes that must cross, crossings)."""
    far = [i for i in range(1, inst.n + 1) if inst.side[i] != inst.side[0]]
    routes = -(-int(inst.demand[far].sum()) // inst.Q)
    return routes, 2 * routes


def main():
    insts = [load_vrp(f"data/benchmarks/{name}.vrp") for name in BENCHMARKS] + [load_medidrone()]
    for inst in insts:
        total_q, cap = int(inst.demand.sum()), inst.K * inst.Q
        viol, worst = triangle_violations(inst.dist)
        print(f"{inst.name:14s} n={inst.n:3d} K={inst.K:2d} sum_q={total_q:5d} K*Q={cap:5d} "
              f"slack={100 * (cap - total_q) / cap:4.1f}% | splittable tours {splittable_tours(inst)}/{N_TOURS} "
              f"| CW routes {len(clarke_wright(inst))} | triangle violations {viol} (worst {worst:g}) "
              f"| negative savings {negative_savings(inst)}")
    md = insts[-1]
    print(f"{md.name}: {int((md.side[1:] == 0).sum())} customers in Europe, {int((md.side[1:] == 1).sum())} in Asia, "
          f"depot side = {'Asia' if md.side[0] == 1 else 'Europe'}")
    far_demand = int(md.demand[[i for i in range(1, md.n + 1) if md.side[i] != md.side[0]]].sum())
    routes, crossings = min_crossings(md)
    print(f"{md.name}: demand on the side without the depot {far_demand} (Q = {md.Q}) -> every feasible solution has "
          f">= {routes} routes that cross and >= {crossings} crossings")


if __name__ == "__main__":
    main()
