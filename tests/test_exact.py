import pytest

from medidrone.exact import exact_cvrp
from medidrone.instance import build_instance, load_vrp
from medidrone.solution import check, cost


@pytest.mark.parametrize(("n", "optimum"), [(7, 333), (8, 352), (9, 327)])
def test_tiny_optimum(n, optimum):
    inst = load_vrp(f"data/tiny/T-n{n + 1}-k3.vrp")
    best_cost, routes = exact_cvrp(inst)
    assert inst.n == n and inst.bks == optimum
    assert check(inst, routes) == []
    assert best_cost == cost(inst, routes) == optimum


def test_exact_respects_fleet_limit_even_if_total_demand_fits():
    inst = build_instance("no-packing", [(0, 0), (1, 0), (2, 0), (3, 0)], [0, 2, 2, 2], 3, 2)
    assert exact_cvrp(inst) is None


def test_exact_may_use_fewer_than_k_routes():
    inst = build_instance("one-route", [(0, 0), (1, 0), (10, 0)], [0, 1, 1], 2, 2)
    best_cost, routes = exact_cvrp(inst)
    assert check(inst, routes) == []
    assert len(routes) == 1
    assert best_cost == cost(inst, routes) == 20
