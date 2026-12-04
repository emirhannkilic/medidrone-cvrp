# Discussion and reflection

<!-- Budget: about 2 pages. Every claim grounded in Section 5. -->

## Which algorithm is better, where, and why

**TODO**. Include the GA plateau: on A-n32-k5 every GA configuration stops at 827 (Section 5); by generation 200
the whole population decodes to one route plan (`ARCHITECTURE.md` 4.3), and the memetic variant is the candidate fix.

## The effect of the Bosphorus surcharge

The surcharge changes the structure of good solutions, not only their cost. The depot is on the Asian side, so the 59
European clinics, with total demand 1024, can only be served by routes that cross the strait, and with $Q = 100$ at
least $\lceil 1024 / 100 \rceil = 11$ routes must go there. Each of them crosses twice, so every feasible solution
pays at least 22 crossings, $22 \cdot 150 = 3300$ in surcharge, whatever the algorithm does. What an algorithm still
controls is the excess: a twelfth route into Europe, or a route that crosses more than twice, costs another $2P = 300$,
more than most detours on one side. Serving Asian clinics on the way to Europe costs nothing extra as long as the
route crosses only once in each direction. The metric of Section 2 also shows how Clarke–Wright reacts: for two
European clinics the saving $d(0,i) + d(0,j) - d(i,j)$ contains the surcharge twice, so such merges move up the
savings list and Clarke–Wright tends to join European clinics with each other. **TODO** (after the final run): compare with Table
\ref{tbl:routes}; in the preview the best TS solution met the bound exactly (11 routes, 22 crossings) and the best GA
solution used 12 and 24.

## Parameter sensitivity

Under a wall-clock budget the GA's parameters act mostly through the number of generations they leave: a larger
population or more mutation means fewer generations in the same time, and on A-n45-k6 the worst settings are exactly
the ones with the fewest (Section 5). No setting moves the GA off its plateau on A-n32-k5, so the limit is the loss
of diversity, not the parameter values; tuning cannot repair that, a local search step on the offspring or restarts
might. **TODO** (role B's study): the same reading for the tabu tenure.

## Theory versus practice

Section 2 quotes guarantees of about 2.5 to 3.5 times the optimum for tour partitioning; our metaheuristics have no
guarantee at all, yet **TODO** (after the final run: the gaps of Table \ref{tbl:summary} and the optima of Table
\ref{tbl:tiny}). The two statements answer different questions. A worst-case ratio holds for every instance,
including adversarial ones that no delivery network produces; a measured gap holds only for the instances measured,
here four benchmarks with ten seeds each, and promises nothing for the next one. Practice mostly accepts the second
kind for three reasons. Real instances are not adversarial: customers cluster and demands are moderate, so local moves
can repair the typical defects of a constructive start. A few percent of distance is real cost, so a method that is
usually within one or two percent is worth more than one that is guaranteed within 150\ %. And a missing guarantee can
be partly replaced by checking: we compare with the best-known values of CVRPLIB and with the exact optima of the tiny
instances. The theory is still useful in practice, because the lower bounds behind the guarantees certify how good a
heuristic solution is. On the team instance, which has no known optimum, the crossing bound above is such a
certificate for the surcharge part of the cost.

## Statistical test (bonus)

**TODO**: Wilcoxon signed-rank test, GA vs TS, paired by seed.

## Personal reflection

**TODO**: what surprised us most; the hardest bug and how we found it; what we would try next.
