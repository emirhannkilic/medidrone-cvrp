import itertools
import math
import random

import pytest

from medidrone.ga import GAParams, mutate, order_crossover, run_ga
from medidrone.instance import build_instance, load_vrp
from medidrone.solution import Result, check, cost
from medidrone.split import split


def rand_inst(seed, n, Q=10, K=None):
    rng = random.Random(seed)
    coords = [(rng.randint(0, 50), rng.randint(0, 50)) for _ in range(n + 1)]
    demand = [0] + [rng.randint(1, 6) for _ in range(n)]
    return build_instance("r", coords, demand, Q, K or n)


@pytest.mark.parametrize("seed", range(50))
def test_operators_preserve_permutation(seed):
    rng = random.Random(seed)
    n = rng.randint(2, 15)
    p1, p2 = rng.sample(range(1, n + 1), n), rng.sample(range(1, n + 1), n)
    assert sorted(order_crossover(p1, p2, rng)) == list(range(1, n + 1))
    assert sorted(mutate(p1, rng)) == list(range(1, n + 1))


def test_ox_keeps_slice_of_first_parent():
    rng = random.Random(0)
    p1, p2 = [1, 2, 3, 4, 5, 6], [6, 5, 4, 3, 2, 1]
    child = order_crossover(p1, p2, rng)
    assert any(child[a:b] == p1[a:b] and b - a >= 1 for a in range(6) for b in range(a + 1, 7))


def test_result_dataclass_defaults():
    r = Result(None, math.inf, 0, 0.0)
    assert r.trace is None


def test_run_is_deterministic_and_feasible():
    inst = rand_inst(1, 9, K=4)
    a = run_ga(inst, seed=7, time_limit=60, params=GAParams(pop_size=20, max_generations=15))
    b = run_ga(inst, seed=7, time_limit=60, params=GAParams(pop_size=20, max_generations=15))
    assert a.best_sol == b.best_sol and a.best_cost == b.best_cost
    assert check(inst, a.best_sol) == []
    assert a.best_cost == pytest.approx(cost(inst, a.best_sol))
    assert a.iters == 15


def test_finds_optimum_on_tiny_instance():
    """n=7: the optimum over all giant tours + optimal Split is the CVRP optimum."""
    inst = rand_inst(3, 7, K=3)
    opt = min(
        r[0] for t in itertools.permutations(range(1, 8)) if (r := split(inst, list(t), inst.K)) is not None
    )
    res = run_ga(inst, seed=1, time_limit=60, params=GAParams(pop_size=30, max_generations=60))
    assert res.best_cost == pytest.approx(opt)


def test_trace_is_monotone_and_time_limit_respected():
    inst = rand_inst(2, 12, K=5)
    r = run_ga(inst, seed=1, time_limit=0.3, trace=True)
    assert r.elapsed < 1.0
    costs = [c for _, c in r.trace]
    assert costs == sorted(costs, reverse=True) and costs[-1] == r.best_cost


def test_a_n32_k5_feasible_and_not_worse_than_cw():
    from medidrone.clarke_wright import clarke_wright
    inst = load_vrp("data/benchmarks/A-n32-k5.vrp")
    r = run_ga(inst, seed=1, time_limit=2.0)
    assert check(inst, r.best_sol) == []
    assert r.best_cost <= cost(inst, clarke_wright(inst))


def test_a_n45_k6_reaches_k_feasible_solution():
    """CW itself uses 7 routes here; the penalized GA must still return a 6-route solution."""
    inst = load_vrp("data/benchmarks/A-n45-k6.vrp")
    r = run_ga(inst, seed=1, time_limit=5.0)
    assert r.best_sol is not None and check(inst, r.best_sol) == []
