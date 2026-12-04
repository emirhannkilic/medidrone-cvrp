import math

import numpy as np
import pytest

from medidrone.clarke_wright import clarke_wright
from medidrone.instance import build_instance, euclid_matrix, load_medidrone, load_vrp
from medidrone.solution import cost
from medidrone.viz import (PALETTE, crossing_summary, plot_convergence, plot_instance, plot_routes, plot_scaling,
                           plot_sensitivity, route_colors, route_crossings, seed_band, tie_offsets, trace_on_grid)


@pytest.fixture(scope="module")
def two_sides():
    # depot (Asia), 1 Europe, 2 Asia, 3 Europe
    coords = [(500, 500), (100, 500), (900, 500), (200, 800)]
    side = np.array([1, 0, 1, 0], dtype=np.int8)
    return build_instance("toy", coords, [0, 10, 10, 10], Q=100, K=3, side=side)


@pytest.fixture(scope="module")
def medidrone():
    return load_medidrone()


def test_route_crossings_by_hand(two_sides):
    assert route_crossings(two_sides, [2]) == 0          # stays in Asia
    assert route_crossings(two_sides, [1]) == 2          # out and back
    assert route_crossings(two_sides, [1, 3]) == 2       # both European customers in one trip
    assert route_crossings(two_sides, [1, 2, 3]) == 4    # Europe -> Asia -> Europe


def test_crossing_summary_by_hand(two_sides):
    assert crossing_summary(two_sides, [[1, 3], [2]]) == {"routes": 2, "routes_crossing": 1, "crossings": 2, "mixed": 0}
    assert crossing_summary(two_sides, [[1, 2, 3]]) == {"routes": 1, "routes_crossing": 1, "crossings": 4, "mixed": 1}


def test_crossings_explain_the_penalty(medidrone):
    """cost with penalty - Euclidean cost == P * number of crossings (P recovered from the distance matrix)."""
    sol = clarke_wright(medidrone)
    euclid = euclid_matrix(medidrone.coords, nint=False)
    penalty = float((medidrone.dist - euclid).max())
    assert penalty == pytest.approx(150.0)
    plain = sum(euclid[a, b] for r in sol for a, b in zip([0, *r], [*r, 0]))
    paid = cost(medidrone, sol) - plain
    assert paid == pytest.approx(penalty * crossing_summary(medidrone, sol)["crossings"])


def test_benchmarks_have_no_strait():
    inst = load_vrp("data/benchmarks/A-n32-k5.vrp")
    with pytest.raises(ValueError):
        crossing_summary(inst, clarke_wright(inst))


@pytest.mark.parametrize("n_routes", range(1, 21))
def test_neighbouring_routes_get_different_colours(n_routes):
    """Routes placed around the depot in angle order: every pair of angular neighbours differs in colour."""
    k = n_routes
    coords = [(500, 500)] + [(500 + 300 * math.cos(2 * math.pi * i / k), 500 + 300 * math.sin(2 * math.pi * i / k))
                             for i in range(k)]
    inst = build_instance("ring", coords, [0] + [1] * k, Q=10, K=k)
    sol = [[i + 1] for i in range(k)]
    colors = route_colors(inst, sol)
    assert set(colors) <= set(PALETTE)
    if k > 1:
        assert all(colors[i] != colors[(i + 1) % k] for i in range(k))
    if k <= len(PALETTE):
        assert len(set(colors)) == k


def test_trace_on_grid_is_a_step_function():
    got = trace_on_grid([(1.0, 10.0), (3.0, 7.0)], np.array([0.0, 1.0, 2.0, 3.0, 5.0]))
    assert np.isnan(got[0])
    assert got[1:].tolist() == [10.0, 10.0, 7.0, 7.0]
    assert np.isnan(trace_on_grid([], np.array([0.0, 1.0]))).all()


def test_seed_band_starts_when_every_seed_is_feasible():
    """Seed 1 is feasible early at a good cost, seed 2 only later at a worse one: a median over the feasible seeds
    so far would jump up at t = 1. The band starts at t = 1 instead and never rises."""
    traces = [[(0.1, 950.0), (2.0, 944.0)], [(1.0, 990.0), (3.0, 960.0)]]
    grid = np.array([0.5, 1.0, 2.0, 3.0, 4.0])
    med, lo, hi = seed_band(traces, grid)
    assert np.isnan([med[0], lo[0], hi[0]]).all()
    assert med[1:].tolist() == [970.0, 967.0, 952.0, 952.0]
    assert lo[1:].tolist() == [950.0, 944.0, 944.0, 944.0]
    assert hi[1:].tolist() == [990.0, 990.0, 960.0, 960.0]
    assert np.isnan(seed_band([traces[0], []], grid)[0]).all()   # a seed that is never feasible: no curve


def test_plot_scaling_fits_the_slope(tmp_path):
    ns = [25, 50, 100, 200]
    curves = {"quadratic": (ns, [1e-6 * n ** 2 for n in ns]), "constant": (ns, [3e-6] * 4)}
    fitted = plot_scaling(curves, str(tmp_path / "s.png"), predicted={"quadratic": 2})
    assert fitted["quadratic"] == pytest.approx(2.0) and fitted["constant"] == pytest.approx(0.0, abs=1e-9)
    assert (tmp_path / "s.png").stat().st_size > 1000


def test_plot_scaling_fit_min_n_ignores_small_n(tmp_path):
    """Linear below n = 100, quadratic from there on: the fit over n >= 100 sees only the quadratic part."""
    ns = [25, 50, 100, 200, 400]
    ts = [1e-4 * n if n < 100 else 1e-6 * n ** 2 for n in ns]
    whole = plot_scaling({"t": (ns, ts)}, str(tmp_path / "a.png"))
    large = plot_scaling({"t": (ns, ts)}, str(tmp_path / "b.png"), fit_min_n=100)
    assert large["t"] == pytest.approx(2.0) and whole["t"] < 1.9
    one_point = plot_scaling({"t": (ns, ts)}, str(tmp_path / "c.png"), fit_min_n=400)
    assert math.isnan(one_point["t"])                    # a single point has no slope


def test_tie_offsets_spread_only_equal_values():
    off = tie_offsets([5.0, 3.0, 5.0, 4.0, 5.0], step=0.2)
    assert off[1] == 0 and off[3] == 0                         # no tie: on the row
    assert sorted(off[[0, 2, 4]]) == pytest.approx([-0.2, 0.0, 0.2])
    assert sorted(tie_offsets([1.0, 1.0])) == pytest.approx([-0.08, 0.08])   # symmetric around the row


def test_plot_sensitivity_means_and_missing_config(tmp_path):
    panels = {"I1": {"base": [1.0, 2.0, 3.0], "big": [4.0, 4.0]}, "I2": {"base": [0.5], "big": [1.5, 2.5]}}
    rows = [("base", "x = 1 (default)"), ("big", "x = 2"), None, ("base", "y = 1 (default)")]
    means = plot_sensitivity(panels, rows, str(tmp_path / "s.png"), default="base")
    assert means == {"I1": {"base": 2.0, "big": 4.0}, "I2": {"base": 0.5, "big": 2.0}}
    assert (tmp_path / "s.png").stat().st_size > 1000
    noted = plot_sensitivity(panels, rows, str(tmp_path / "n.pdf"), notes={"I1": {"base": "120"}},
                             notes_title="generations")
    assert noted == means and (tmp_path / "n.pdf").stat().st_size > 1000
    with pytest.raises(ValueError, match="I2"):
        plot_sensitivity({"I1": panels["I1"], "I2": {"base": [1.0]}}, rows, str(tmp_path / "t.png"))


def test_plots_write_files(tmp_path, medidrone):
    bench = load_vrp("data/benchmarks/A-n32-k5.vrp")
    targets = {
        "instance_md.png": lambda p: plot_instance(medidrone, p),
        "instance_bench.png": lambda p: plot_instance(bench, p),
        "routes_md.png": lambda p: plot_routes(medidrone, clarke_wright(medidrone), p),
        "routes_bench.pdf": lambda p: plot_routes(bench, clarke_wright(bench), p),
        "conv.png": lambda p: plot_convergence({"GA": [[(0.5, 900), (2, 850)], []], "TS": [[(0.1, 870), (1, 790)]]},
                                               p, title="toy", bks=784, time_limit=3),
    }
    for name, draw in targets.items():
        path = tmp_path / name
        draw(str(path))
        assert path.stat().st_size > 1000, name
