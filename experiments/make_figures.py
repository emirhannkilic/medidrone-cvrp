"""Every table and figure of the report, generated from the result CSVs only (ARCHITECTURE.md D8).

Inputs: results/runs.csv (+ results/runs/<instance>/<algo>_s<seed>.json), results/tiny.csv (+ results/tiny/...),
results/scaling.csv, results/ga_tuning.csv. Outputs: report/tables/*.md (Markdown tables that the report includes)
and report/figures/*.pdf.

Statistics are our own code (no scipy): the exact two-sided Wilcoxon signed-rank test for GA vs TS, paired by seed.
Every table file carries its caption and a label (``{#tbl:...}``), so the chapters refer to it as Table \\ref{...}.
"""
import argparse
import csv
import json
import math
import statistics
from collections.abc import Sequence
from pathlib import Path

import run_main
import run_scaling
import run_tiny
import theory_facts
from common import BENCHMARKS, MAIN_INSTANCES, MEDIDRONE, TINY, load_instance
from medidrone import viz

TIE_TOL = 1e-6          # costs closer than this count as equal (benchmark costs are integers, MediDrone costs floats)
ALGO_NAMES = {"cw": "Clarke–Wright", "ga": "GA", "ts": "TS"}
SHORT_ALGO = {"cw": "CW", "ga": "GA", "ts": "TS"}                 # in wide tables; the caption spells CW out
DISPLAY = {MEDIDRONE: "MediDrone"}                               # instance names in tables
MEASURE_NAMES = {"ga_generation": "GA generation", "ts_iteration": "TS iteration", "ts_move_delta": "TS move, delta",
                 "ts_move_full": "TS move, full re-evaluation"}


# ---------------------------------------------------------------- helpers

def read_csv(path: str | Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _num(v: float, decimals: int) -> str:
    if v is None or math.isnan(v):
        return "–"
    text = f"{v:.{decimals}f}"
    return text[1:] if text.startswith("-") and float(text) == 0 else text      # never "-0.00"


def _secs(t: float) -> str:
    """Seconds with three significant digits at most (0.012, 0.85, 4.31, 59.8)."""
    if t is None or math.isnan(t):
        return "–"
    return f"{t:.3f}" if t < 0.1 else f"{t:.2f}" if t < 10 else f"{t:.1f}"


def md_table(header: Sequence[str], rows: Sequence[Sequence[str]], align: str, caption: str, label: str) -> str:
    """A pandoc pipe table with its caption and label. ``align`` has one of l / r / c per column."""
    marks = {"l": ":--", "r": "--:", "c": ":-:"}
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(marks[a] for a in align) + "|"]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines) + f"\n\n: {caption} {{#tbl:{label}}}\n"


def _costs(rows: list[dict]) -> list[float]:
    return [float(r["cost"]) for r in rows if r["feasible"] == "True"]


def last_improvement(details_file: Path) -> float:
    """Time of the last entry of the run's improvement trace = when its final best solution was found."""
    if not details_file.exists():
        return math.nan
    trace = json.loads(details_file.read_text()).get("trace") or []
    return trace[-1][0] if trace else math.nan


# ---------------------------------------------------------------- tables

def instances_table() -> str:
    """The instances themselves (no results needed): size, capacity, fleet, how full the fleet is, reference value."""
    body = []
    for name in [*BENCHMARKS, MEDIDRONE, *TINY]:
        inst = load_instance(name)
        total = int(inst.demand.sum())
        ref = "–" if inst.bks is None else f"{inst.bks:g}" + (" (optimum)" if name in TINY else "")
        body.append([DISPLAY.get(name, name), str(inst.n), str(inst.Q), str(inst.K), str(total), f"{100 * total / (inst.K * inst.Q):.1f}",
                     ref])
    caption = ("Instances: customers $n$, capacity $Q$, fleet size $K$, total demand, the share of the fleet capacity "
               "it fills (%), and the best-known value (CVRPLIB) or the exact optimum (tiny instances). The team "
               "instance has no reference value.")
    return md_table(["Instance", "$n$", "$Q$", "$K$", "Demand", "Fill (%)", "Best known"], body, "lrrrrrl", caption,
                    "instances")


def summary_rows(runs_csv: str | Path) -> list[dict]:
    """One row per (instance, algorithm) of the main experiment, in report order."""
    runs = read_csv(runs_csv)
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in runs:
        groups.setdefault((r["instance"], r["algo"]), []).append(r)
    out = []
    for name in [i for i in MAIN_INSTANCES if any(k[0] == i for k in groups)]:
        for algo in [a for a in ALGO_NAMES if (name, a) in groups]:
            rs = groups[name, algo]
            feasible = _costs(rs)
            # Clarke-Wright exceeding only K (A-n45-k6) is not K-feasible; its cost is in the CSV and shown for reference
            shown = feasible if feasible or algo != "cw" else [float(rs[0]["cost"])]
            bks = float(rs[0]["bks"]) if rs[0]["bks"] not in ("", "nan") else math.nan
            best = min(shown) if shown else math.nan
            mean = statistics.mean(shown) if shown else math.nan
            lasts = [last_improvement(run_main.details_path(Path(runs_csv), name, algo, int(r["seed"])))
                     for r in rs] if algo != "cw" else []
            lasts = [t for t in lasts if not math.isnan(t)]
            out.append({
                "instance": name, "algo": algo, "runs": len(rs), "feasible": len(feasible), "bks": bks,
                "best": best, "mean": mean, "std": statistics.stdev(shown) if len(shown) >= 2 else math.nan,
                "best_gap": 100 * (best - bks) / bks, "mean_gap": 100 * (mean - bks) / bks,
                "time": statistics.mean(float(r["time_s"]) for r in rs),
                "last_improvement": statistics.median(lasts) if lasts else math.nan,
                "hardware": sorted({r["hardware"] for r in rs}),
            })
    return out


def summary_table(rows: list[dict]) -> str:
    seeds = max((r["runs"] for r in rows if r["algo"] != "cw"), default=0)
    integral = {}                                     # benchmark costs are integers (nint), MediDrone costs are not
    for r in rows:
        integral[r["instance"]] = integral.get(r["instance"], True) and (math.isnan(r["best"]) or
                                                                         float(r["best"]).is_integer())
    body, previous = [], None
    for r in rows:
        dec = 0 if integral[r["instance"]] else 1
        mark = "†" if r["algo"] == "cw" and r["feasible"] == 0 else ""
        name = "" if r["instance"] == previous else DISPLAY.get(r["instance"], r["instance"])
        previous = r["instance"]
        body.append([name, SHORT_ALGO[r["algo"]], f"{r['feasible']}/{r['runs']}{mark}",
                     _num(r["best"], dec), _num(r["mean"], dec if r["algo"] == "cw" else 1), _num(r["std"], 1),
                     _num(r["best_gap"], 2), _num(r["mean_gap"], 2), _secs(r["time"]), _secs(r["last_improvement"])])
    caption = (f"Main experiment: {seeds} seeds per metaheuristic, Clarke–Wright (CW) once (deterministic). Cost of the "
               "best solution with at most $K$ routes: best, mean and sample standard deviation over the seeds; gap to "
               "the best-known value in %; time = mean wall-clock time; last improvement = median time at which the "
               "final best solution was found. Feasible: runs ending with at most $K$ routes "
               "(†: CW needs more than $K$ routes; its cost is shown for reference). "
               f"Hardware: {'; '.join(sorted({h for r in rows for h in r['hardware']}))}.")
    return md_table(["Instance", "Method", "Feasible", "Best", "Mean", "Std", "Best gap", "Mean gap", "Time (s)",
                     "Last impr. (s)"], body, "llrrrrrrrr", caption, "summary")


def tiny_table(summary: list[dict]) -> str:
    """From run_tiny.summarize(): per instance the optimum, Clarke–Wright's cost, GA / TS runs that reached it and the
    median time to reach it."""
    by = {(s["instance"], s["algo"]): s for s in summary}
    body = []
    for name in [t for t in TINY if (t, "ga") in by or (t, "ts") in by]:
        any_row = by.get((name, "ga")) or by.get((name, "ts"))
        opt = any_row["optimum"]
        cw = by.get((name, "cw"))
        cw_cell = "–" if cw is None else f"{cw['worst_cost']:g} (+{100 * (cw['worst_cost'] - opt) / opt:.1f} %)"
        cells = [name, f"{opt:g}", cw_cell]
        for algo in ("ga", "ts"):
            s = by.get((name, algo))
            cells += ["–", "–"] if s is None else [f"{s['reached']}/{s['runs']}",
                                                   _num(1000 * s["median_time_to_opt"], 1)]
        body.append(cells)
    caption = ("Tiny instances: exact optimum (Held–Karp per subset and subset partition), Clarke–Wright's cost, "
               "and for GA and TS the runs that reached the optimum and the median time to reach it (ms).")
    return md_table(["Instance", "Optimum", "Clarke–Wright", "GA reached", "GA time (ms)", "TS reached",
                     "TS time (ms)"], body, "lrrrrrr", caption, "tiny")


def slope_table(scaling_rows: list[dict], min_n: int = 100) -> str:
    whole, large = run_scaling.slopes(scaling_rows), run_scaling.slopes(scaling_rows, min_n=min_n)
    body = [[MEASURE_NAMES[m], f"{p:g}", _num(whole.get(m, math.nan), 2), _num(large.get(m, math.nan), 2)]
            for m, p in run_scaling.PREDICTED.items()]
    ns = sorted({int(r["n"]) for r in scaling_rows})
    caption = (f"Least-squares slope of $\\log t$ against $\\log n$ for $n \\in \\{{{', '.join(map(str, ns))}\\}}$ "
               f"(median of the instances per $n$), over all sizes and for $n \\ge {min_n}$, next to the prediction "
               "of Section 4.")
    return md_table(["Measure", "Predicted", "Slope, all $n$", f"Slope, $n \\ge {min_n}$"], body, "lrrr", caption,
                    "slopes")


def wilcoxon_rows(runs_csv: str | Path) -> list[dict]:
    """GA vs TS per instance, paired by seed. A seed where either run has no K-feasible solution is left out
    (and counted), since its cost is undefined."""
    runs = read_csv(runs_csv)
    cost = {(r["instance"], r["algo"], int(r["seed"])): float(r["cost"]) if r["feasible"] == "True" else math.nan
            for r in runs if r["algo"] in ("ga", "ts")}
    out = []
    for name in MAIN_INSTANCES:
        seeds = sorted({s for (i, a, s) in cost if i == name and a == "ga"} &
                       {s for (i, a, s) in cost if i == name and a == "ts"})
        if not seeds:
            continue
        pairs = [(cost[name, "ga", s], cost[name, "ts", s]) for s in seeds]
        kept = [(g, t) for g, t in pairs if not (math.isnan(g) or math.isnan(t))]
        res = wilcoxon_signed_rank([g for g, _ in kept], [t for _, t in kept])
        diff = statistics.median(g - t for g, t in kept) if kept else math.nan
        out.append({"instance": name, "pairs": len(kept), "dropped": len(pairs) - len(kept),
                    "median_diff": diff, **res})
    return out


def wilcoxon_table(rows: list[dict], alpha: float = 0.05) -> str:
    body = []
    for r in rows:
        if r["n"] == 0:
            verdict = "–"
        elif r["p"] >= alpha:
            verdict = "no difference"
        else:                                         # d = GA - TS: a larger positive rank sum means GA costs more
            verdict = "TS lower" if r["w_plus"] > r["w_minus"] else "GA lower"
        body.append([DISPLAY.get(r["instance"], r["instance"]), str(r["pairs"]) + ("" if not r["dropped"] else f" (−{r['dropped']})"),
                     str(r["y_lower"]), str(r["x_lower"]), str(r["ties"]), _num(r["median_diff"], 1),
                     _num(r["statistic"], 1), "–" if r["n"] == 0 else f"{r['p']:.4f}", verdict])
    caption = ("GA against TS, paired by seed: seeds where TS / GA found the lower cost and ties, median of GA − TS, "
               "and the exact two-sided Wilcoxon signed-rank test (ties dropped, average ranks for equal "
               f"differences); verdict at the {alpha:g} level. A seed where either run ended without a $K$-feasible "
               "solution is left out (−k).")
    return md_table(["Instance", "Seeds", "TS lower", "GA lower", "Ties", "Median GA − TS", "$W$", "$p$", "Verdict"],
                    body, "lrrrrrrrl", caption, "wilcoxon")


def wilcoxon_signed_rank(x: Sequence[float], y: Sequence[float]) -> dict:
    """Two-sided exact Wilcoxon signed-rank test for the paired samples x and y (one pair per seed).

    d = x - y. Pairs with d = 0 are dropped (Wilcoxon's convention); equal |d| get the average of their ranks.
    W+ is the rank sum of the positive differences. Under H0 every one of the 2^n sign assignments is equally likely;
    the p-value is the share of them whose W+ lies at least as far from the mean n(n+1)/4 as the observed one. The
    distribution is counted exactly with a dynamic program over the doubled ranks, which are integers even with ties.

    Returns n (pairs left), w_plus, w_minus, statistic = min(W+, W-), p (1.0 if no pair is left), and the counts
    x_lower / y_lower / ties of pairs where x < y, x > y and x == y.
    """
    if len(x) != len(y):
        raise ValueError(f"paired samples need equal lengths, got {len(x)} and {len(y)}")
    diffs = [float(a) - float(b) for a, b in zip(x, y)]
    if any(math.isnan(v) for v in diffs):
        raise ValueError("a pair contains NaN (a run without a K-feasible solution): decide how to treat it first")
    nonzero = [v for v in diffs if abs(v) > TIE_TOL]
    out = {"x_lower": sum(v < -TIE_TOL for v in diffs), "y_lower": sum(v > TIE_TOL for v in diffs),
           "ties": len(diffs) - len(nonzero), "n": len(nonzero)}
    if not nonzero:
        return {**out, "w_plus": 0.0, "w_minus": 0.0, "statistic": 0.0, "p": 1.0}

    order = sorted(range(len(nonzero)), key=lambda i: abs(nonzero[i]))
    ranks2 = [0] * len(nonzero)                       # twice the (average) rank, always an integer
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and abs(abs(nonzero[order[j + 1]]) - abs(nonzero[order[i]])) <= TIE_TOL:
            j += 1
        for k in range(i, j + 1):
            ranks2[order[k]] = (i + 1) + (j + 1)      # 2 * mean of the ranks i+1 .. j+1
        i = j + 1

    total2 = sum(ranks2)
    w_plus2 = sum(r for r, v in zip(ranks2, nonzero) if v > 0)
    counts = {0: 1}                                   # doubled W+ -> number of sign assignments
    for r in ranks2:
        nxt = dict(counts)                            # this difference negative: W+ unchanged
        for s, c in counts.items():
            nxt[s + r] = nxt.get(s + r, 0) + c        # positive: W+ grows by its rank
        counts = nxt
    observed = abs(2 * w_plus2 - total2)
    extreme = sum(c for s, c in counts.items() if abs(2 * s - total2) >= observed)
    w_plus, w_minus = w_plus2 / 2, (total2 - w_plus2) / 2
    return {**out, "w_plus": w_plus, "w_minus": w_minus, "statistic": min(w_plus, w_minus),
            "p": min(1.0, extreme / 2 ** len(nonzero))}


# ---------------------------------------------------------------- figures

# One-factor-at-a-time layout of scripts/tune_ga.py (A): rows top to bottom, the default heads every factor.
GA_TUNING_ROWS = [
    ("pop20", "$M$ = 20"), ("default", "$M$ = 50 (default)"), ("pop100", "$M$ = 100"), ("pop200", "$M$ = 200"), None,
    ("pm0.05", "$p_m$ = 0.05"), ("default", "$p_m$ = 0.2 (default)"), ("pm0.5", "$p_m$ = 0.5"),
    ("pm0.8", "$p_m$ = 0.8"), None,
    ("pc0.5", "$p_c$ = 0.5"), ("default", "$p_c$ = 0.9 (default)"), None,
    ("P0.25x", "$P$ × 0.25"), ("default", "$P$ × 1 (default)"), ("P4x", "$P$ × 4"),
]
CONVERGENCE_INSTANCES = ["A-n60-k9"]          # the medium instance of the convergence figure (ARCHITECTURE.md 6)


def _details(runs_csv: Path, name: str, algo: str, seed: int) -> dict | None:
    p = run_main.details_path(runs_csv, name, algo, seed)
    return json.loads(p.read_text()) if p.exists() else None


def fig_convergence(runs_csv: Path, name: str, path: Path) -> None:
    """Median and best-worst band of the improvement traces of every GA and TS seed on one instance."""
    runs = [r for r in read_csv(runs_csv) if r["instance"] == name and r["algo"] in ("ga", "ts")]
    curves, limit = {}, None
    for algo in ("ga", "ts"):
        traces = []
        for r in runs:
            if r["algo"] == algo and (d := _details(runs_csv, name, algo, int(r["seed"]))) is not None:
                traces.append([tuple(p) for p in d["trace"] or []])
                limit = d.get("time_limit", limit)
        if traces:
            curves[ALGO_NAMES[algo]] = traces
    if not curves:
        raise FileNotFoundError(f"no improvement traces for {name} next to {runs_csv}")
    bks = float(runs[0]["bks"]) if runs[0]["bks"] not in ("", "nan") else None
    viz.plot_convergence(curves, str(path), bks=bks, time_limit=limit)


def best_runs(runs_csv: Path, name: str) -> dict[str, tuple[int, float, list]]:
    """Per metaheuristic, the seed with the lowest K-feasible cost (first seed on ties), its cost and solution."""
    out = {}
    for algo in ("ga", "ts"):
        rs = [r for r in read_csv(runs_csv) if r["instance"] == name and r["algo"] == algo and r["feasible"] == "True"]
        if rs:
            r = min(rs, key=lambda r: (float(r["cost"]), int(r["seed"])))
            d = _details(runs_csv, name, algo, int(r["seed"]))
            if d is not None and d.get("solution"):
                out[algo] = (int(r["seed"]), float(r["cost"]), d["solution"])
    return out


def routes_table(inst, best: dict[str, tuple[int, float, list]], seeds: int) -> str:
    body = []
    for algo, (seed, c, sol) in best.items():
        s = viz.crossing_summary(inst, sol)
        body.append([ALGO_NAMES[algo], str(seed), f"{c:.1f}", f"{s['routes']} / {inst.K}", str(s["routes_crossing"]),
                     str(s["crossings"]), str(s["mixed"])])
    must_cross, min_cross = theory_facts.min_crossings(inst)
    caption = (f"Best of {seeds} seeds on the team instance: routes used (of $K$), routes that cross the Bosphorus, "
               "crossings in total (each one pays the surcharge $P$) and routes that serve clinics on both sides. "
               f"Every feasible solution has at least {must_cross} crossing routes and {min_cross} crossings "
               "(Section 6).")
    return md_table(["Method", "Seed", "Cost", "Routes", "Crossing", "Crossings", "Both sides"], body, "lrrrrrr",
                    caption, "routes")


def fig_scaling(scaling_rows: list[dict], path: Path, min_n: int = 100) -> dict[str, float]:
    curves = {MEASURE_NAMES[m]: run_scaling.medians_by_n(scaling_rows, m) for m in run_scaling.PREDICTED}
    predicted = {MEASURE_NAMES[m]: p for m, p in run_scaling.PREDICTED.items()}
    return viz.plot_scaling(curves, str(path), predicted=predicted, fit_min_n=min_n)


def fig_sensitivity(tuning_rows: list[dict], layout: list, path: Path) -> dict:
    """Dot plot of a one-factor-at-a-time study (results/runs.csv schema), one panel per instance; the notes column
    gives the median number of iterations (GA: generations) each configuration completed in its time budget."""
    panels, iters = {}, {}
    for r in tuning_rows:
        key = f"{r['instance']} (best known {float(r['bks']):g})"
        panels.setdefault(key, {}).setdefault(r["params_id"], []).append(float(r["gap_pct"]))
        iters.setdefault(key, {}).setdefault(r["params_id"], []).append(int(r["iters"]))
    notes = {k: {c: f"{statistics.median(v):.0f}" for c, v in d.items()} for k, d in iters.items()}
    label = "generations" if tuning_rows and tuning_rows[0]["algo"] == "ga" else "iterations"
    return viz.plot_sensitivity(panels, layout, str(path), default="default", notes=notes, notes_title=label)


# ---------------------------------------------------------------- command line

def main(argv=None) -> dict[str, list]:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default="results/runs.csv")
    ap.add_argument("--tiny", default="results/tiny.csv")
    ap.add_argument("--scaling", default="results/scaling.csv")
    ap.add_argument("--ga-tuning", default="results/ga_tuning.csv")
    ap.add_argument("--ts-tuning", default=None, help="B's TS parameter study (results/runs.csv schema)")
    ap.add_argument("--tables", default="report/tables")
    ap.add_argument("--figures", default="report/figures")
    a = ap.parse_args(argv)
    tables, figures = Path(a.tables), Path(a.figures)
    tables.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    runs, tiny, scaling, ga_tuning = Path(a.runs), Path(a.tiny), Path(a.scaling), Path(a.ga_tuning)
    made, skipped = [], []

    def absent(*paths: Path) -> list[str]:
        return [str(p) for p in paths if not p.exists()]

    def make(out: Path, missing: list[str], build) -> None:
        """Writes ``out`` (build returns the text of a table, or draws the figure itself) unless inputs are missing."""
        if missing:
            skipped.append(str(out))
            print(f"skip  {out}: missing {', '.join(missing)}")
            return
        text = build()
        if isinstance(text, str):
            out.write_text(text, encoding="utf-8")
        made.append(str(out))
        print(f"wrote {out}")

    team = load_instance(MEDIDRONE)
    make(tables / "instances.md", [], instances_table)
    make(figures / "instance_medidrone.pdf", [], lambda: viz.plot_instance(team, str(figures / "instance_medidrone.pdf")))
    make(tables / "summary.md", absent(runs), lambda: summary_table(summary_rows(runs)))
    make(tables / "wilcoxon.md", absent(runs), lambda: wilcoxon_table(wilcoxon_rows(runs)))
    run_rows = read_csv(runs) if runs.exists() else []
    for name in CONVERGENCE_INSTANCES:
        out = figures / f"convergence_{name}.pdf"
        has_runs = any(r["instance"] == name and r["algo"] in ("ga", "ts") for r in run_rows)
        make(out, absent(runs) or ([] if has_runs else [f"GA/TS runs on {name}"]),
             lambda name=name, out=out: fig_convergence(runs, name, out))

    best = best_runs(runs, MEDIDRONE) if runs.exists() else {}
    seeds = len({r["seed"] for r in run_rows if r["instance"] == MEDIDRONE and r["algo"] != "cw"})
    for algo in ("ga", "ts"):
        out = figures / f"routes_{algo}.pdf"
        missing = absent(runs) or ([] if algo in best else [f"a K-feasible {algo} solution on {MEDIDRONE}"])
        if algo in best:
            seed, _, sol = best[algo]
            title = f"{ALGO_NAMES[algo]} on the team instance: best of {seeds} seeds (seed {seed})"
            make(out, missing, lambda sol=sol, title=title, out=out: viz.plot_routes(team, sol, str(out), title=title))
        else:
            make(out, missing, None)
    make(tables / "routes.md", absent(runs) or ([] if best else [f"solutions on {MEDIDRONE}"]),
         lambda: routes_table(team, best, seeds))

    make(tables / "tiny.md", absent(tiny), lambda: tiny_table(run_tiny.summarize(tiny)))
    make(tables / "slopes.md", absent(scaling), lambda: slope_table(run_scaling.read_rows(scaling)))
    make(figures / "scaling.pdf", absent(scaling),
         lambda: fig_scaling(run_scaling.read_rows(scaling), figures / "scaling.pdf"))
    make(figures / "sensitivity_ga.pdf", absent(ga_tuning),
         lambda: fig_sensitivity(read_csv(ga_tuning), GA_TUNING_ROWS, figures / "sensitivity_ga.pdf"))
    if a.ts_tuning:
        def ts_figure():
            rows = read_csv(a.ts_tuning)
            ids = sorted({r["params_id"] for r in rows}, key=lambda p: (p != "default", p))
            return fig_sensitivity(rows, [(p, p) for p in ids], figures / "sensitivity_ts.pdf")
        make(figures / "sensitivity_ts.pdf", absent(Path(a.ts_tuning)), ts_figure)
    print(f"{len(made)} written, {len(skipped)} skipped")
    return {"made": made, "skipped": skipped}


if __name__ == "__main__":
    main()
