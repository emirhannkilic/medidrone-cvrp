import csv
import importlib.util
import math
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("common", Path("experiments/common.py"))
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)


@pytest.fixture(scope="module")
def a32():
    return common.load_instance("A-n32-k5")


@pytest.fixture(scope="module")
def a45():
    return common.load_instance("A-n45-k6")


def test_budgets_follow_d7():
    got = {name: common.budget(common.load_instance(name)) for name in common.MAIN_INSTANCES}
    assert got == {"A-n32-k5": 30.0, "A-n45-k6": 30.0, "A-n60-k9": 60.0, "A-n80-k10": 60.0, "medidrone-n100": 60.0}


def test_instances_load_by_name():
    assert common.load_instance("medidrone-n100").side is not None
    assert [common.load_instance(t).n for t in common.TINY] == [7, 8, 9]


def test_seed_rules():
    assert common.check_seeds(range(1, 11), final=True) == list(range(1, 11))
    assert common.check_seeds([1000, 1004], final=False) == [1000, 1004]
    for bad in ([0], [11], [1000]):
        with pytest.raises(ValueError):
            common.check_seeds(bad, final=True)
    with pytest.raises(ValueError):
        common.check_seeds([5, 1000], final=False)


def test_row_from_a_feasible_solution(a32):
    r = common.run_one(a32, "cw", 0, 0)
    row = common.row_from_result(a32, "cw", 0, "default", r, "hw")
    assert list(row) == common.FIELDS
    assert row["feasible"] is True and row["cost"] == 842.0
    assert row["gap_pct"] == pytest.approx(100 * (842 - 784) / 784)


def test_cw_with_too_many_routes_is_recorded_as_infeasible(a45):
    r = common.run_one(a45, "cw", 0, 0)
    assert len(r.best_sol) == a45.K + 1
    row = common.row_from_result(a45, "cw", 0, "default", r, "hw")
    assert row["feasible"] is False and row["cost"] == r.best_cost


def test_gate_rejects_invalid_metaheuristic_solutions(a32, a45):
    sol = common.run_one(a32, "cw", 0, 0).best_sol
    missing = [route[:] for route in sol]
    missing[0].pop()
    with pytest.raises(RuntimeError):            # a customer is never visited
        common.make_row(a32, "ts", 1, "default", missing, 0.0, 1.0, 1, "hw")
    too_many = common.run_one(a45, "cw", 0, 0).best_sol
    with pytest.raises(RuntimeError):            # more than K routes is only tolerated for the CW baseline
        common.make_row(a45, "ga", 1, "default", too_many, 997.0, 1.0, 1, "hw")
    with pytest.raises(RuntimeError):            # claimed cost differs from the recomputed one
        common.make_row(a32, "ts", 1, "default", sol, 841.0, 1.0, 1, "hw")


def test_run_without_feasible_solution_is_recorded():
    inst = common.load_instance("T-n8-k3")
    row = common.make_row(inst, "ga", 1, "default", None, math.inf, 1.0, 5, "hw")
    assert row["feasible"] is False and math.isnan(row["cost"]) and math.isnan(row["gap_pct"])


@pytest.mark.parametrize("algo", ["ga", "ts"])
def test_metaheuristics_pass_the_gate(algo):
    inst = common.load_instance("T-n8-k3")
    r = common.run_one(inst, algo, 1, 0.3)
    row = common.row_from_result(inst, algo, 1, "default", r, common.hardware())
    assert row["feasible"] is True and row["cost"] >= 333   # the exact optimum is a lower bound


def test_append_rows_writes_one_header(tmp_path, a32):
    row = common.row_from_result(a32, "cw", 0, "default", common.run_one(a32, "cw", 0, 0), "hw")
    path = tmp_path / "sub" / "runs.csv"
    common.append_rows(path, [row])
    common.append_rows(path, [row, row])
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3 and list(rows[0]) == common.FIELDS


def test_append_rows_refuses_another_schema(tmp_path, a32):
    path = tmp_path / "other.csv"
    path.write_text("a,b\n1,2\n")
    row = common.row_from_result(a32, "cw", 0, "default", common.run_one(a32, "cw", 0, 0), "hw")
    with pytest.raises(ValueError):
        common.append_rows(path, [row])


def test_hardware_and_workers():
    assert "logical cores" in common.hardware()
    assert common.default_workers() >= 1
