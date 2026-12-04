# medidrone-cvrp

Capacitated routing (CVRP) with Clarke-Wright, Genetic Algorithm (giant tour + Split) and Tabu Search.
Design decisions: see `ARCHITECTURE.md`.

## Setup (Python 3.12, the version we test with)

```
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest
```

Windows (PowerShell): `py -3.12 -m venv .venv`, then every `.venv/bin/...` below is `.venv\Scripts\...`, tests run with
`.venv\Scripts\python -m pytest`, and `PYTHONPATH=src` becomes `$env:PYTHONPATH = "src"` on its own line.

Benchmarks (CVRPLIB Set A) are in `data/benchmarks/`: A-n32-k5, A-n45-k6, A-n60-k9, A-n80-k10 (`.vrp`); their
best-known values are in `data/benchmarks/bks.csv`, which overrides the outdated `.vrp` headers.
Tiny ground-truth instances (7, 8, 9 customers, optimum in the COMMENT line) are in `data/tiny/`; `medidrone.exact.exact_cvrp` solves them exactly.

## Team instance

`data/medidrone/medidrone-n100.json` is generated once from the team seed and committed; load it with
`medidrone.instance.load_medidrone()`. Do not regenerate it on another machine (random streams can differ between numpy versions).
To rewrite it: `PYTHONPATH=src .venv/bin/python -m medidrone.instance`.

## M2 demo

Clarke-Wright and the GA on one instance, with the independent feasibility check:

```
PYTHONPATH=src .venv/bin/python scripts/demo_m2.py data/benchmarks/A-n32-k5.vrp --time 10 --seed 1
```

## Tabu Search

Starts from Clarke-Wright (folded into K routes) and returns the best K-feasible solution found in the time limit:

```
PYTHONPATH=src .venv/bin/python -c "
from medidrone.instance import load_vrp
from medidrone.solution import check
from medidrone.tabu import run_ts
inst = load_vrp('data/benchmarks/A-n32-k5.vrp')
r = run_ts(inst, seed=1, time_limit=10)
print(r.best_cost, r.iters, check(inst, r.best_sol))"
```

Parameters: `medidrone.tabu.TSParams` (tenure range, candidate list size, λ adaptation); see `ARCHITECTURE.md` 4.4.

## Experiments

The final results come from one machine (the Mac, `ARCHITECTURE.md` 6). Every row passes `check()` with its cost
recomputed from scratch before it is written; an interrupted run can be restarted and skips the runs already done.

```
PYTHONPATH=src .venv/bin/python experiments/run_main.py      # 4 benchmarks + team instance, GA/TS x seeds 1-10 + CW -> results/runs.csv
PYTHONPATH=src .venv/bin/python experiments/run_tiny.py      # tiny instances vs the exact optimum -> results/tiny.csv
PYTHONPATH=src .venv/bin/python experiments/run_scaling.py   # Task 6: time per GA generation / TS iteration / TS move vs n -> results/scaling.csv
PYTHONPATH=src .venv/bin/python experiments/theory_facts.py  # the numbers quoted in the complexity chapter (about 10 s)
PYTHONPATH=src .venv/bin/python experiments/make_figures.py  # every table and figure of the report -> report/tables, report/figures
```

Next to each CSV, `results/<csv name>/<instance>/<algo>_s<seed>.json` holds that run's solution and improvement trace.
`make_figures.py` reads only the CSVs and those JSON files (plus `results/ga_tuning.csv` from `scripts/tune_ga.py`);
it skips, and says so, every output whose input does not exist yet. Smoke run on any machine (shorter budget, so
`--out` must point somewhere other than `results/`):

```
PYTHONPATH=src .venv/bin/python experiments/run_main.py --time 2 --seeds 1 1 --out /tmp/smoke.csv
PYTHONPATH=src .venv/bin/python experiments/run_tiny.py --time 1 --seeds 1 2 --out /tmp/tiny.csv
PYTHONPATH=src .venv/bin/python experiments/run_scaling.py --ns 25 50 100 --reps 1 --out /tmp/scaling.csv
PYTHONPATH=src .venv/bin/python experiments/make_figures.py --runs /tmp/smoke.csv --tiny /tmp/tiny.csv \
    --scaling /tmp/scaling.csv --tables /tmp/tables --figures /tmp/figures
```

## Report

The chapters are Markdown files in `report/` (`01_introduction.md` … `07_references.md`, then the appendices).
They pull in the generated tables (`report/tables/*.md`) and figures (`report/figures/*.pdf`) from `make_figures.py`
through the filter `report/include.lua`; until a table or figure exists, the PDF shows a "TODO: missing ..." note in
its place and `build.sh` counts it.
`bash report/build.sh` builds `report/build/report.pdf`. It needs pandoc ≥ 3 and tectonic on PATH, or their paths in
`$PANDOC` / `$TECTONIC` (Mac: `brew install pandoc tectonic`; Windows: pandoc via winget, tectonic from its release page).
Names, student IDs and the course code go only into `report/private.yaml`, which is never committed (D10); `build.sh`
reads it when it exists. The first build needs internet: tectonic downloads the LaTeX packages and fonts it uses
(Libertinus, DejaVu Sans Mono) once and caches them, so the PDF looks the same on every machine.
