# medidrone-cvrp

Capacitated routing (CVRP) with Clarke-Wright, Genetic Algorithm (giant tour + Split) and Tabu Search.
Design decisions: see `ARCHITECTURE.md`.

## Setup (Python 3.12, the version we test with)

```
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest
```

Benchmarks (CVRPLIB Set A) go into `data/benchmarks/`: A-n32-k5, A-n45-k6, A-n60-k9, A-n80-k10 (`.vrp`).
