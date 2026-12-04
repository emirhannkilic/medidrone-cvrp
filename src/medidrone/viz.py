"""Figures for the report: instance maps, route maps with the Bosphorus line, convergence curves.

Role C. Uses matplotlib's object API (``Figure``, no pyplot state), so plotting works headless in tests and scripts.
Colours come from a validated categorical palette (CVD-safe in this slot order): Europe/Asia, GA/TS and the routes
all take slots in fixed order. Sides are also told apart by marker shape, so colour never carries meaning alone.
"""
import math
import warnings
from collections.abc import Mapping, Sequence

import numpy as np
from matplotlib.figure import Figure

from .instance import Instance
from .solution import Solution, cost

BOSPHORUS_X = 500.0   # make_medidrone: Europe is x < 500, Asia is x >= 500 (the depot at x = 500 is in Asia)

PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK, INK2, MUTED, GRID, AXIS, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#ffffff"
SIDES = {0: ("Europe", PALETTE[0], "o"), 1: ("Asia", PALETTE[1], "^")}
ALGO_COLOR = {"GA": PALETTE[0], "TS": PALETTE[1]}   # colour follows the algorithm in every figure


# ---------------------------------------------------------------- Bosphorus statistics

def _need_sides(inst: Instance) -> None:
    if inst.side is None:
        raise ValueError(f"{inst.name} has no sides (only the MediDrone instance has a Bosphorus)")


def route_crossings(inst: Instance, route: list[int]) -> int:
    """How many times the closed route 0 -> route -> 0 crosses the strait. Always even."""
    _need_sides(inst)
    path = [0, *route, 0]
    return sum(int(inst.side[a] != inst.side[b]) for a, b in zip(path, path[1:]))


def crossing_summary(inst: Instance, sol: Solution) -> dict[str, int]:
    """routes; routes_crossing (at least one crossing); crossings (total, = Bosphorus penalty paid / P);
    mixed (routes that serve customers on both sides)."""
    per_route = [route_crossings(inst, r) for r in sol]
    mixed = sum(1 for r in sol if len({int(inst.side[c]) for c in r}) == 2)
    return {"routes": len(sol), "routes_crossing": sum(c > 0 for c in per_route),
            "crossings": sum(per_route), "mixed": mixed}


# ---------------------------------------------------------------- helpers

def route_colors(inst: Instance, sol: Solution) -> list[str]:
    """One colour per route. Routes are ordered by the angle of their centroid around the depot and take palette
    slots in that order, so routes that are neighbours on the map never share a colour. With more routes than
    palette slots a colour repeats, but only on routes that are far apart (the line geometry identifies a route)."""
    depot = inst.coords[0]
    angles = [math.atan2(*(inst.coords[r].mean(axis=0) - depot)[::-1]) for r in sol]
    m = len(PALETTE)
    if len(sol) > m and len(sol) % m == 1:   # the last and the first route are neighbours around the circle
        m -= 1
    colors = [""] * len(sol)
    for rank, ri in enumerate(np.argsort(angles, kind="stable")):
        colors[ri] = PALETTE[rank % m]
    return colors


def trace_on_grid(trace: Sequence[tuple[float, float]], grid: np.ndarray) -> np.ndarray:
    """Best cost at every grid time as a step function of the (time, best cost) improvement trace.
    NaN before the first entry (no K-feasible solution yet)."""
    out = np.full(len(grid), np.nan)
    if not trace:
        return out
    times = np.array([t for t, _ in trace])
    costs = np.array([c for _, c in trace])
    idx = np.searchsorted(times, grid, side="right") - 1
    ok = idx >= 0
    out[ok] = costs[idx[ok]]
    return out


def seed_band(traces: Sequence[Sequence[tuple[float, float]]], grid: np.ndarray):
    """(median, best, worst) over the seeds at every grid time. NaN until every seed has a feasible solution:
    a median over only the seeds that are feasible so far can rise when a worse seed joins, which would look like
    the best cost getting worse. An algorithm where some seed never finds a feasible solution gets all NaN."""
    values = np.array([trace_on_grid(tr, grid) for tr in traces])
    values[:, np.isnan(values).any(axis=0)] = np.nan
    with warnings.catch_warnings():   # all-NaN columns before that point
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmedian(values, 0), np.nanmin(values, 0), np.nanmax(values, 0)


def tie_offsets(values: Sequence[float], step: float = 0.16) -> np.ndarray:
    """Vertical offsets for one row of a dot plot: equal values are spread symmetrically around 0, ``step`` apart, so
    tied seeds stay countable; a value without ties keeps offset 0."""
    values = np.round(np.asarray(values, dtype=float), 9)
    out = np.zeros(len(values))
    for v in np.unique(values):
        idx = np.flatnonzero(values == v)
        out[idx] = (np.arange(len(idx)) - (len(idx) - 1) / 2) * step
    return out


def _style(ax) -> None:
    for spine in ax.spines.values():
        spine.set_color(AXIS)
        spine.set_linewidth(0.8)
    ax.tick_params(colors=INK2, labelsize=8, length=3, color=AXIS)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def _map_axes(inst: Instance, title: str, subtitle: str):
    fig = Figure(figsize=(7.0, 7.0))
    ax = fig.add_subplot()
    _style(ax)
    ax.set_aspect("equal")
    lo, hi = inst.coords.min(axis=0), inst.coords.max(axis=0)
    pad = 0.04 * float((hi - lo).max())
    ax.set_xlim(lo[0] - pad, hi[0] + pad)
    ax.set_ylim(lo[1] - pad, hi[1] + pad)
    if inst.side is not None:
        ax.axvline(BOSPHORUS_X, color=INK2, linewidth=1.2, linestyle=(0, (6, 4)), zorder=1)
        ax.text(BOSPHORUS_X, hi[1] + pad * 0.5, "  Bosphorus  ", color=INK2, fontsize=8, ha="center", va="center",
                backgroundcolor=SURFACE, zorder=2)
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=18)
    ax.text(0, 1.012, subtitle, transform=ax.transAxes, fontsize=8, color=INK2, va="bottom")
    return fig, ax


def _customers(ax, inst: Instance, ids: Sequence[int], color: str | None = None, legend: bool = False) -> None:
    """Customer markers: shape by side (if any), area proportional to demand, thin surface ring against overlaps."""
    ids = np.asarray(ids, dtype=int)
    groups = [(None, ids)] if inst.side is None else [(s, ids[inst.side[ids] == s]) for s in (0, 1)]
    for s, g in groups:
        if len(g) == 0:
            continue
        name, side_color, marker = SIDES[s] if s is not None else ("customers", PALETTE[0], "o")
        ax.scatter(inst.coords[g, 0], inst.coords[g, 1], s=10 + 2.0 * inst.demand[g], marker=marker,
                   color=color or side_color, edgecolors=SURFACE, linewidths=0.6, zorder=3,
                   label=f"{name} ({len(g)})" if legend else None)


def _depot(ax, inst: Instance) -> None:
    ax.scatter(*inst.coords[0], s=90, marker="s", color=INK, edgecolors=SURFACE, linewidths=1.0, zorder=5,
               label="depot")


def _save(fig: Figure, path: str) -> None:
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor=SURFACE)


# ---------------------------------------------------------------- figures

def plot_instance(inst: Instance, path: str, title: str | None = None) -> None:
    """Customers (colour and shape by side), the depot and the Bosphorus line. Marker area grows with demand."""
    fig, ax = _map_axes(inst, title or inst.name,
                        f"n = {inst.n}, Q = {inst.Q}, K = {inst.K}, total demand = {int(inst.demand.sum())}; "
                        "marker area grows with demand")
    _customers(ax, inst, range(1, inst.n + 1), legend=True)
    _depot(ax, inst)
    ax.legend(loc="lower left", fontsize=8, frameon=True, facecolor=SURFACE, edgecolor=GRID, labelcolor=INK2)
    _save(fig, path)


def plot_routes(inst: Instance, sol: Solution, path: str, title: str | None = None) -> None:
    """Route map: one colour per route (neighbouring routes differ), the depot and, on MediDrone, the Bosphorus line
    with the number of routes that cross it."""
    sub = f"cost {cost(inst, sol):.1f}, {len(sol)} routes"
    if inst.side is not None:
        cs = crossing_summary(inst, sol)
        crossing = "route crosses" if cs["routes_crossing"] == 1 else "routes cross"
        sub += (f"; {cs['routes_crossing']} {crossing} the strait ({cs['crossings']} crossings), "
                f"{cs['mixed']} {'serves' if cs['mixed'] == 1 else 'serve'} both sides")
    fig, ax = _map_axes(inst, title or inst.name, sub)
    for route, color in zip(sol, route_colors(inst, sol)):
        pts = inst.coords[[0, *route, 0]]
        ax.plot(pts[:, 0], pts[:, 1], color=color, linewidth=1.5, solid_joinstyle="round", zorder=2)
        _customers(ax, inst, route, color=color)
    _depot(ax, inst)
    if inst.side is not None:   # shapes still tell the sides apart; the legend explains them
        for s in (0, 1):
            name, _, marker = SIDES[s]
            ax.scatter([], [], marker=marker, color=MUTED, label=name)
        ax.legend(loc="lower left", fontsize=8, frameon=True, facecolor=SURFACE, edgecolor=GRID, labelcolor=INK2)
    _save(fig, path)


def plot_scaling(curves: Mapping[str, tuple[Sequence[float], Sequence[float]]], path: str, title: str = "",
                 predicted: Mapping[str, float] | None = None, fit_min_n: float | None = None) -> dict[str, float]:
    """Task 6 log-log plot: ``curves`` maps a label to (n values, seconds per unit). Each label in the legend carries
    its least-squares slope (and the predicted one, if given). With ``fit_min_n`` the slope uses only the points with
    n >= fit_min_n (the asymptotic regime) and the legend title says so; every point is still drawn. The x-axis is
    labelled at the measured n values. Returns the fitted slopes."""
    fig = Figure(figsize=(7.0, 4.6))
    ax = fig.add_subplot()
    _style(ax)
    ax.set_xscale("log")
    ax.set_yscale("log")
    markers = ["o", "s", "^", "D", "v", "P"]
    fitted, all_ns = {}, set()
    for i, (label, (ns, ts)) in enumerate(curves.items()):
        ns, ts = np.asarray(ns, dtype=float), np.asarray(ts, dtype=float)
        all_ns.update(ns.tolist())
        keep = ns >= fit_min_n if fit_min_n is not None else np.ones(len(ns), dtype=bool)
        fitted[label] = float(np.polyfit(np.log(ns[keep]), np.log(ts[keep]), 1)[0]) if keep.sum() >= 2 else math.nan
        pred = "" if not predicted or label not in predicted else f", predicted {predicted[label]:g}"
        ax.plot(ns, ts, color=PALETTE[i % len(PALETTE)], marker=markers[i % len(markers)], markersize=6,
                markeredgecolor=SURFACE, markeredgewidth=0.8, linewidth=2.0,
                label=f"{label}: slope {'–' if math.isnan(fitted[label]) else f'{fitted[label]:.2f}'}{pred}")
    ticks = sorted(all_ns)
    ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
    ax.set_xticks([], minor=True)
    ax.set_xlabel("number of customers n (log scale)", fontsize=9, color=INK2)
    ax.set_ylabel("seconds per unit (log scale)", fontsize=9, color=INK2)
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    fit_range = "all n" if fit_min_n is None else f"n ≥ {fit_min_n:g}"
    leg = ax.legend(loc="upper left", bbox_to_anchor=(0, -0.16), ncol=2, fontsize=8, frameon=False, labelcolor=INK2,
                    title=f"least-squares slope of log t against log n, fitted on {fit_range}", title_fontsize=8,
                    alignment="left")
    leg.get_title().set_color(INK2)
    _save(fig, path)
    return fitted


def plot_sensitivity(panels: Mapping[str, Mapping[str, Sequence[float]]], rows: Sequence[tuple[str, str] | None],
                     path: str, default: str | None = None, xlabel: str = "gap to the best-known value (%)",
                     title: str = "", notes: Mapping[str, Mapping[str, str]] | None = None,
                     notes_title: str = "") -> dict[str, dict[str, float]]:
    """One-factor-at-a-time parameter study as a dot plot. ``panels`` maps a panel title (an instance) to
    {configuration id: one value per seed}; ``rows`` lists (configuration id, row label) from top to bottom, None
    leaves a gap between factors, and a configuration may appear in several rows (the default heads every factor).
    Each seed is a dot (ties spread vertically), the mean a tick; ``default`` draws that configuration's mean as a
    reference line in every panel. Panels share the rows and the x-axis, so a small spread looks small.
    ``notes`` ({panel: {configuration id: text}}) prints a short text at the right end of each row, under the column
    heading ``notes_title`` (e.g. the generations a configuration managed in the time budget). Returns the means."""
    ys, labels, y = [], [], 0.0
    for entry in rows:
        if entry is None:
            y -= 0.6
            continue
        ys.append((y, entry[0]))
        labels.append(entry[1])
        y -= 1.0
    missing = sorted({(p, c) for p, configs in panels.items() for _, c in ys if c not in configs})
    if missing:
        raise ValueError(f"no values for (panel, configuration): {missing}")
    height = 1.3 + 0.28 * (-y)
    fig = Figure(figsize=(7.0, height))
    axes = fig.subplots(1, len(panels), sharex=True, sharey=True, squeeze=False)[0]
    shown = np.concatenate([np.asarray(configs[c], dtype=float) for configs in panels.values() for _, c in ys])
    pad = 0.05 * max(float(np.ptp(shown)), 1e-9)
    means: dict[str, dict[str, float]] = {}
    color = ALGO_COLOR["GA"]
    for ax, (panel, configs) in zip(axes, panels.items()):
        _style(ax)
        ax.grid(False, axis="y")
        means[panel] = {c: float(np.mean(v)) for c, v in configs.items()}
        if default is not None:
            ax.axvline(means[panel][default], color=MUTED, linewidth=1.0, linestyle=(0, (6, 4)), zorder=1,
                       label="mean of the default configuration")
        for i, (row_y, c) in enumerate(ys):
            vals = np.asarray(configs[c], dtype=float)
            ax.scatter(vals, row_y + tie_offsets(vals, step=0.19), s=18, color=color, edgecolors=SURFACE,
                       linewidths=0.7, zorder=3, label="one tuning seed" if i == 0 else None)
            ax.scatter([means[panel][c]], [row_y], s=160, marker="|", color=INK, linewidths=1.6, zorder=4,
                       label="mean over the seeds" if i == 0 else None)
            if notes and c in notes.get(panel, {}):
                ax.text(0.985, row_y, notes[panel][c], transform=ax.get_yaxis_transform(), ha="right",
                        va="center", fontsize=7, color=INK2)
        if notes and notes_title:
            ax.text(0.985, 0.6, notes_title, transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                    fontsize=7, color=INK2)
        ax.set_title(panel, loc="left", fontsize=10, color=INK, pad=12 if notes_title else 6)
        ax.set_xlabel(xlabel, fontsize=9, color=INK2)
    right = shown.max() + pad + (0.16 * (shown.max() - shown.min() + 2 * pad) if notes else 0.0)   # room for notes
    axes[0].set_xlim(shown.min() - pad, right)
    axes[0].set_yticks([row_y for row_y, _ in ys], labels)
    axes[0].set_ylim(y + 0.4, 0.6)
    axes[0].tick_params(axis="y", length=0)
    for ax in axes[1:]:
        ax.tick_params(axis="y", length=0)
    if title:
        fig.suptitle(title, x=0.01, ha="left", fontsize=11, color=INK)
    handles, names = axes[0].get_legend_handles_labels()
    fig.legend(handles, names, loc="lower left", bbox_to_anchor=(0.0, -0.06), ncol=3, fontsize=8, frameon=False,
               labelcolor=INK2)
    _save(fig, path)
    return means


def plot_convergence(curves: Mapping[str, Sequence[Sequence[tuple[float, float]]]], path: str,
                     title: str = "", bks: float | None = None, time_limit: float | None = None,
                     logx: bool = True, ymax_ratio: float = 1.15) -> None:
    """Best K-feasible cost over time. ``curves`` maps an algorithm name to one improvement trace per seed.
    Line = median over the seeds, band = best to worst seed; both start once every seed has a K-feasible solution
    (an algorithm where some seed never finds one gets no curve). ``bks`` draws the best-known value as a reference.
    Time is on a log axis by default (TS improves within fractions of a second, the GA over seconds). The y-axis is
    clipped at ``ymax_ratio`` x the reference (BKS, else the best final median) so the end game stays readable;
    the subtitle says so."""
    all_t = [t for traces in curves.values() for tr in traces for t, _ in tr]
    t_end = time_limit or (max(all_t) if all_t else 1.0)
    t_start = max(1e-3, min(all_t)) if all_t else t_end / 1000
    grid = np.geomspace(t_start, t_end, 600) if logx else np.linspace(0.0, t_end, 600)
    fig = Figure(figsize=(7.0, 4.2))
    ax = fig.add_subplot()
    _style(ax)
    ends, lows, highs = [], [], []
    for i, (name, traces) in enumerate(curves.items()):
        color = ALGO_COLOR.get(name, PALETTE[(i + 2) % len(PALETTE)])
        med, lo, hi = seed_band(traces, grid)
        ax.fill_between(grid, lo, hi, color=color, alpha=0.15, linewidth=0, step="post", zorder=2)
        ax.step(grid, med, where="post", color=color, linewidth=2.0, zorder=3,
                label=f"{name} (median of {len(traces)} seeds)")
        last = np.flatnonzero(~np.isnan(med))
        if len(last):
            ends.append((med[last[-1]], name))
            lows.append(np.nanmin(lo))
            highs.append(np.nanmax(hi))
    if bks is not None:
        ax.axhline(bks, color=MUTED, linewidth=1.0, linestyle=(0, (6, 4)), zorder=1, label=f"best known {bks:g}")
    # Direct labels at the right end, spread vertically so close finishes do not collide.
    for rank, (value, name) in enumerate(sorted(ends)):
        ax.annotate(f"{name} {value:.0f}", (grid[-1], value), xytext=(5, 10 * (rank - (len(ends) - 1) / 2)),
                    textcoords="offset points", fontsize=8, color=INK, va="center")
    if ends:
        ref = bks if bks is not None else min(v for v, _ in ends)
        y_lo = min([ref, *lows]) * 0.99
        y_hi = min(max(highs) * 1.01, ref * ymax_ratio)
        ax.set_ylim(y_lo, max(y_hi, ref * 1.01))
        if max(highs) > ref * ymax_ratio:
            ax.text(0, 1.012, f"y-axis cut at {ymax_ratio:g} x {'best known' if bks is not None else 'best final'};"
                    " earlier, worse values are off the top", transform=ax.transAxes, fontsize=8, color=INK2,
                    va="bottom")
    if logx:
        ax.set_xscale("log")
        ax.set_xlim(t_start, t_end * 1.6)
    else:
        ax.set_xlim(0, t_end * 1.1)
    ax.set_xlabel("time (s)" + (", log scale" if logx else ""), fontsize=9, color=INK2)
    ax.set_ylabel("best feasible cost", fontsize=9, color=INK2)
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=16)
    # Below the axes: inside the plot no corner is reliably empty (TS can sit at the bottom left from the start).
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.16), ncol=3, fontsize=8, frameon=False, labelcolor=INK2)
    _save(fig, path)
