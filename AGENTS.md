# AGENTS.md — team and agent work split

A team of 3, each person working with their own agent (Claude, etc.). **This file is shared and lives in the repo.**
Read `ARCHITECTURE.md` first (the locked decisions are there and are not repeated here), then this file.
Your personal status notes (`PROGRESS.md`, `CLAUDE.md`) stay local and are not committed.

## 1. Roles and file ownership

Every file has exactly one owner. **Do not edit someone else's file**: if you need a change, ask the owner
(issue/message) and let them make it. This avoids merge conflicts and keeps "who wrote this" clear at the defense.

| Role | Area | Files owned |
|---|---|---|
| **A** | Core + GA | `src/medidrone/{instance,solution,clarke_wright,split,ga,exact}.py`, and the tests for these under `tests/` |
| **B** | Tabu Search | `src/medidrone/tabu.py`, `tests/test_tabu.py`, the TS parameter-study script |
| **C** | Theory + experiments + report | `src/medidrone/viz.py`, `experiments/*`, `results/*`, `report/*`, slides |

Shared files (`ARCHITECTURE.md`, `AGENTS.md`, `README.md`, `requirements.txt`, `pyproject.toml`): tell the team before
changing them, let one person make the change, and everyone else pulls `main`.

Current status (keep it up to date, last: 4 Dec): A has delivered `Instance`/`load_vrp`/`build_instance`,
`cost`/`check`/`Result`, `clarke_wright`, `split`/`split_penalized`/`split_both`, `run_ga`/`GAParams`,
`make_medidrone`/`load_medidrone`/`save_instance` (+ the committed team instance file), `exact_cvrp` and the tiny instances.
BKS values are in `data/benchmarks/bks.csv` (the `.vrp` headers of A-n60-k9 and A-n80-k10 are outdated; the parser uses the csv).
Appendix B (`report/ai_usage.md`): A's and C's sections are written; B fills in the TODOs of its drafted section.
Pseudocode and complexity proofs for CW / Split / GA are in `report/pseudocode_A.md` (for C); the GA parameter study is in
`results/ga_tuning.csv`.
B has delivered `run_ts`/`TSParams` (`tabu.py`): relocate, swap, 2-opt, 2-opt*,
arc tabu list, adaptive λ, starts from CW with more than K routes; tests in `tests/test_tabu.py` (delta == full
recomputation for every move). Next for B: TS parameter study, pseudocode for C, Appendix B section.
C has delivered the Task 1 draft `report/02_complexity.md` (problem definition, NP membership, HC → TSP → CVRP, Bin Packing
feasibility, Bosphorus metric proof, approximation bonus; every number in it comes from `experiments/theory_facts.py`)
and `viz.py`: `plot_instance`, `plot_routes`, `plot_convergence`, `crossing_summary` (tests in `tests/test_viz.py`).
C has also delivered the experiment pipeline: `experiments/common.py` (D8 CSV schema, `check()` gate, D7 budgets, seed
rules, worker count), `run_main.py` (4 benchmarks + team instance, GA/TS × seeds 1–10, CW baseline → `results/runs.csv`
+ one JSON per run with solution and trace; resumable) and `run_tiny.py` (optimum hit rate and time to optimum →
`results/tiny.csv`); tests in `tests/test_experiments.py`, `test_run_main.py`, `test_run_tiny.py`. The report chapters
live in `report/` (`01_introduction.md` … `07_references.md`, appendices) and are built with `bash report/build.sh`:
the introduction and the complexity chapter are written, 03–06 are outlined with TODO markers, and the PDF already builds.
C has also delivered `run_scaling.py` (Task 6: time per GA generation / TS iteration / TS move with and without deltas
against n, log-log slopes; a preview on Windows matches the predictions 2 / 1 / 0 / 1 for n ≥ 100), `viz.plot_scaling`
and `viz.plot_sensitivity` (one-factor-at-a-time dot plot, used for `results/ga_tuning.csv`; B's TS study will use it
too), and `make_figures.py`: every table and figure of the report from the CSVs (own exact Wilcoxon signed-rank test,
no scipy), written to `report/tables/` and `report/figures/` and pulled into the chapters by `report/include.lua`;
an output whose input does not exist yet is skipped and shows as a "TODO: missing" note in the PDF. The end-to-end
smoke run (short runs → `make_figures` → PDF) works. The Methods (03) and Task 6 (04) chapters are drafted; in 05
and 06 everything that does not depend on the final numbers is written. Next for C: the final runs on the Mac after
the code freeze, the text that depends on them, the slides.
**Final experiments run on the Mac** (decided 4 Dec): every row in `results/runs.csv` comes from that one machine, and
parallel workers stay at or below its performance-core count. Other machines are for development and smoke runs only.

## 2. Handoffs between roles (the contract)

Interfaces are in `ARCHITECTURE.md` Section 3. Who is waiting for what:

| Who is waiting | For what | Status |
|---|---|---|
| B, C | `Instance`, `load_vrp`, `cost`, `check`, `Result` (`best_sol` is None when no K-feasible solution was found) | ready |
| B | `clarke_wright(inst)` (TS starting solution). It may use more than K routes (7 on A-n45-k6, K = 6): TS must start from it anyway and remove the extra route through the λ-penalty | ready |
| C | Team instance: `load_medidrone()` (committed file `data/medidrone/medidrone-n100.json`; do not regenerate it). Tiny instances `data/tiny/T-n{8,9,10}-k3.vrp` with the optimum in the COMMENT line, `exact_cvrp(inst)` | ready |
| C | `run_ga(inst, seed, time_limit, params=None, trace=False, callback=None)` | ready, signature in `ARCHITECTURE.md` Section 3 |
| C | `run_ts(inst, seed, time_limit, params=None, init=None, trace=False)` | ready, signature in `ARCHITECTURE.md` Section 3 |
| C | B's TS parameter study as a CSV in the `results/runs.csv` schema (tenure vs gap at least, tuning seeds 1000+), for the sensitivity plot | open |
| C | TS pseudocode and per-iteration complexity (like `report/pseudocode_A.md`), for the Methodology and Task 6 chapters | open |
| A, B | `viz.plot_convergence(curves, path, bks=...)` and `viz.plot_routes(inst, sol, path)` for your own diagnostics (`curves` = `{"GA": [trace per seed], "TS": [...]}` from `Result.trace`) | ready |
| A, B | A smoke run of your algorithm through the official pipeline (same `check()` gate as the final run): `run_main.py --algos ga --time 2 --seeds 1 1 --out <tmp>.csv`. With `--time` an `--out` other than `results/runs.csv` is required | ready |
| C (observed 4 Dec) | **B: TS stalls on A-n80-k10.** 60 s, seed 1: 1840, no improvement on the CW start at all; 20 s, seeds 1001–1004: 1829 / 1840 / 1839 / 1819, the last improvement always within the first 0.7–5.7 s (about 110 iterations/s on a Windows i7). A-n32 and A-n45 reach the optimum, A-n60 is at 0.9 %. Worth a look in the TS parameter study (tenure, λ) before the code freeze | open |
| C (observed 4 Dec) | **A: GA barely improves on CW on A-n60-k9 / A-n80-k10.** 60 s, seed 1: 1408 → 1406 and 1840 → 1838 (on A-n45, 30 s: 975, 3.3 %). Looks like the plateau in `ARCHITECTURE.md` 4.3; the memetic bonus (2-opt) may fix it. Before the code freeze | open |
| everyone | Code freeze date before the final run on the Mac (proposal: 9 Dec); after it only bug fixes, and every fix means a re-run | to decide |
| everyone | `report/private.yaml` (names, student IDs, course code) and `report/build/` are in `.gitignore`, so nobody commits them by accident (D10) | done (4 Dec) |

If you need to change a signature, ask the team first, update `ARCHITECTURE.md`, then change the code.
Until A's part arrives, B may use a temporary draft of `Result`, but keep it inside `tabu.py`.

## 3. Common rules (for every agent)

- **Solution format** `list[list[int]]`, customer ids 1..n, the depot (0) is not written.
- Benchmark distances use `nint`, the team instance uses floats. Do not compute distances yourself, use `inst.dist`.
- No off-the-shelf VRP/metaheuristic libraries (OR-Tools, PyVRP, HGS, jMetal...). Our own code only.
- Every reported solution passes `check()` first. If `check()` returns errors, the result is not written to the CSV.
- Tuning seeds are 1000+, final runs use 1–10. Never mix them. The team seed (11019) is used only inside `make_medidrone`; it is not an algorithm seed.
- Python 3.12, `.venv`. Tests: `.venv/bin/pytest` (Windows: `.venv\Scripts\python -m pytest`; on Windows every
  `.venv/bin/...` command in the docs is `.venv\Scripts\...`). Every new behaviour gets a test (delta == full recomputation, Split == brute force, etc.).
- Small steps, no big one-shot rewrites. Code and tests arrive together.
- Write code in the module **you own**; import other people's modules, never copy them.
- If you adapted a function from somewhere, put the source in its docstring (PDF rule: mark which parts are ours and which are adapted).
- AI usage: add prompts and which part they were used for to `report/ai_usage.md` for Appendix B (C compiles it, everyone adds their own lines).

## 4. Git

- One branch per role: `a/core-ga`, `b/tabu`, `c/experiments`. Changes reach `main` via PR; at least one other person reviews.
- Since file ownership is separate per branch, no conflicts are expected. If one appears, it is in a shared file; ask its owner.
- Agents do not run `git commit` / `git push`; a human does (or explicitly asks the agent to). An agent may stage changes and propose a commit message.
- A `Co-Authored-By` trailer for the AI tool in commit messages is each person's own choice (role A's commits carry one). Declare AI use in Appendix B either way.
- The repo is private. Course code, instructor name and student IDs are not written into the repo.

## 5. Session flow (for every agent)

1. `git pull`, check that `.venv/bin/pytest` is green.
2. Read the decisions in `ARCHITECTURE.md`; pick the next task for your role.
3. Small step → test → run.
4. If a decision comes up: ask the team first, then write it into `ARCHITECTURE.md`, then code it.
5. When done, update your own `PROGRESS.md` (local).

## 6. Timeline summary

| Date | A | B | C |
|---|---|---|---|
| 28–30 Nov | `Result`, `make_medidrone`, start of the GA | TS skeleton (against a stub), moves + delta tests | M1 (theory, seed calculation, instance plot) |
| 1–4 Dec | GA → **M2 demo (A-n32-k5)** | TS: relocate/swap/2-opt, tabu list | Task 1 theory draft, `viz.py`, `common.py`, `run_main.py`, `run_tiny.py`, report skeleton + PDF build (done) |
| 5–8 Dec | GA tuning, `exact.py` | TS done (adaptive λ), parameter study | Task 6 `run_scaling.py`, sensitivity plots, `make_figures.py`, Methods and Task 6 chapters |
| 9–11 Dec | Bug fixing | Bug fixing | Code freeze → full run on the Mac, plots |
| 12–13 Dec | Pseudocode (CW, Split, GA) → C | Pseudocode (TS) → C | Report, slides, README, Appendix A/B → **13 Dec 23:59** |

Defense: everyone must be able to explain every part. Hold a weekly 30-minute "explain it to each other" session.
