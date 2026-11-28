import itertools
import random

import pytest

from medidrone.clarke_wright import clarke_wright
from medidrone.instance import build_instance
from medidrone.solution import check, cost
from medidrone.instance import load_vrp
from medidrone.split import split, split_penalized


def brute(inst, tour, max_routes=None):
    """Try every way to cut `tour` into consecutive segments."""
    n, best = len(tour), None
    for mask in range(1 << (n - 1)):
        cuts = [0] + [i + 1 for i in range(n - 1) if mask >> i & 1] + [n]
        routes = [tour[a:b] for a, b in zip(cuts, cuts[1:])]
        if max_routes is not None and len(routes) > max_routes:
            continue
        if any(sum(int(inst.demand[c]) for c in r) > inst.Q for r in routes):
            continue
        c = cost(inst, routes)
        if best is None or c < best:
            best = c
    return best


def rand_inst(rng, n, Q=10, K=None):
    coords = [(rng.randint(0, 50), rng.randint(0, 50)) for _ in range(n + 1)]
    demand = [0] + [rng.randint(1, 6) for _ in range(n)]
    return build_instance("r", coords, demand, Q, K or n)


@pytest.mark.parametrize("seed", range(40))
@pytest.mark.parametrize("R", [None, 2, 3])
def test_matches_brute_force(seed, R):
    rng = random.Random(seed)
    inst = rand_inst(rng, rng.randint(2, 9))
    tour = list(range(1, inst.n + 1))
    rng.shuffle(tour)
    got, want = split(inst, tour, R), brute(inst, tour, R)
    if want is None:
        assert got is None
    else:
        c, routes = got
        assert c == pytest.approx(want)
        assert c == pytest.approx(cost(inst, routes))          # reported cost == recomputed cost
        assert [x for r in routes for x in r] == tour           # segments of the tour, in order
        assert all(int(sum(inst.demand[x] for x in r)) <= inst.Q for r in routes)
        if R is not None:
            assert len(routes) <= R


def test_unlimited_equals_large_R():
    rng = random.Random(1)
    inst = rand_inst(rng, 8)
    tour = list(range(1, 9))
    assert split(inst, tour)[0] == pytest.approx(split(inst, tour, 8)[0])


def test_infeasible_when_fleet_too_small():
    inst = build_instance("t", [(0, 0), (1, 0), (2, 0), (3, 0)], [0, 6, 6, 6], Q=10, K=2)
    assert split(inst, [1, 2, 3], max_routes=2) is None   # 3 customers of 6, Q=10 need 3 routes
    assert split(inst, [1, 2, 3], max_routes=3) is not None


def test_not_a_permutation():
    inst = build_instance("t", [(0, 0), (1, 0), (2, 0)], [0, 1, 1], Q=10, K=2)
    with pytest.raises(ValueError):
        split(inst, [1, 1])


def test_split_of_cw_giant_tour_not_worse_than_cw():
    """Flattening CW routes into a giant tour: Split can only match or improve it (CW cut is one option)."""
    rng = random.Random(7)
    inst = rand_inst(rng, 9, K=9)
    cw = clarke_wright(inst)
    tour = [c for r in cw for c in r]
    c, routes = split(inst, tour)
    assert c <= cost(inst, cw) + 1e-9
    assert check(inst, routes) == []


def brute_penalized(inst, tour, penalty, extra):
    n, best = len(tour), None
    for mask in range(1 << (n - 1)):
        cuts = [0] + [i + 1 for i in range(n - 1) if mask >> i & 1] + [n]
        routes = [tour[a:b] for a, b in zip(cuts, cuts[1:])]
        if len(routes) > inst.K + extra:
            continue
        if any(sum(int(inst.demand[c]) for c in r) > inst.Q for r in routes):
            continue
        f = cost(inst, routes) + penalty * max(0, len(routes) - inst.K)
        if best is None or f < best:
            best = f
    return best


@pytest.mark.parametrize("seed", range(40))
@pytest.mark.parametrize("penalty", [0.0, 15.0, 1e6])
def test_penalized_matches_brute_force(seed, penalty):
    rng = random.Random(seed)
    n = rng.randint(3, 9)
    inst = rand_inst(rng, n, K=rng.randint(1, 3))
    tour = list(range(1, n + 1))
    rng.shuffle(tour)
    got, want = split_penalized(inst, tour, penalty, extra=2), brute_penalized(inst, tour, penalty, 2)
    if want is None:
        assert got is None
        return
    fit, c, routes = got
    assert fit == pytest.approx(want)
    assert c == pytest.approx(cost(inst, routes))
    assert fit == pytest.approx(c + penalty * max(0, len(routes) - inst.K))
    assert [x for r in routes for x in r] == tour
    assert len(routes) <= inst.K + 2


def test_huge_penalty_equals_hard_limit():
    rng = random.Random(3)
    inst = rand_inst(rng, 8, K=4)
    tour = list(range(1, 9))
    hard = split(inst, tour, inst.K)
    assert hard is not None
    fit, c, routes = split_penalized(inst, tour, 1e9)
    assert c == pytest.approx(hard[0]) and len(routes) <= inst.K and fit == pytest.approx(c)


def test_a_n45_k6_random_tours_now_get_a_finite_fitness():
    """Random tours are never 6-splittable here (0/300 measured), but they split into <= 8 routes."""
    inst = load_vrp("data/benchmarks/A-n45-k6.vrp")
    rng = random.Random(0)
    finite = 0
    for _ in range(50):
        tour = list(range(1, inst.n + 1))
        rng.shuffle(tour)
        r = split_penalized(inst, tour, penalty=200.0)
        if r is not None:
            finite += 1
            assert len(r[2]) <= inst.K + 2
    assert finite >= 45


from medidrone.split import split_both  # noqa: E402


def test_split_both_matches_the_two_separate_answers():
    hidden = 0
    for seed in range(300):
        rng = random.Random(seed)
        n = rng.randint(3, 9)
        inst = rand_inst(rng, n, K=rng.randint(1, 3))
        tour = list(range(1, n + 1))
        rng.shuffle(tour)
        pen = rng.choice([0.0, 10.0, 40.0])
        both = split_both(inst, tour, pen)
        pen_only = split_penalized(inst, tour, pen)
        hard = split(inst, tour, inst.K)
        assert (both is None) == (pen_only is None)
        if both is None:
            continue
        assert both[:3] == pen_only
        if hard is None:
            assert both[3] is None
        else:
            assert both[3][0] == pytest.approx(hard[0])
            assert len(both[3][1]) <= inst.K
            if len(both[2]) > inst.K:
                hidden += 1          # the penalized winner uses > K routes, yet a K-route cut exists
    assert hidden > 0                # the scenario that broke the old incumbent tracking is exercised
