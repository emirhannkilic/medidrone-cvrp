# medidrone-cvrp

Capacitated routing (CVRP) with Clarke-Wright, Genetic Algorithm (giant tour + Split) and Tabu Search.
Design decisions: see `ARCHITECTURE.md`.

## Setup (Python 3.12, the version we test with)

```
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest
```

Benchmarks (CVRPLIB Set A) go into `data/benchmarks/`: A-n32-k5, A-n45-k6, A-n60-k9, A-n80-k10 (`.vrp`).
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
