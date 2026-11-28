import os

import numpy as np
import pytest

from medidrone.instance import build_instance, load_vrp
from medidrone.solution import check, cost

VRP = """NAME : T-n5-k2
COMMENT : (test, No of trucks: 2, Optimal value: 20)
TYPE : CVRP
DIMENSION : 5
EDGE_WEIGHT_TYPE : EUC_2D
CAPACITY : 10
NODE_COORD_SECTION
 1 0 0
 2 3 4
 3 3 0
 4 0 4
 5 6 8
DEMAND_SECTION
1 0
2 5
3 5
4 6
5 4
DEPOT_SECTION
 1
 -1
EOF
"""


@pytest.fixture
def inst(tmp_path):
    p = tmp_path / "T-n5-k2.vrp"
    p.write_text(VRP)
    return load_vrp(str(p))


def test_parse(inst):
    assert (inst.name, inst.n, inst.Q, inst.K, inst.bks) == ("T-n5-k2", 4, 10, 2, 20.0)
    assert inst.demand.tolist() == [0, 5, 5, 6, 4]
    assert inst.dist[0, 1] == 5 and inst.dist[0, 4] == 10  # 3-4-5 triangles
    assert np.array_equal(inst.dist, inst.dist.T)


def test_nint_rounding():
    i = build_instance("r", [(0, 0), (1, 1)], [0, 1], 5, 1, nint=True)
    assert i.dist[0, 1] == 1.0          # sqrt(2)=1.414 -> 1
    i = build_instance("r", [(0, 0), (1, 1)], [0, 1], 5, 1, nint=False)
    assert i.dist[0, 1] == pytest.approx(2 ** 0.5)


def test_cost(inst):
    # routes [1,2] and [3,4]: (0->1)5 + (1->2)4 + (2->0)3 ; (0->3)4 + (3->4)5 + (4->0)10
    # nodes: 1=(3,4) 2=(3,0) 3=(0,4) 4=(6,8); d(3,4)=sqrt(36+16)=7.21 -> 7
    assert cost(inst, [[1, 2], [3, 4]]) == (5 + 4 + 3) + (4 + 7 + 10)


def test_check_ok(inst):
    assert check(inst, [[1, 2], [3, 4]]) == []


@pytest.mark.parametrize("sol,needle", [
    ([[1, 2], [3]], "never visited"),
    ([[1, 2], [3, 4, 1]], "visited twice"),
    ([[1, 2, 3], [4]], "load"),
    ([[1], [2], [3, 4]], "> K"),
    ([[1, 2], [3, 4], []], "empty"),
    ([[1, 2], [3, 9]], "invalid customer"),
    ([[0, 1], [2, 3, 4]], "invalid customer"),
])
def test_check_errors(inst, sol, needle):
    assert any(needle in e for e in check(inst, sol)), check(inst, sol)


REAL = "data/benchmarks/A-n32-k5.vrp"


@pytest.mark.skipif(not os.path.exists(REAL), reason="benchmark not downloaded")
def test_real_a_n32_k5():
    i = load_vrp(REAL)
    assert (i.n, i.Q, i.K) == (31, 100, 5)
    assert i.bks == 784.0


def test_best_value_comment(tmp_path):
    p = tmp_path / "T-n5-k2.vrp"
    p.write_text(VRP.replace("Optimal value: 20", "Best value: 21"))
    assert load_vrp(str(p)).bks == 21.0


def test_bks_csv_overrides_header(tmp_path):
    (tmp_path / "bks.csv").write_text("name,bks,source\nT-n5-k2,99,test\n")
    p = tmp_path / "T-n5-k2.vrp"
    p.write_text(VRP)                                   # header says Optimal value: 20
    assert load_vrp(str(p)).bks == 99.0


@pytest.mark.skipif(not os.path.exists("data/benchmarks/bks.csv"), reason="benchmarks not downloaded")
def test_benchmark_bks_values():
    got = {n: load_vrp(f"data/benchmarks/{n}.vrp").bks for n in ["A-n32-k5", "A-n45-k6", "A-n60-k9", "A-n80-k10"]}
    assert got == {"A-n32-k5": 784.0, "A-n45-k6": 944.0, "A-n60-k9": 1354.0, "A-n80-k10": 1763.0}
