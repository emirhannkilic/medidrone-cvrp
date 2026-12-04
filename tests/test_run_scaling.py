import importlib

import numpy as np
import pytest

from medidrone.instance import make_medidrone


@pytest.fixture
def scaling(monkeypatch):
    monkeypatch.syspath_prepend("experiments")
    return importlib.import_module("run_scaling")


@pytest.fixture(scope="module")
def small():
    return make_medidrone(seed=2000, n=25)


def test_ga_generation_time(scaling, small):
    seconds, units = scaling.ga_generation_time(small, gens=3)
    assert units == 2 and 0 < seconds < 5


def test_ts_iteration_time(scaling, small):
    seconds, units = scaling.ts_iteration_time(small)
    assert units >= 10 and 0 < seconds < 1


def test_ts_move_times_check_every_sampled_delta(scaling, small):
    delta, full, moves = scaling.ts_move_times(small)     # raises if a delta disagrees with the recomputation
    assert moves > 0 and 0 < delta and 0 < full


def test_fit_slope_recovers_the_exponent(scaling):
    ns = np.array([25.0, 50.0, 100.0, 400.0])
    assert scaling.fit_slope(ns, 3e-7 * ns ** 2) == pytest.approx(2.0)
    rows = [{"measure": "ts_iteration", "n": n, "seconds_per_unit": 1e-4 * n * f}
            for n in (25, 50, 100, 200) for f in (0.9, 1.0, 1.1)]       # medians are 1e-4 * n
    assert scaling.slopes(rows)["ts_iteration"] == pytest.approx(1.0)
    assert scaling.slopes(rows, min_n=100)["ts_iteration"] == pytest.approx(1.0)


def test_smoke_run_writes_four_measures_per_instance(scaling, tmp_path):
    out = tmp_path / "scaling.csv"
    rows = scaling.main(["--ns", "20", "30", "--reps", "1", "--ga-gens", "2", "--out", str(out)])
    assert len(rows) == 2 * 4 and len(scaling.read_rows(out)) == 8
    assert {r["measure"] for r in rows} == set(scaling.PREDICTED)


def test_reduced_measurement_cannot_overwrite_the_final_file(scaling):
    with pytest.raises(SystemExit):
        scaling.main(["--ns", "25", "--reps", "1"])
    with pytest.raises(SystemExit):
        scaling.main(["--ga-gens", "1", "--out", "x.csv"])
