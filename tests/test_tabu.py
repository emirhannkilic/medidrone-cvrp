import dataclasses
import math
import random

import pytest

from medidrone.clarke_wright import clarke_wright
from medidrone.exact import exact_cvrp
from medidrone.instance import load_medidrone, load_vrp
from medidrone.solution import check, cost
from medidrone.tabu import LAM_MAX, LAM_MIN, TSParams, TSState, adapt_lambda, fold_to_k, run_ts

A32 = "data/benchmarks/A-n32-k5.vrp"
A45 = "data/benchmarks/A-n45-k6.vrp"


def random_routes(inst, rng):
    """Random assignment of all customers into K slots (capacity ignored on purpose: overload must be handled too)."""
    custs = list(range(1, inst.n + 1))
    rng.shuffle(custs)
    routes = [[] for _ in range(inst.K)]
    for c in custs:
        routes[rng.randrange(inst.K)].append(c)
    return routes


def overload(inst, routes):
    return sum(max(0, sum(int(inst.demand[c]) for c in r) - inst.Q) for r in routes)


def arcs(routes):
    out = set()
    for r in routes:
        path = [0, *r, 0]
        out |= {frozenset(a) if a[0] != a[1] else frozenset([a[0]]) for a in zip(path, path[1:])}
    return out


def arc(a, b):
    return frozenset([a]) if a == b else frozenset([a, b])


@pytest.mark.parametrize("loader", [lambda: load_vrp(A32), load_medidrone], ids=["A-n32-k5", "medidrone"])
def test_every_move_delta_equals_full_recomputation(loader):
    """For every move of the neighbourhood: delta distance / overload == recomputed difference, the new solution
    is a valid partition of the customers, and the reported added arcs really are in the new solution."""
    inst = loader()
    rng = random.Random(5)
    seen_kinds = set()
    for _ in range(4):
        routes = random_routes(inst, rng)
        if _ == 0:
            routes[-1] = []                                  # make sure an empty slot exists
            for c in range(1, inst.n + 1):
                if not any(c in r for r in routes):
                    routes[0].append(c)
        st = TSState(inst, routes, n_neighbors=8)
        base_cost, base_over = cost(inst, st.routes), overload(inst, st.routes)
        assert st.dist == pytest.approx(base_cost) and st.over == base_over
        for dd, dover, added, removed, move in st.moves():
            new = st.copy()
            new.apply(move, dd, dover)
            assert sorted(c for r in new.routes for c in r) == list(range(1, inst.n + 1))
            assert len(new.routes) == inst.K
            assert cost(inst, new.routes) - base_cost == pytest.approx(dd, abs=1e-6), move
            assert overload(inst, new.routes) - base_over == dover, move
            new_arcs, old_arcs = arcs(new.routes), arcs(st.routes)
            assert all(arc(a, b) in new_arcs for a, b in added), move
            assert all(arc(a, b) in old_arcs for a, b in removed), move
            # bookkeeping stays consistent after applying
            assert new.dist == pytest.approx(cost(inst, new.routes))
            assert new.over == overload(inst, new.routes)
            seen_kinds.add(move[0])
    assert seen_kinds == {"rel", "swap", "2opt", "2s_a", "2s_b"}


def test_fold_to_k():
    inst = load_vrp(A45)
    cw = clarke_wright(inst)
    assert len(cw) == 7 and inst.K == 6                      # decision 28 Nov: CW is not repaired
    folded = fold_to_k(inst, cw)
    assert len(folded) == inst.K
    assert sorted(c for r in folded for c in r) == list(range(1, inst.n + 1))
    padded = fold_to_k(inst, [list(range(1, inst.n + 1))])          # fewer than K routes -> empty slots
    assert len(padded) == inst.K and sum(1 for r in padded if r) == 1


def test_run_ts_result_is_feasible_and_consistent():
    inst = load_vrp(A32)
    r = run_ts(inst, seed=1, time_limit=30, params=TSParams(max_iters=300), trace=True)
    assert r.best_sol is not None and check(inst, r.best_sol) == []
    assert r.best_cost == pytest.approx(cost(inst, r.best_sol))
    assert r.iters == 300
    costs = [c for _, c in r.trace]
    assert costs == sorted(costs, reverse=True) and costs[-1] == r.best_cost


def test_run_ts_is_deterministic_for_a_seed():
    inst = load_vrp(A32)
    a = run_ts(inst, 7, 30, TSParams(max_iters=100))
    b = run_ts(inst, 7, 30, TSParams(max_iters=100))
    assert a.best_sol == b.best_sol and a.best_cost == b.best_cost


def test_run_ts_removes_the_extra_route_of_clarke_wright():
    inst = load_vrp(A45)
    assert len(clarke_wright(inst)) > inst.K
    r = run_ts(inst, 1, 60, TSParams(max_iters=1500))
    assert r.best_sol is not None and check(inst, r.best_sol) == []


def test_run_ts_never_beats_and_usually_reaches_the_tiny_optimum():
    inst = load_vrp("data/tiny/T-n8-k3.vrp")
    opt, _ = exact_cvrp(inst)
    r = run_ts(inst, 1, 30, TSParams(max_iters=300))
    assert check(inst, r.best_sol) == []
    assert r.best_cost >= opt - 1e-9
    assert r.best_cost == pytest.approx(opt)


def test_run_ts_on_the_team_instance():
    inst = load_medidrone()
    r = run_ts(inst, 1, 60, TSParams(max_iters=200))
    assert r.best_sol is not None and check(inst, r.best_sol) == []


@pytest.mark.parametrize("kwargs", [dict(tenure_min=10, tenure_max=5), dict(tenure_min=0), dict(n_neighbors=0),
                                    dict(lam_init=0.0), dict(lam_factor=1.0), dict(lam_period=0)])
def test_invalid_params_are_rejected(kwargs):
    with pytest.raises(ValueError):
        TSParams(**kwargs)


def test_init_that_is_not_a_partition_is_rejected():
    inst = load_vrp(A32)
    with pytest.raises(ValueError):
        run_ts(inst, 1, 5, TSParams(max_iters=1), init=[[1, 2, 3]])          # customers missing
    with pytest.raises(ValueError):
        run_ts(inst, 1, 5, TSParams(max_iters=1), init=[list(range(1, inst.n + 1)), [1]])   # customer 1 twice


def test_adapt_lambda_direction_and_bounds():
    p = TSParams(lam_factor=2.0, lam_period=10)
    assert adapt_lambda(1.0, 10, p) == 0.5                                   # always feasible -> cheaper
    assert adapt_lambda(1.0, 0, p) == 2.0                                    # never feasible -> stricter
    assert adapt_lambda(1.0, 5, p) == 1.0                                    # mixed -> unchanged
    assert adapt_lambda(LAM_MAX, 0, p) == LAM_MAX                            # no overflow to inf (inf * 0 = nan)
    assert adapt_lambda(LAM_MIN, 10, p) == LAM_MIN


def test_run_ts_on_an_infeasible_instance_reports_no_solution():
    inst = dataclasses.replace(load_vrp(A32), K=3)                          # 3 * Q < total demand
    r = run_ts(inst, 1, 30, TSParams(max_iters=200))
    assert r.best_sol is None and r.best_cost == math.inf


def test_full_route_reversal_is_not_a_move():
    inst = load_vrp(A32)
    st = TSState(inst, fold_to_k(inst, clarke_wright(inst)), n_neighbors=inst.n - 1)
    for *_, move in st.moves():
        if move[0] == "2opt":
            r = st.routes[st.route_of[move[1]]]
            assert not (r[0] == move[1] and r[-1] == move[2]), move
