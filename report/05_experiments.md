# Experiments

<!-- Budget: about 3.5 pages. Every number comes from results/*.csv through experiments/make_figures.py. -->

## Instances

**TODO**: the four CVRPLIB Set A benchmarks (n, Q, K, best-known value, capacity slack), the team instance and the
tiny instances.

The team instance is generated from the seed $s = 11019$, the sum of the last four digits of the team members' student
IDs: **TODO** write the three numbers here (final PDF only, never in the repository). Following the assignment, its
100 customers lie in a $1000 \times 1000$ square around a depot at $(500, 500)$, in 4–6 clusters plus about 20 %
uniformly placed customers; demands are uniform integers in $[1, 30]$, $Q = 100$ and $K = \lceil \sum_i q_i / Q
\rceil + 1 = 18$. 59 customers are on the European side ($x < 500$), 41 on the Asian side; the depot is on the Asian
side, so every route that serves a European clinic crosses the strait at least twice.

## Protocol

**TODO**: 10 seeds (1–10) per instance and algorithm, tuning seeds 1000+ kept apart; 30 s for $n \le 50$, 60 s
otherwise, the same for GA and TS; one run per performance core; hardware; the parameters used.

## Results on the benchmarks and the team instance

**TODO**: table of best / mean / std / time / gap per instance and algorithm; Clarke–Wright row.

## Tiny instances

**TODO**: runs out of 10 that reach the exact optimum, and the median time to reach it.

## Convergence

**TODO**: GA vs TS on a medium instance (median and best–worst band over the seeds).

## Routes on the team instance

**TODO**: route map with the Bosphorus line; number of routes that cross and of routes that serve both sides.

## Parameter sensitivity

**TODO**: at least one parameter study with a plot (GA: population size / mutation rate from `results/ga_tuning.csv`;
TS: tenure from B's study).
