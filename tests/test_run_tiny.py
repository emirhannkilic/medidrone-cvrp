import importlib
import json
import math

import pytest


@pytest.fixture
def tiny(monkeypatch):
    monkeypatch.syspath_prepend("experiments")
    return importlib.import_module("run_tiny")


@pytest.fixture
def common(monkeypatch):
    monkeypatch.syspath_prepend("experiments")
    return importlib.import_module("common")


def test_exact_optima_match_the_files(tiny):
    assert tiny.verify_optima() == {"T-n8-k3": 333, "T-n9-k3": 352, "T-n10-k3": 327}


def test_smoke_run_and_summary(tiny, tmp_path):
    out = tmp_path / "tiny.csv"
    summary = tiny.main(["--seeds", "1", "2", "--time", "0.3", "--workers", "1", "--out", str(out)])
    assert [(s["instance"], s["algo"]) for s in summary] == [
        (name, algo) for name in ("T-n8-k3", "T-n9-k3", "T-n10-k3") for algo in ("cw", "ga", "ts")]
    for s in summary:
        assert s["runs"] == (1 if s["algo"] == "cw" else 2)
        assert 0 <= s["reached"] <= s["runs"] and s["worst_cost"] >= s["optimum"]
        if s["reached"] and s["algo"] != "cw":     # CW stores no trace, so it has no time to optimum
            assert 0 <= s["median_time_to_opt"] <= 0.3 + 0.5


def fake_run(common, path, cost, seed=1, trace=None):
    inst = common.load_instance("T-n8-k3")
    row = {"instance": inst.name, "algo": "ts", "seed": seed, "params_id": "default", "cost": cost, "bks": inst.bks,
           "gap_pct": 0.0, "time_s": 1.0, "iters": 1, "feasible": True, "hardware": "hw"}
    common.append_rows(path, [row])
    if trace is not None:
        details = path.with_suffix("") / inst.name / f"ts_s{seed}.json"
        details.parent.mkdir(parents=True, exist_ok=True)
        details.write_text(json.dumps({"trace": trace}))


def test_summary_reads_time_to_optimum_from_the_trace(tiny, common, tmp_path):
    out = tmp_path / "t.csv"
    fake_run(common, out, 333.0, seed=1, trace=[[0.1, 350.0], [0.4, 333.0]])
    fake_run(common, out, 340.0, seed=2, trace=[[0.1, 340.0]])
    fake_run(common, out, float("nan"), seed=3)                      # no K-feasible solution in that run
    (s,) = tiny.summarize(out)
    assert (s["runs"], s["reached"], s["median_time_to_opt"], s["worst_cost"]) == (3, 1, 0.4, 340.0)
    assert math.isnan(tiny.time_to_optimum(tmp_path / "missing.json", 333))


def test_cost_below_the_optimum_is_a_bug(tiny, common, tmp_path):
    out = tmp_path / "bad.csv"
    fake_run(common, out, 300.0)
    with pytest.raises(RuntimeError):
        tiny.summarize(out)


def test_shortened_budget_needs_another_output(tiny):
    with pytest.raises(SystemExit):
        tiny.main(["--time", "1"])
