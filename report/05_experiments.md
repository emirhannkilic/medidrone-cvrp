# Experiments

<!-- Budget: about 3.5 pages. Every number comes from results/*.csv through experiments/make_figures.py. -->

## Instances

Table \ref{tbl:instances} lists the instances. The four benchmarks come from CVRPLIB Set A; A-n45-k6 is the tightest,
its demands fill 98.8\ % of the fleet capacity, which is why packing the customers into $K$ routes is the hard part
there (Section 2). The tiny instances have 7–9 customers, few enough for the exact solver.

```{.include}
tables/instances.md
```

The team instance is generated from the seed $s$, the sum of the last four digits of the team members' student IDs:
$s =$ [three four-digit numbers]{.private key=seed_digits} $= 11019$ (the digits come from a file that is not in the
repository). Following the assignment, its
100 customers lie in a $1000 \times 1000$ square around a depot at $(500, 500)$, in 4–6 clusters plus about 20\ %
uniformly placed customers; demands are uniform integers in $[1, 30]$, $Q = 100$ and $K = \lceil \sum_i q_i / Q
\rceil + 1 = 18$. 59 customers are on the European side ($x < 500$), 41 on the Asian side; the depot is on the Asian
side, so every route that serves a European clinic crosses the strait at least twice (Figure \ref{fig:routes}).

## Protocol

Each metaheuristic runs once for every seed 1–10 on every instance, with the same wall-clock budget for GA and TS:
30 s for $n \le 50$ and 60 s otherwise. Clarke–Wright is deterministic and runs once. Parameter studies used only the
seeds 1000 and above, so no final seed was seen while tuning. All final runs were made on one machine (named in the
caption of Table \ref{tbl:summary}), with at most one run per performance core at a time and the GA and TS runs
interleaved, so both algorithms see the same machine load. Everything is pure Python 3.12, without compiled kernels
or solver libraries. Before a result is recorded, the independent checker of Section 3 verifies the solution and
recomputes its cost from scratch; a run that ends without a solution with at most $K$ routes is recorded as
infeasible. Both metaheuristics use their default parameters (Section 3). `experiments/run_main.py` and
`experiments/run_tiny.py` reproduce the runs, and `experiments/make_figures.py` every table and figure.

## Results on the benchmarks and the team instance

Table \ref{tbl:summary} gives the results and Table \ref{tbl:wilcoxon} compares GA and TS seed by seed.
**TODO** (after the final run): which method wins where and by how much, the distance to the best-known values, what
the metaheuristics add to Clarke–Wright, and the GA's small gain over Clarke–Wright on A-n60-k9 and A-n80-k10.

```{.include}
tables/summary.md
tables/wilcoxon.md
```

## Tiny instances

**TODO** (after the final run): Table \ref{tbl:tiny}. In the preview both metaheuristics reached the optimum in every
run, so on these instances they differ only in the time they need; Clarke–Wright misses the optimum by 1.5–4.6\ %.

```{.include}
tables/tiny.md
```

## Convergence

**TODO** (after the final run): Figure \ref{fig:convergence}, how fast each method improves and how much the seeds
differ.

![Best cost with at most $K$ routes over time on A-n60-k9 (log time axis): median over the seeds and the band from the
best to the worst seed; dashed: best-known value.](figures/convergence_A-n60-k9.pdf){#fig:convergence width=75%}

## Routes on the team instance

**TODO** (after the final run): Figure \ref{fig:routes} and Table \ref{tbl:routes}, how many routes cross the
Bosphorus and why the crossings cannot be avoided.

![Best Tabu Search solution on the team instance, one colour per route; the dashed line is the
Bosphorus.](figures/routes_ts.pdf){#fig:routes width=62%}

```{.include}
tables/routes.md
```

## Parameter sensitivity

**Genetic algorithm.** Starting from the default ($M = 50$, $p_c = 0.9$, $p_m = 0.2$, $P$ equal to the average
Clarke–Wright route cost), one parameter at a time was changed and run on A-n32-k5 and A-n45-k6 with the tuning seeds
1000–1004, 20 s per run (Figure \ref{fig:sensitivity-ga}). On A-n32-k5 the setting hardly matters: every configuration reaches 827
(gap 5.5\ %) with at least one seed and none goes lower, a plateau we return to in Section 6. On A-n45-k6 the
population size has the clearest effect, because in a fixed time a larger population means fewer generations:
$M = 200$ completes 61 generations and ends at 4.8\ % on average, against 3.8\ % for $M = 50$ (363 generations) and
3.6\ % for $M = 20$ (845). A high mutation rate also hurts ($p_m = 0.8$: 4.4\ %), and a smaller penalty helps a little
($P \times 0.25$: 3.3\ %, best run 2.0\ %). The other changes stay within the spread between seeds.

These differences need care. The study ran six runs in parallel on a Mac with eight cores, and configurations with
the same population size completed between 179 and 394 generations on A-n45-k6 (right-hand column of the figure):
$p_m = 0.8$ and $p_c = 0.5$ got about half the generations of the default. Part of their gap may therefore come from
less computing time rather than from the parameter, and differences below about half a percentage point should not
be read as effects. The default was kept. **TODO** (role A): confirm why the default was kept rather than
$P \times 0.25$, which was slightly better on both instances.

![GA parameter study, one factor changed at a time: gap of each tuning seed (dots) and their mean (tick); dashed: mean
of the default configuration. Right-hand column: median number of generations completed in the 20 s
budget.](figures/sensitivity_ga.pdf){#fig:sensitivity-ga width=85%}

**Tabu Search.** **TODO**: tenure against gap, from B's parameter study.
