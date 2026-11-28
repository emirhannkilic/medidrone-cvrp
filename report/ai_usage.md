# Appendix B — AI tool usage statement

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

(to be added by its owner)

## Role C

(to be added by its owner)
