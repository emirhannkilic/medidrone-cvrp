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

Current status (keep it up to date, last: 2 Dec): A has delivered `Instance`/`load_vrp`/`build_instance`,
`cost`/`check`/`Result`, `clarke_wright`, `split`/`split_penalized`/`split_both`, `run_ga`/`GAParams`,
`make_medidrone`/`load_medidrone`/`save_instance` (+ the committed team instance file), `exact_cvrp` and the tiny instances.
BKS values are in `data/benchmarks/bks.csv` (the `.vrp` headers of A-n60-k9 and A-n80-k10 are outdated; the parser uses the csv).
Appendix B (`report/ai_usage.md`): A's section is written; B and C add theirs.
Pseudocode and complexity proofs for CW / Split / GA are in `report/pseudocode_A.md` (for C); the GA parameter study is in
`results/ga_tuning.csv`.
B has delivered `run_ts`/`TSParams` (`tabu.py`): relocate, swap, 2-opt, 2-opt*,
arc tabu list, adaptive λ, starts from CW with more than K routes; tests in `tests/test_tabu.py` (delta == full
recomputation for every move). Next for B: TS parameter study, pseudocode for C, Appendix B section.

## 2. Handoffs from A to B and C (the contract)

Interfaces are in `ARCHITECTURE.md` Section 3. Who is waiting for what:

| Who is waiting | For what | Status |
|---|---|---|
| B, C | `Instance`, `load_vrp`, `cost`, `check`, `Result` (`best_sol` is None when no K-feasible solution was found) | ready |
| B | `clarke_wright(inst)` (TS starting solution). It may use more than K routes (7 on A-n45-k6, K = 6): TS must start from it anyway and remove the extra route through the λ-penalty | ready |
| C | Team instance: `load_medidrone()` (committed file `data/medidrone/medidrone-n100.json`; do not regenerate it). Tiny instances `data/tiny/T-n{8,9,10}-k3.vrp` with the optimum in the COMMENT line, `exact_cvrp(inst)` | ready |
| C | `run_ga(inst, seed, time_limit, params=None, trace=False, callback=None)` | ready, signature in `ARCHITECTURE.md` Section 3 |
| C | `run_ts(inst, seed, time_limit, params=None, init=None, trace=False)` | ready, signature in `ARCHITECTURE.md` Section 3 |

If you need to change a signature, ask the team first, update `ARCHITECTURE.md`, then change the code.
Until A's part arrives, B may use a temporary draft of `Result`, but keep it inside `tabu.py`.

## 3. Common rules (for every agent)

- **Solution format** `list[list[int]]`, customer ids 1..n, the depot (0) is not written.
- Benchmark distances use `nint`, the team instance uses floats. Do not compute distances yourself, use `inst.dist`.
- No off-the-shelf VRP/metaheuristic libraries (OR-Tools, PyVRP, HGS, jMetal...). Our own code only.
- Every reported solution passes `check()` first. If `check()` returns errors, the result is not written to the CSV.
- Tuning seeds are 1000+, final runs use 1–10. Never mix them. The team seed (11019) is used only inside `make_medidrone`; it is not an algorithm seed.
- Python 3.12, `.venv`. Tests: `.venv/bin/pytest`. Every new behaviour gets a test (delta == full recomputation, Split == brute force, etc.).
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
| 1–4 Dec | GA → **M2 demo (A-n32-k5)** | TS: relocate/swap/2-opt, tabu list | `run_main.py`, tiny scripts, CSV schema |
| 5–8 Dec | GA tuning, `exact.py` | TS done (adaptive λ), parameter study | Task 6 measurement scripts |
| 9–11 Dec | Bug fixing | Bug fixing | Full run, plots |
| 12–13 Dec | Pseudocode (CW, Split, GA) → C | Pseudocode (TS) → C | Report, slides, README, Appendix A/B → **13 Dec 23:59** |

Defense: everyone must be able to explain every part. Hold a weekly 30-minute "explain it to each other" session.
