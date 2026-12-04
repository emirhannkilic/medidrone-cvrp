# AI tool usage statement

Per member. This section covers role A (core, Clarke–Wright, Split, GA, instance generation, ground truth).
Roles B and C add their own sections below.

## Role A

### Tools

1. **Claude Code** (Anthropic's command-line coding assistant, model Claude Sonnet 5.5), used throughout the repository.
2. **OpenAI Codex** (coding agent), used for a second opinion on the GA plateau and for the exact solver.

### What each tool was used for

| Part | Claude Code | Codex |
|---|---|---|
| Project planning, architecture decisions (`ARCHITECTURE.md`), team split (`AGENTS.md`) | drafted, the member decided | – |
| Instance parser, `Instance`, `cost`, `check` | written and tested | – |
| Clarke–Wright | written and tested | – |
| Split (1-D, layered, penalized, `split_both`) | written and tested against brute force | pointed out the incumbent-tracking flaw that `split_both` fixes |
| GA (`ga.py`) and its parameter study | written, run and analysed | suggested diagnostics for the plateau; ranked hypotheses |
| MediDrone generator and team instance | written and tested | checked that the committed file matches the generator |
| Exact solver (`exact.py`) and tiny instances | optima re-computed independently | wrote the solver, the three instances and their tests |
| Pseudocode and complexity write-up (`report/pseudocode_A.md`), demo script, README | drafted | – |
| Translation of project documents to English | done | – |

### Example prompts

Prompts were written in Turkish; translated here.

1. To Claude Code: "There is a PDF about our project in docs. How do you think we should proceed?"
   (planning; produced the milestone order and the first architecture decisions)
2. To Claude Code: "Add the penalized variant to split.py and its test, and update the architecture file too."
   (after a measurement showed that random tours on A-n45-k6 were never splittable into K routes)
3. To Codex: "My Genetic Algorithm gets stuck on a plateau I can't explain. You have no prior context, so here is
   everything. [problem, code, measurements, hypotheses H1–H5, questions]". This prompt was drafted by Claude Code at the
   member's request and pasted into Codex by the member. Codex answered with a ranked diagnosis and checks.

### How the output was verified (the member is responsible for all of it)

- Split: compared with a brute force over every cut of the tour on random instances (tests, `tests/test_split.py`).
- Exact optima of the tiny instances (333, 352, 327): recomputed by enumerating all customer permutations with Split.
- Incumbent-tracking flaw: reproduced with a test whose scenario occurs on random instances.
- Diversity collapse of the GA population: re-measured (seed 3 on A-n32-k5), not taken from the review.
- Best-known values 1354 (A-n60-k9) and 1763 (A-n80-k10): taken from CVRPLIB; the `.vrp` headers hold older values.
- Claims about a published VNS result (827 on A-n32-k5) come from Codex's web lookup and were not re-checked by the member.
  They are not used in the results, only as context. Re-check the source before citing it in the report.
- Full test suite (`.venv/bin/pytest`).

Code or text a member cannot explain at the defense does not count; each member explains the parts they own.

## Role B

Draft: the parts below marked TODO are for the role B member to fill in (only they know how `tabu.py` was first written).

### Tools

1. **Claude Code** (model Claude Opus 5.5): quality review of `tabu.py` and `tests/test_tabu.py`, documentation updates.
2. TODO: tools used while writing the first version of `tabu.py` and its tests (if any).

### What each tool was used for

| Part | Claude Code |
|---|---|
| `tabu.py` first version (moves, deltas, tabu list, adaptive λ) | TODO |
| Quality review (2 Dec) | found and fixed: λ unbounded (overflow to inf → nan on infeasible instances), unclear errors for an invalid `init` / `TSParams`, incumbent stored without checking the recomputed cost, λ window not reset when every move was tabu, whole-route 2-opt as a no-op move; added tests for each |
| Docs: TS section of `ARCHITECTURE.md` 4.4, status in `AGENTS.md`, README TS example | drafted, the member reviewed |

### Example prompts

1. To Claude Code: "we did our part B. Do a quality check. Make sure the code is readable and reliable."
2. To Claude Code: "are all the docs up to date? if not, can you update them for my friends so they can track the progress too?"
3. TODO: a prompt from writing the first version, if AI was used there.

### How the output was verified

- Every move's distance and overload delta is compared with a full recomputation, on A-n32-k5 and the team instance
  (`tests/test_tabu.py`).
- Every returned solution passes `check()`; the TS result on the tiny instance T-n8-k3 equals the exact optimum.
- Full test suite (`.venv/bin/pytest`).

## Role C

### Tools

1. **Claude Code** (model Claude Opus 5.5), used in the repository for the role C parts, step by step: the member
   chose the next step, Claude Code proposed and wrote it, ran the tests and the scripts, and the member reviewed.
2. Web search (via Claude Code and Antigravity/Gemini), used to check the bibliographic details of the approximation
   results in Section 2, the journal page ranges in Section 7, and the CVRPLIB URL and BKS values (`A-n60-k9 = 1354`,
   `A-n80-k10 = 1763`).
3. **Antigravity (Google DeepMind, Gemini)**, used for repository status checks, GitHub PR/auth troubleshooting, local
   `report/private.yaml` setup, M1/final PDF layout verification, and reference verification.

### What the tool was used for

| Part | Claude Code |
|---|---|
| Overview of the project state and the role C step plan | drafted from the repository and the assignment, the member decided the order |
| Task 1 theory (`report/02_complexity.md`) | drafted the definitions, proofs and the counter-example; every number is computed by `experiments/theory_facts.py`. **TODO**: the member's own check of every proof before submission |
| Approximation paragraph (bonus) | drafted; the ratios were checked against the papers found by web search, which corrected one claim (the $1 + (1 - 1/Q)\alpha$ ratio holds for unit / splittable demands, not for our unsplittable case) |
| `viz.py` (instance, route, convergence, scaling and sensitivity plots) | written and tested; every figure type was rendered and inspected, which exposed a misleading median (fixed) |
| Experiment scripts (`common.py`, `run_main.py`, `run_tiny.py`, `run_scaling.py`, `make_figures.py`) | written and tested (including own exact Wilcoxon signed-rank test); smoke/preview runs on the development machine only, the final runs are on one Mac |
| Report build (`build.sh`, `include.lua`, `m1/`), chapters `01`–`07` drafts | set up and drafted; reference page ranges, CVRPLIB URL and M1 layout checked with Antigravity |

### Example prompts

Prompts were written in Turkish; translated here.

1. "What has been done in this project and what is left? Write me a comprehensive first-look report." (planning; produced
   the state of every role and the step plan for role C)
2. "We will build part C together, step by step." (each step afterwards: theory, plots, experiment scripts, report)
3. "Meanwhile, let's also build the report on the side." (the chapter skeleton and the PDF build)

### How the output was verified

- Every number in Section 2 is printed by `experiments/theory_facts.py` and matches the earlier measurements of role A
  (300 / 0 / 132 / 74 splittable tours).
- Experiment scripts: every recorded solution passes `check()` with a cost recomputed from scratch; tests cover the
  gate (invalid solutions raise), the seed rules, resuming, and costs below a known optimum (raise).
- Plots: unit tests for the crossing statistics (they equal the Bosphorus penalty paid / $P$) and for the median band;
  every figure type was rendered and looked at.
- Full test suite (`.venv/bin/pytest`).
