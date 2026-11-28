"""Genetic algorithm on giant tours (Prins-style): chromosome = permutation of the customers,
fitness = split_penalized (distance + P per route beyond K), see ARCHITECTURE.md D3 / 4.3.

Operators: binary tournament, order crossover (OX), swap/inversion/insertion mutation,
(mu+lambda) replacement with duplicate rejection. One generation costs
pop_size * O((K+2) * n * L) for the Splits plus pop_size * O(n) for the operators.
"""
import math
import random
import time
from dataclasses import dataclass

from .clarke_wright import clarke_wright
from .instance import Instance
from .solution import Result, cost
from .split import split_both


@dataclass
class GAParams:
    pop_size: int = 50
    p_crossover: float = 0.9
    p_mutation: float = 0.2          # per offspring
    penalty: float | None = None     # P per route beyond K; None -> average route cost of the CW solution
    max_generations: int | None = None


def order_crossover(p1: list[int], p2: list[int], rng: random.Random) -> list[int]:
    """OX: keep a slice of p1, fill the remaining positions with p2's genes in p2's order."""
    n = len(p1)
    a, b = sorted(rng.sample(range(n + 1), 2))
    child = [0] * n
    kept = set(p1[a:b])
    child[a:b] = p1[a:b]
    rest = iter(g for g in (p2[b:] + p2[:b]) if g not in kept)
    for pos in list(range(b, n)) + list(range(0, a)):
        child[pos] = next(rest)
    return child


def mutate(tour: list[int], rng: random.Random) -> list[int]:
    t = tour[:]
    n = len(t)
    kind = rng.randrange(3)
    i, j = sorted(rng.sample(range(n), 2))
    if kind == 0:                    # swap
        t[i], t[j] = t[j], t[i]
    elif kind == 1:                  # inversion
        t[i:j + 1] = reversed(t[i:j + 1])
    else:                            # insertion: move gene j to position i
        t.insert(i, t.pop(j))
    return t


def run_ga(inst: Instance, seed: int, time_limit: float, params: GAParams | None = None,
           trace: bool = False, callback=None) -> Result:
    """callback(generation, population, best_feasible_cost) is called after every generation (diagnostics)."""
    p = params or GAParams()
    rng = random.Random(seed)
    start = time.perf_counter()
    n, K = inst.n, inst.K

    cw = clarke_wright(inst)
    penalty = p.penalty if p.penalty is not None else cost(inst, cw) / len(cw)

    best = {"cost": math.inf, "sol": None, "none": 0}   # "none": tours that need more than K+2 routes
    tr = [] if trace else None

    def evaluate(tour):
        r = split_both(inst, tour, penalty)
        if r is None:
            best["none"] += 1
            return (math.inf, math.inf, None, tour)
        fit, c, routes, feasible = r
        # The incumbent comes from the best <=K cut, not from the penalized winner (which may use K+1 routes).
        if feasible is not None and feasible[0] < best["cost"]:
            best["cost"], best["sol"] = feasible
            if tr is not None:
                tr.append((time.perf_counter() - start, feasible[0]))
        return (fit, c, routes, tour)

    def out_of_time():
        return time.perf_counter() - start >= time_limit

    # Initial population: the CW solution as a giant tour + random permutations.
    seen = set()
    pop = []
    seed_tour = [c for r in cw for c in r]
    candidates = [seed_tour] + [rng.sample(range(1, n + 1), n) for _ in range(p.pop_size - 1)]
    for t in candidates:
        if tuple(t) not in seen:
            seen.add(tuple(t))
            pop.append(evaluate(t))

    def tournament():
        a, b = rng.sample(pop, 2) if len(pop) > 1 else (pop[0], pop[0])
        return a if a[0] <= b[0] else b

    gens = 0
    while not out_of_time() and (p.max_generations is None or gens < p.max_generations):
        offspring = []
        for _ in range(p.pop_size):
            if out_of_time():
                break
            p1, p2 = tournament()[3], tournament()[3]
            child = order_crossover(p1, p2, rng) if rng.random() < p.p_crossover else p1[:]
            if rng.random() < p.p_mutation:
                child = mutate(child, rng)
            key = tuple(child)
            if key in seen:                       # duplicate: one more mutation, else drop
                child = mutate(child, rng)
                key = tuple(child)
                if key in seen:
                    continue
            seen.add(key)
            offspring.append(evaluate(child))
        # ponytail: duplicates are rejected by tour only; tours that decode to the same routes still collapse the
        # population (measured: 1 distinct plan by generation 200). Decoded-plan dedupe + random immigrants was
        # tried and did not help (see PROGRESS). Real fix is local search (memetic), not more diversity bookkeeping.
        pop = sorted(pop + offspring, key=lambda x: x[0])[:p.pop_size]   # (mu+lambda), elitist
        seen = {tuple(x[3]) for x in pop}
        gens += 1
        if callback is not None:
            callback(gens, pop, best["cost"])

    return Result(best["sol"], best["cost"], gens, time.perf_counter() - start, tr)
