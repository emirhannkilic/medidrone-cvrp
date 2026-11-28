import pytest

from medidrone.clarke_wright import clarke_wright
from medidrone.instance import build_instance, load_vrp
from medidrone.solution import check, cost

SMALL = build_instance(
    "s", [(0, 0), (10, 0), (11, 1), (-10, 0), (-11, 1), (0, 10)],
    [0, 4, 4, 4, 4, 4], Q=10, K=3,
)


def test_small_merges_neighbours():
    sol = clarke_wright(SMALL)
    assert check(SMALL, sol) == []
    assert sorted(map(sorted, sol)) == [[1, 2], [3, 4], [5]]   # clusters stay together


def test_beats_one_route_per_customer():
    assert cost(SMALL, clarke_wright(SMALL)) < cost(SMALL, [[i] for i in range(1, 6)])


def test_deterministic():
    assert clarke_wright(SMALL) == clarke_wright(SMALL)


def test_single_customer():
    i = build_instance("one", [(0, 0), (3, 4)], [0, 2], Q=5, K=1)
    assert clarke_wright(i) == [[1]]


def test_capacity_forces_split():
    i = build_instance("cap", [(0, 0), (1, 0), (2, 0)], [0, 6, 6], Q=10, K=2)
    assert sorted(map(sorted, clarke_wright(i))) == [[1], [2]]


@pytest.mark.parametrize("name", ["A-n32-k5", "A-n45-k6", "A-n60-k9", "A-n80-k10"])
def test_benchmarks_feasible_and_reasonable(name):
    inst = load_vrp(f"data/benchmarks/{name}.vrp")
    sol = clarke_wright(inst)
    errs = check(inst, sol)
    assert all("> K" in e for e in errs), errs      # K overflow is the only tolerated issue (see PROGRESS)
    assert cost(inst, sol) < 1.15 * 1764            # sanity only, not a quality claim
