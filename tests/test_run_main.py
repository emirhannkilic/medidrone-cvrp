import csv
import importlib
import json

import pytest


@pytest.fixture
def run_main(monkeypatch):
    # A plain import (experiments/ on sys.path) so worker processes can unpickle run_main.one_run.
    monkeypatch.syspath_prepend("experiments")
    return importlib.import_module("run_main")


def read_rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def test_plan_runs_long_instances_first_with_ga_and_ts_side_by_side(run_main):
    jobs = run_main.plan(["A-n32-k5", "A-n60-k9"], ["ga", "ts"], [1, 2], None, "hw", set())
    keys = [(name, algo, seed, t) for name, algo, seed, t, _ in jobs]
    assert keys[:6] == [("A-n60-k9", "cw", 0, 0.0), ("A-n32-k5", "cw", 0, 0.0),
                        ("A-n60-k9", "ga", 1, 60.0), ("A-n60-k9", "ts", 1, 60.0),
                        ("A-n32-k5", "ga", 1, 30.0), ("A-n32-k5", "ts", 1, 30.0)]
    assert len(jobs) == 2 + 2 * 2 * 2
    skip = {("A-n60-k9", "cw", 0, "default"), ("A-n32-k5", "ts", 2, "default")}
    assert len(run_main.plan(["A-n32-k5", "A-n60-k9"], ["ga", "ts"], [1, 2], None, "hw", skip)) == len(jobs) - 2


def test_smoke_run_writes_rows_and_details_and_resumes(run_main, tmp_path):
    out = tmp_path / "runs.csv"
    args = ["--instances", "A-n32-k5", "--seeds", "1", "2", "--time", "0.3", "--workers", "1", "--out", str(out)]
    new = run_main.main(args)
    rows = read_rows(out)
    assert len(new) == len(rows) == 1 + 2 * 2                      # CW once + GA/TS x 2 seeds
    assert {(r["algo"], r["seed"]) for r in rows} == {("cw", "0"), ("ga", "1"), ("ga", "2"), ("ts", "1"), ("ts", "2")}
    assert all(r["feasible"] == "True" and float(r["cost"]) >= 784 for r in rows)
    details = json.loads((tmp_path / "runs" / "A-n32-k5" / "ts_s2.json").read_text())
    assert details["solution"] and details["trace"] and details["cost"] == float(
        next(r["cost"] for r in rows if r["algo"] == "ts" and r["seed"] == "2"))
    assert run_main.main(args) == []                                # restart: nothing left to do
    assert len(read_rows(out)) == len(rows)


def test_parallel_workers(run_main, tmp_path):
    out = tmp_path / "par.csv"
    run_main.main(["--instances", "A-n32-k5", "--algos", "ts", "--seeds", "1", "2", "--time", "0.3",
                   "--workers", "2", "--out", str(out)])
    assert sorted((r["algo"], r["seed"]) for r in read_rows(out)) == [("cw", "0"), ("ts", "1"), ("ts", "2")]


def test_guards(run_main):
    with pytest.raises(SystemExit):                 # a shortened budget may not write the final results file
        run_main.main(["--time", "1"])
    with pytest.raises(ValueError):                 # tuning seeds are not allowed in the final experiment
        run_main.main(["--seeds", "1000", "1001", "--out", "x.csv"])
