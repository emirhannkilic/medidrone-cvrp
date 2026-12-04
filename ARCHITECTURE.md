# ARCHITECTURE.md — medidrone-cvrp

CMP 3005 Term Project (Fall 2026–27): CVRP, Clarke–Wright + GA (giant tour + Split) + Tabu Search.
Spec: `docs/CMP3005_Term_Project_2026-27.pdf`. Team: 3 people.

**The decisions in this file are locked.** If you need to deviate, discuss it with the team first, then update this file, then change the code.

Deadlines: M1 (recommended) 20 Nov — passed, write it now · M2 demo 4 Dec · Final 13 Dec 23:59 (Teams) · Defense: last lecture of the semester.

---

## 1. Locked decisions

| # | Decision | Rationale |
|---|---|---|
| D1 | **Python 3 + Numba** (hot loops with `@njit`). Get it correct in pure Python first; compile only measured bottlenecks. | TS evaluates ~n² candidate moves per iteration; pure Python manages very few iterations in 60 s. Numba is not a solver library, so it is allowed. |
| D2 | Solution = `list[list[int]]`, depot (0) is **not written**, customers are 1..n | One shared format for the checker and CSV output. Algorithms may use their own structures internally but expose this format. |
| D3 | **Penalized Split with K+2 layers** (`split_penalized`): DP state `(number of routes, giant-tour position)`, at most K+2 routes, fitness = cost + P·max(0, routes − K). Complexity O((K+2)·n·L). **The final reported solution must be K-feasible** (no penalty, passes `check()`). The hard-limit `split(max_routes=K)` stays as a helper (tests / final polishing). | (Revised 28 Nov.) A hard K limit locks the GA on tight instances: of 300 random giant tours, the number splittable into K routes is A-n32: 300, **A-n45-k6: 0** (Σq=593, K·Q=600), A-n60: 132, A-n80: 74; the CW tour is also unsplittable on A-n45. With K+2 layers every tour gets a finite fitness. Same idea as the λ-penalty in TS (D4). L = max customers per route. |
| D4 | **TS capacity handling: allow infeasible moves with a λ-penalty, λ adaptive** | On tight instances, searching with feasible moves only gets stuck. Adaptation: if the search is feasible too often λ↓, if infeasible for too long λ↑. Aspiration accepts only a **feasible** new global best. To be justified in the report. |
| D5 | **Benchmark distances use `nint`** (nearest integer), the team instance uses **float** | CVRPLIB BKS values are given for rounded distances; without rounding the gap is wrong. |
| D6 | Distance matrix precomputed (`float64`, (n+1)×(n+1)); integer-valued on benchmarks | O(1) lookup, required for delta evaluation. |
| D7 | **Equal wall-clock budget**: n ≤ 50 → 30 s, n > 50 → 60 s; 10 seeds/instance/algorithm | Protocol from the PDF. Numba JIT compilation is warmed up **before the timer starts**, not part of the budget. |
| D8 | Results in a single CSV schema, one row per run | Report tables and plots are generated from the CSV only (one command in the README). |
| D9 | **No** off-the-shelf VRP/metaheuristic libraries (OR-Tools, PyVRP, HGS, etc.) | PDF Section 7. An ILP solver is allowed only for ground truth on tiny instances. |
| D10 | Repo is **private**, named `medidrone-cvrp`, no course code / instructor name / student IDs | Keep the assignment solution unsearchable. The seed calculation is written in the report; raw IDs are not kept in the repo. |

## 2. Repo layout

```
medidrone-cvrp/
├── ARCHITECTURE.md
├── AGENTS.md
├── README.md                 # exact command for every table/figure
├── pyproject.toml / requirements.txt
├── docs/                     # assignment PDF
├── data/
│   ├── benchmarks/           # A-n32-k5.vrp, A-n45-k6.vrp, A-n60-k9.vrp, A-n80-k10.vrp + bks.csv (BKS, overrides the headers)
│   ├── tiny/                 # T-n8-k3, T-n9-k3, T-n10-k3 (7/8/9 customers; optimum in the COMMENT line)
│   └── medidrone/            # medidrone-n100.json: team instance (generated once from the seed, committed)
├── src/medidrone/
│   ├── instance.py           # Instance, TSPLIB/CVRPLIB parser, generators
│   ├── solution.py           # cost(), check(), Result
│   ├── clarke_wright.py
│   ├── split.py              # Split DP: hard limit + penalized K+2 variant (njit later)
│   ├── ga.py                 # giant-tour GA (njit core)
│   ├── tabu.py               # TS: moves, delta, tabu list (pure Python for now, njit only if measured)
│   ├── exact.py              # tiny instances: brute force / DP
│   └── viz.py                # route plots, Bosphorus line, convergence
├── scripts/                  # A: demo_m2.py (M2 demo), tune_ga.py (GA parameter study)
├── experiments/              # C
│   ├── common.py             # CSV schema (D8), check() gate, budgets (D7), seed rules, worker count
│   ├── theory_facts.py       # the numbers quoted in the complexity chapter
│   ├── run_main.py           # 4 benchmarks + team instance, 10 seeds, CW baseline
│   ├── run_tiny.py           # rate of reaching the optimum, time to optimum
│   ├── run_scaling.py        # Task 6: time per GA generation / TS iteration / TS move vs n, log-log slopes
│   └── make_figures.py       # every table and figure from the CSVs -> report/tables, report/figures; the parameter
│                             # studies come from scripts/tune_ga.py (A) and B's TS study, in the results/runs.csv schema
├── results/                  # raw CSVs (tracked in git) + runs/<instance>/<algo>_s<seed>.json (solution + trace)
├── tests/
└── report/                   # Markdown chapters 01_…07_ + appendices → PDF with build.sh (pandoc + tectonic);
                              # tables/ and figures/ come from make_figures.py, include.lua pulls them in
```

Separation of concerns as the PDF requires: parsing/generation · representation + evaluation · CW · GA · TS · experiment scripts live in separate modules.

## 3. Shared interface (A and B code against this)

```python
@dataclass(frozen=True)
class Instance:
    name: str
    n: int                      # number of customers
    Q: int                      # capacity
    K: int                      # fleet size (at most K routes)
    demand: np.ndarray          # int64, length n+1, demand[0] = 0
    dist: np.ndarray            # float64, (n+1, n+1), symmetric, zero diagonal
    coords: np.ndarray          # float64, (n+1, 2)
    side: np.ndarray | None     # medidrone: 0=Europe, 1=Asia; None for benchmarks
    bks: float | None           # benchmark BKS; tiny instances: the exact optimum from the COMMENT line

Solution = list[list[int]]      # each route: customer ids, no depot

def cost(inst: Instance, sol: Solution) -> float
def check(inst: Instance, sol: Solution) -> list[str]   # empty list = feasible
def load_vrp(path: str) -> Instance                      # nint distances
def make_medidrone(seed: int = TEAM_SEED, n: int = 100) -> Instance  # float distances + P (team instance: run once; other seeds/n: Task 6)
def load_medidrone(path=MEDIDRONE_PATH) -> Instance      # loads the committed team instance (use this)
def exact_cvrp(inst) -> tuple[float, Solution] | None    # tiny instances only (Held-Karp + subset partition)
```

`check()` is the independent validator: ① every customer exactly once, ② every route load ≤ Q, ③ number of routes ≤ K, ④ cost recomputed from scratch. **Every solution written to the CSV passes `check()` first**; if it fails, the run is not recorded and an error is raised.

Algorithm signatures:

```python
clarke_wright(inst) -> Solution
run_ga(inst, seed: int, time_limit: float, params: GAParams | None = None, trace: bool = False, callback=None) -> Result
run_ts(inst, seed: int, time_limit: float, params: TSParams | None = None, init: Solution | None = None, trace: bool = False) -> Result
# run_ts: params None -> TSParams() defaults, init None -> clarke_wright(inst); the clock starts before CW (same as run_ga)
# Result (solution.py): best_sol (best K-feasible solution, None if none was found), best_cost (inf then),
#                        iters, elapsed, trace: list[(t, best K-feasible cost)] | None
```

## 4. Algorithm specifications

### 4.1 Clarke–Wright
- Start: one route `0→i→0` per customer. Savings `s(i,j) = d(0,i)+d(0,j)−d(i,j)`, all pairs in decreasing order.
- Merge: join if i and j are **endpoints** of different routes and the combined load ≤ Q.
- CW can leave more than K routes (A-n45-k6: 7 routes, K = 6). **Decision (28 Nov): no repair step.** `clarke_wright` returns the solution as it is; TS must accept a start that uses more than K routes and reduce them through the λ-penalty (D4); the GA receives the CW solution as a giant tour anyway. The report states which benchmark CW solutions are K-infeasible.
- Complexity: O(n² log n) (O(n²) pairs, sorting dominates).

### 4.2 Split (penalized, K+2 layers — see D3)
- Giant tour `T[1..n]`. DAG nodes: `0..n` (positions). Arc `(i, j)` = route `T[i+1..j]`; present iff `load ≤ Q`. Arc cost: `d(0,T[i+1]) + Σ d(T[k],T[k+1]) + d(T[j],0)`, O(1) via a prefix sum of consecutive legs.
- Recurrence: `V[k][j] = min_{i<j, load(i+1..j) ≤ Q} V[k-1][i] + cost(i,j)`, `V[0][0]=0`. Hard limit: answer `min_{k≤K} V[k][n]` (`split`, None if none exists). Penalized: `R = K+2`, answer `min_{k≤R} V[k][n] + P·max(0, k−K)` (`split_penalized`).
- Complexity: unlimited fleet O(n·L) (the inner loop breaks early once load > Q, `L` ≤ max customers per route), worst case O(n²). With R layers O(R·n·L); the penalized variant uses R = K+2.
- Penalty P: in the GA, a value of the order of the average route cost (constant; a tunable parameter, reported).
- `pred[k][j]` is stored for backtracking.

### 4.3 GA
- Chromosome: permutation of the n customers (giant tour). Fitness: the `split_penalized` fitness (distance + P·extra routes). The reported incumbent is the best <=K cut of any evaluated tour: `split_both` returns it next to the penalized winner (the winner may use K+1 routes although a <=K cut exists, so taking the incumbent from the winner would miss solutions).
- Selection: binary tournament. Crossover: OX. Mutation: swap/inversion/insertion (probability is a parameter).
- Replacement: μ+λ-like, elitism (best k individuals kept), **duplicates (same fitness/tour) rejected**.
- Initial population: random permutations + the CW solution flattened into a giant tour (seed individual).
- To tune: population size, crossover rate, mutation rate, penalty P. There is no separate elite count: (μ+λ) selection already keeps the best individuals.
- Optional (bonus): memetic — intra-route 2-opt on offspring. **Not done for M2 (decision 28 Nov): the plain GA is kept.** Observed: on A-n32-k5 it plateaus at 827 (5.5% gap, seed 3); by generation 200 all 50 individuals decode to the same route plan, and decoded-plan dedupe + random immigrants did not help (6 paired seeds). Report this as an observed plateau of this implementation and budget.
- Cost of one generation: `P · (O((K+2)·n·L) Split + O(n) operators)`; to be derived in the report.

### 4.4 Tabu Search
Implemented in `tabu.py` (2 Dec); the spec below matches the code.
- Start: CW (or a given `init`). The search works on **exactly K route slots** (some may be empty), so the fleet limit holds by construction. A start with more than K routes is folded into K slots (`fold_to_k`: the lightest route is appended to the next lightest) and the resulting overload is removed by the λ-penalty (4.1 decision).
- Moves (4): **relocate** (i right after / right before a neighbour j, or into an empty slot), **swap** (different routes), **2-opt** (intra-route segment reversal; reversing a whole route is skipped as a no-op), **2-opt\*** in both variants (a: tail exchange; b: i joins j and succ(i) joins succ(j), pieces reversed). Each move changes at most 4 arcs.
- **O(1) delta**, example (relocate customer `i`, from between `p→i→s` into the arc `a→b`):
  `Δ = d(p,s) + d(a,i) + d(i,b) − d(p,i) − d(i,s) − d(a,b)`; the load change `±q_i` updates the λ-penalty term.
- Overload delta is also O(1): route loads and prefix loads are kept per route (refreshed in O(route length) after a move).
- Tabu list: **removed arcs (decided 2 Dec).** After a move its removed arcs may not be re-added for `tenure` iterations, tenure random in `[tenure_min, tenure_max]`; a move is tabu if it adds at least one tabu arc. If every move is tabu, the iteration is skipped and the tenures run down.
- Candidate list: the `m` nearest neighbours of each customer (the neighborhood-size parameter).
- Selection: best admissible move by `Δdistance + λ·Δoverload` (first one wins on ties, so a seed gives a reproducible run).
- Aspiration: a tabu move is allowed if it yields a feasible new global best.
- Penalty: `f = cost + λ · overload`, `overload = Σ_r max(0, load_r − Q)`. λ starts at `cost(init) / Σq` (distance per unit of load) unless `lam_init` is given. Every `lam_period` iterations: all feasible → λ / `lam_factor`, all infeasible → λ · `lam_factor`, mixed → unchanged; λ is clamped to `[1e-6, 1e9]` (D4).
- Incumbent: only K-feasible solutions; the cost is recomputed from scratch before it is stored (no float drift). The running distance is also recomputed every 1000 iterations.
- Parameters (`TSParams`, defaults): `tenure_min=8`, `tenure_max=16`, `n_neighbors=10`, `lam_init=None`, `lam_factor=1.5`, `lam_period=10`, `max_iters=None` (tests only). Invalid values raise `ValueError`; so does an `init` that does not visit every customer exactly once.
- Stopping: wall-clock. Reported: tenure, candidate list size, initial λ and adaptation step.
- One iteration: O(|candidate moves|) delta evaluations + O(1)/O(route length) to apply; the O(n) comparison with full re-evaluation is shown in Task 6.

## 5. Data rules

### Benchmark (CVRPLIB Set A)
A-n32-k5, A-n45-k6, A-n60-k9, A-n80-k10. BKS values live in `data/benchmarks/bks.csv` (784 / 944 / 1354 / 1763, CVRPLIB) and override the `.vrp` headers. Write the parser from scratch. `nint(x) = int(x + 0.5)`.

### MediDrone team instance
- Seed = the sum of the **last four digits of the team members' student IDs** (the calculation is in the report; raw IDs are not in the repo).
- 1000×1000 square, depot (500, 500). **Depot x=500 → Asian side (x ≥ 500)**; so every customer on the European side pays P to reach the depot.
- n=100: 4–6 clusters + ~20% uniform. `q_i ~ U{1..30}`, `Q=100`, `K = ⌈Σq/Q⌉ + 1`.
- `d(i,j) = Euclid(i,j) + P·[side(i) ≠ side(j)]`, `P = 150`.
- Bosphorus metric proof (Task 1.4): if `i,j` are on different sides, `k` is on the side of one of them → `d(i,k)+d(k,j)` contains at least one `P` → `d'(i,k)+d'(k,j) ≥ d(i,j)+P = d'(i,j)`. If they are on the same side, there is no P on the left-hand side and the original triangle inequality suffices.
- Note: `nint` can break the triangle inequality by small amounts; the metric assumption is not needed for the DP/Split on benchmarks, only for the savings logic of CW. State this in the report.

### Tiny
n = 7, 8, 9 (three instances: `data/tiny/T-n8-k3.vrp`, `T-n9-k3.vrp`, `T-n10-k3.vrp`, synthetic, fixed seeds 7/8/9, optima 333 / 352 / 327 in the COMMENT line). Exact optimum from `exact_cvrp` (Held-Karp per subset + subset partition), cross-checked by enumerating all permutations with Split. Table: how many of 10 runs each of GA and TS reached the optimum.

## 6. Experimental protocol

- 10 seeds/instance/algorithm, seeds recorded in the CSV. Same budget (D7), hardware reported.
- **All final runs on one machine: the Mac** (decided 4 Dec). Other machines only for development and smoke runs.
- Run in parallel only up to the number of physical cores (on Apple Silicon: performance cores only, efficiency cores
  are slower); no core oversubscription, for fairness. `experiments/common.py` `default_workers()` applies this rule.
- Reported: best / mean / std / runtime / gap%. `Gap = 100·(Cost − BKS)/BKS`.
- Plots: convergence (≥1 medium instance, GA vs TS), route map of the team instance (one colour per route, Bosphorus line, how many routes cross), parameter sensitivity (≥1: tabu tenure vs gap or mutation rate vs diversity), Task 6 log-log slope.
- Bonus: Wilcoxon signed-rank (GA vs TS), memetic GA, approximation algorithms paragraph.

**CSV schema** (`results/runs.csv`): `instance, algo, seed, params_id, cost, bks, gap_pct, time_s, iters, feasible, hardware`.
The same schema is used by `results/tiny.csv` and by the parameter studies. Clarke–Wright is deterministic: one row per
instance with `seed = 0`. A run without a K-feasible solution gets `feasible = False` and cost `nan`; a CW solution
that only exceeds K (A-n45-k6) is written with its cost and `feasible = False`, for the report.

## 7. Roles

| Person | Area | Files |
|---|---|---|
| **A** | Core + GA | `instance.py`, `solution.py`, `clarke_wright.py`, `split.py`, `ga.py`, `exact.py` (tiny) |
| **B** | Tabu Search | `tabu.py`, TS parameter study |
| **C** | Theory + experiments + report | M1, Task 1, `viz.py`, `experiments/*`, report, slides |

Full ownership and handoff rules: `AGENTS.md`.

- The interface (Section 3) is locked on day one; until A's core arrives, B works against a temporary stub for `check/cost`.
- Weekly 30-minute "explain it to each other" session: everyone must be able to explain everything at the defense (questions are individual).
- Keep the contribution table (Appendix A) and the AI usage statement (Appendix B, 2–3 example prompts) from the start — do not leave them to the last day.

## 8. Timeline

| Date | Goal |
|---|---|
| 28–30 Nov | Interface lock · A: parser/evaluator/checker · C: M1 (theory draft, seed calculation, instance plot) |
| 1–4 Dec | A: CW + Split + GA → **M2 demo (A-n32-k5)** · B: TS (against the stub) · C: tiny + experiment infrastructure |
| 5–8 Dec | B: TS done · A: GA tuning · C: Task 6 scripts |
| 9–11 Dec | Full experiment run, parameter study, plots (leave room to re-run if a bug shows up) |
| 12–13 Dec | Report, slides, README, Appendix A/B · **submit 13 Dec 23:59** |

## 9. Testing and validation rules

- Unit tests for `check()`: missing/duplicate customer, capacity overflow, K overflow, wrong cost.
- Split: hand-verified output on known giant tours; compare against a brute force that tries every cut (both `split` and `split_penalized`, `tests/test_split.py`); test that random A-n45-k6 tours get a finite fitness.
- Delta test: for a random solution + random move, `delta == cost(new) − cost(old)`.
- On tiny instances GA/TS results are ≥ the exact optimum (they cannot go below it; if they do, it is a bug).
- Data-leakage / split warnings are ML-specific; the equivalent here is: **do not tune on the test seeds**. Use a separate seed set for parameter tuning (e.g. 1000+) and a different one for the final runs (e.g. 1–10).

## 10. Open items

- [x] BKS values: `data/benchmarks/bks.csv` (784 / 944 / 1354 / 1763, CVRPLIB). It overrides the `.vrp` headers, which hold older values for A-n60-k9 (1408) and A-n80-k10 (1764). Re-check the two changed values on the CVRPLIB page once before the final report.
- [x] Contents of the TS tabu list: removed arcs (B, 2 Dec, see 4.4). The justification goes in the report.
- [ ] TS parameter study (tenure, candidate list size, λ adaptation) on tuning seeds 1000+ — B.
- [x] CW leaving more than K routes (7 routes on A-n45-k6, K=6): no repair, TS starts from it with the λ-penalty (decided 28 Nov, see 4.1).
- [x] Experiment hardware: every final run on the Mac, workers ≤ its performance-core count (decided 4 Dec, see 6).
- [ ] Code freeze date before the final run on the Mac (proposal: 9 Dec); after it only bug fixes, and every fix means a re-run.
- [ ] Appendix B (`report/ai_usage.md`): roles A and C written (C: the member still confirms the proof check); role B
  drafted, B fills in the TODOs.
- [x] Report format: Markdown chapters → PDF with pandoc + tectonic (`report/build.sh`, decided 4 Dec by C, who owns
  `report/`). `report/private.yaml` and `report/build/` are in `.gitignore` (4 Dec).
