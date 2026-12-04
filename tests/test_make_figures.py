import importlib
import json
import itertools
import math
import random

import pytest


@pytest.fixture
def mf(monkeypatch):
    monkeypatch.syspath_prepend("experiments")
    return importlib.import_module("make_figures")


def brute_force_p(d):
    """Independent check: average ranks by counting, then every sign assignment enumerated."""
    d = [v for v in d if v != 0]
    a = [abs(v) for v in d]
    ranks = [sum(u < v for u in a) + (sum(u == v for u in a) + 1) / 2 for v in a]
    mean = sum(ranks) / 2
    observed = abs(sum(r for r, v in zip(ranks, d) if v > 0) - mean)
    hits = sum(abs(sum(r for r, s in zip(ranks, signs) if s) - mean) >= observed - 1e-9
               for signs in itertools.product([False, True], repeat=len(d)))
    return hits / 2 ** len(d)


def test_wilcoxon_known_example(mf):
    """Darwin's paired plant heights as used in the scipy documentation: statistic 24, exact p = 0.041259765625."""
    d = [6, 8, 14, 16, 23, 24, 28, 29, 41, -48, 49, 56, 60, -67, 75]
    r = mf.wilcoxon_signed_rank(d, [0] * len(d))
    assert r["statistic"] == 24 and r["w_minus"] == 24 and r["n"] == 15
    assert r["p"] == pytest.approx(0.041259765625, abs=1e-15)


def test_wilcoxon_matches_brute_force_with_ties_and_zeros(mf):
    rng = random.Random(3)
    for _ in range(200):
        n = rng.randint(1, 10)
        x = [rng.choice([780, 784, 790, 800]) for _ in range(n)]     # few distinct values: many ties and zeros
        y = [rng.choice([784, 786, 790]) for _ in range(n)]
        d = [a - b for a, b in zip(x, y)]
        r = mf.wilcoxon_signed_rank(x, y)
        if all(v == 0 for v in d):
            assert r["p"] == 1.0 and r["n"] == 0
        else:
            assert r["p"] == pytest.approx(brute_force_p(d), abs=1e-12)
        assert r["x_lower"] + r["y_lower"] + r["ties"] == n
        assert r["w_plus"] + r["w_minus"] == r["n"] * (r["n"] + 1) / 2


def test_wilcoxon_extremes_and_symmetry(mf):
    ten = mf.wilcoxon_signed_rank(list(range(11, 21)), [0] * 10)      # every difference positive, all distinct
    assert ten["p"] == pytest.approx(2 / 1024) and ten["statistic"] == 0 and ten["y_lower"] == 10
    x, y = [827, 829, 827, 830, 835], [784, 784, 790, 784, 784]
    assert mf.wilcoxon_signed_rank(x, y)["p"] == mf.wilcoxon_signed_rank(y, x)["p"]
    tied = mf.wilcoxon_signed_rank([784.0] * 10, [784.0] * 10)
    assert tied == {"x_lower": 0, "y_lower": 0, "ties": 10, "n": 0, "w_plus": 0.0, "w_minus": 0.0,
                    "statistic": 0.0, "p": 1.0}


def write_runs(path, spec):
    """spec: (instance, algo, seed, cost or None, bks or None, trace or None). Writes the CSV and the details JSONs
    the way run_main does."""
    common, run_main = importlib.import_module("common"), importlib.import_module("run_main")
    rows = []
    for name, algo, seed, c, bks, trace in spec:
        feasible = c is not None and not (algo == "cw" and name == "A-n45-k6")
        cost = math.nan if c is None else c
        rows.append({"instance": name, "algo": algo, "seed": seed, "params_id": "default", "cost": cost, "bks": bks,
                     "gap_pct": 100 * (cost - bks) / bks if bks else math.nan, "time_s": 0.01 if algo == "cw" else 30.0,
                     "iters": 1, "feasible": feasible, "hardware": "test"})
        if trace is not None:
            p = run_main.details_path(path, name, algo, seed)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"trace": trace}))
    common.append_rows(path, rows)


@pytest.fixture
def runs_csv(mf, tmp_path):
    path = tmp_path / "runs.csv"
    write_runs(path, [
        ("A-n32-k5", "cw", 0, 842.0, 784.0, None),
        ("A-n32-k5", "ga", 1, 827.0, 784.0, [[0.1, 900.0], [2.5, 827.0]]),
        ("A-n32-k5", "ga", 2, 829.0, 784.0, [[0.1, 900.0], [3.5, 829.0]]),
        ("A-n32-k5", "ts", 1, 784.0, 784.0, [[0.01, 800.0], [0.2, 784.0]]),
        ("A-n32-k5", "ts", 2, 784.0, 784.0, [[0.01, 800.0], [0.4, 784.0]]),
        ("A-n45-k6", "cw", 0, 1000.0, 944.0, None),                     # 7 routes > K: not K-feasible
        ("A-n45-k6", "ga", 1, None, 944.0, []),                          # no K-feasible solution
        ("A-n45-k6", "ga", 2, 975.0, 944.0, [[5.0, 975.0]]),
        ("A-n45-k6", "ts", 1, 944.0, 944.0, [[0.2, 944.0]]),
        ("A-n45-k6", "ts", 2, 944.0, 944.0, [[0.3, 944.0]]),
        ("medidrone-n100", "ga", 1, 2345.25, None, [[1.0, 2345.25]]),
        ("medidrone-n100", "ts", 1, 2300.5, None, [[0.5, 2300.5]]),
    ])
    return path


def test_summary_rows(mf, runs_csv):
    rows = {(r["instance"], r["algo"]): r for r in mf.summary_rows(runs_csv)}
    assert [k for k in rows][:3] == [("A-n32-k5", "cw"), ("A-n32-k5", "ga"), ("A-n32-k5", "ts")]   # report order
    ga = rows["A-n32-k5", "ga"]
    assert (ga["best"], ga["mean"], ga["feasible"], ga["runs"]) == (827.0, 828.0, 2, 2)
    assert ga["std"] == pytest.approx(math.sqrt(2)) and ga["best_gap"] == pytest.approx(100 * 43 / 784)
    assert ga["last_improvement"] == 3.0 and rows["A-n32-k5", "ts"]["last_improvement"] == pytest.approx(0.3)
    cw45 = rows["A-n45-k6", "cw"]
    assert cw45["feasible"] == 0 and cw45["best"] == 1000.0                  # shown for reference
    ga45 = rows["A-n45-k6", "ga"]
    assert (ga45["feasible"], ga45["best"], ga45["mean"]) == (1, 975.0, 975.0) and math.isnan(ga45["std"])
    assert math.isnan(rows["medidrone-n100", "ts"]["best_gap"])              # no best-known value


def test_summary_table_text(mf, runs_csv):
    text = mf.summary_table(mf.summary_rows(runs_csv))
    lines = text.splitlines()
    assert lines[0].startswith("| Instance | Method | Feasible |") and lines[1] == "|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|"
    assert "| A-n45-k6 | CW | 0/1† | 1000 |" in text and "|  | GA | 1/2 | 975 |" in text     # name only once
    assert "| MediDrone | GA | 1/1 | 2345.2 |" in text and "|  | TS | 1/1 | 2300.5 | 2300.5 | – | – | – |" in text
    assert text.rstrip().endswith("{#tbl:summary}") and "2 seeds per metaheuristic" in text


def test_wilcoxon_rows_drop_infeasible_pairs(mf, runs_csv):
    rows = {r["instance"]: r for r in mf.wilcoxon_rows(runs_csv)}
    assert rows["A-n32-k5"]["pairs"] == 2 and rows["A-n32-k5"]["y_lower"] == 2 and rows["A-n32-k5"]["p"] == 0.5
    assert rows["A-n45-k6"]["pairs"] == 1 and rows["A-n45-k6"]["dropped"] == 1
    table = mf.wilcoxon_table(list(rows.values()))
    assert "| A-n45-k6 | 1 (−1) |" in table and "no difference" in table and "{#tbl:wilcoxon}" in table


def test_wilcoxon_table_verdict_direction(mf):
    base = {"instance": "X", "pairs": 10, "dropped": 0, "median_diff": 5.0, "x_lower": 0, "y_lower": 10,
            "ties": 0, "n": 10, "statistic": 0.0}
    ts_better = mf.wilcoxon_table([{**base, "w_plus": 55.0, "w_minus": 0.0, "p": 0.002}])
    ga_better = mf.wilcoxon_table([{**base, "w_plus": 0.0, "w_minus": 55.0, "p": 0.002}])
    assert "TS lower" in ts_better and "GA lower" in ga_better


def test_tiny_table(mf):
    summary = [
        {"instance": "T-n8-k3", "algo": "cw", "optimum": 333.0, "runs": 1, "reached": 0,
         "median_time_to_opt": math.nan, "worst_cost": 338.0},
        {"instance": "T-n8-k3", "algo": "ga", "optimum": 333.0, "runs": 10, "reached": 10,
         "median_time_to_opt": 0.0152, "worst_cost": 333.0},
        {"instance": "T-n8-k3", "algo": "ts", "optimum": 333.0, "runs": 10, "reached": 9,
         "median_time_to_opt": 0.002, "worst_cost": 340.0},
    ]
    text = mf.tiny_table(summary)
    assert "| T-n8-k3 | 333 | 338 (+1.5 %) | 10/10 | 15.2 | 9/10 | 2.0 |" in text and "{#tbl:tiny}" in text


def test_slope_table(mf):
    rows = [{"measure": m, "n": n, "seconds_per_unit": 1e-6 * n ** p}
            for m, p in {"ga_generation": 2, "ts_iteration": 1, "ts_move_delta": 0, "ts_move_full": 1}.items()
            for n in (25, 50, 100, 200)]
    text = mf.slope_table(rows)
    assert "| GA generation | 2 | 2.00 | 2.00 |" in text and "| TS move, delta | 0 | 0.00 | 0.00 |" in text
    assert "25, 50, 100, 200" in text and "{#tbl:slopes}" in text


def test_wilcoxon_rejects_bad_input(mf):
    with pytest.raises(ValueError, match="equal lengths"):
        mf.wilcoxon_signed_rank([1, 2], [1])
    with pytest.raises(ValueError, match="NaN"):
        mf.wilcoxon_signed_rank([1, math.nan], [1, 2])


def test_main_writes_what_its_inputs_allow(mf, runs_csv, tmp_path):
    missing = str(tmp_path / "missing.csv")
    out = mf.main(["--runs", str(runs_csv), "--tiny", missing, "--scaling", missing, "--ga-tuning", missing,
                   "--tables", str(tmp_path / "tables"), "--figures", str(tmp_path / "figures")])
    made = {p.replace("\\", "/").split("/")[-1] for p in out["made"]}
    skipped = {p.replace("\\", "/").split("/")[-1] for p in out["skipped"]}
    assert made == {"instances.md", "summary.md", "wilcoxon.md", "instance_medidrone.pdf"}
    # the fixture has no A-n60-k9 runs and no MediDrone solutions; tiny / scaling / tuning inputs are missing
    assert skipped == {"convergence_A-n60-k9.pdf", "routes_ga.pdf", "routes_ts.pdf", "routes.md", "tiny.md",
                       "slopes.md", "scaling.pdf", "sensitivity_ga.pdf"}
    assert (tmp_path / "tables" / "summary.md").read_text(encoding="utf-8").startswith("| Instance | Method |")


def test_best_runs_and_routes_table(mf, tmp_path):
    common = importlib.import_module("common")
    from medidrone.clarke_wright import clarke_wright
    from medidrone.solution import cost
    from medidrone.viz import crossing_summary
    team = common.load_instance(common.MEDIDRONE)
    sol = clarke_wright(team)
    c = cost(team, sol)
    path = tmp_path / "runs.csv"
    write_runs(path, [(common.MEDIDRONE, "ts", 1, c + 5.0, None, [[0.1, c + 5.0]]),
                      (common.MEDIDRONE, "ts", 2, c, None, [[0.2, c]])])
    for seed in (1, 2):                                # run_main stores the solution next to the trace
        p = importlib.import_module("run_main").details_path(path, common.MEDIDRONE, "ts", seed)
        p.write_text(json.dumps({"trace": [], "solution": sol}))
    best = mf.best_runs(path, common.MEDIDRONE)
    assert list(best) == ["ts"] and best["ts"][:2] == (2, c)          # the lower cost wins
    s = crossing_summary(team, sol)
    text = mf.routes_table(team, best, seeds=2)
    assert f"| TS | 2 | {c:.1f} | {s['routes']} / {team.K} | {s['routes_crossing']} | {s['crossings']} |" in text
    assert "at least 11 crossing routes and 22 crossings" in text


def test_instances_table(mf):
    text = mf.instances_table()
    assert "| A-n45-k6 | 44 | 100 | 6 | 593 | 98.8 | 944 |" in text and "| T-n8-k3 |" in text
    assert "| MediDrone | 100 | 100 | 18 |" in text and "{#tbl:instances}" in text
