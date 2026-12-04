# Complexity analysis of our implementation

<!-- Budget: about 1.5 pages. Task 6. Numbers: experiments/run_scaling.py -> results/scaling.csv. -->

We first derive the cost of one GA generation and one TS iteration from the code, then measure both on instances of
growing size and compare the log–log slopes with the predictions. Notation: $n$ customers, $K$ vehicles, $Q$ the
capacity, $M$ the population size, $m$ the candidate list size of the Tabu Search, and $L$ the largest number of
consecutive customers whose demands fit into one route.

## Cost of one GA generation

A generation creates at most $M$ children. Per child, the tournaments cost $O(1)$, order crossover and mutation
$O(n)$, and the duplicate test hashes the tour in $O(n)$. The evaluation is the penalized Split with $K+2$ layers:
for every layer $k$ and every end position $j$ the inner loop extends the last route to the left until the load
exceeds $Q$, so it runs at most $L+1$ times, and each step costs $O(1)$ thanks to prefix sums of the tour legs. One
Split therefore costs $O((K+2) \cdot n \cdot L)$. Keeping the $M$ best of $2M$ individuals costs $O(M \log M)$.
The Split dominates:
$$T_{\text{GA}}(n) = O\big(M \cdot (K+2) \cdot n \cdot L\big).$$
In the worst case $L = n$ (tiny demands), which gives $O(M K n^2)$. On our instances the demands are uniform in
$[1, 30]$ and $Q = 100$, so a route holds about $Q / \bar q \approx 6.5$ customers and $L$ does not grow with $n$,
while $K = \lceil \sum_i q_i / Q \rceil + 1$ grows linearly with $n$. Hence
$$T_{\text{GA}}(n) = \Theta(M \cdot n^2) \quad \text{for fixed } M \text{ and demand distribution: predicted slope } 2.$$

## Cost of one TS iteration

The neighbourhood is granular: for each customer $i$ only its $m$ nearest customers $j$ are considered, and for each
pair at most five moves are generated (two relocate positions, then swap and both 2-opt\* variants for $j$ in another
route, or 2-opt for $j$ in the same route). That is $O(n \cdot m)$ candidate moves. Each is evaluated in $O(1)$:
it changes at most four arcs, so its distance change is a sum of at most eight matrix entries. For example, moving
customer $i$ from between $p$ and $s$ into the arc $(a, b)$ changes the distance by
$$\Delta = d(p,s) + d(a,i) + d(i,b) - d(p,i) - d(i,s) - d(a,b),$$
and the change in overload follows from the stored route loads (and prefix loads for 2-opt\*). The tabu test looks
up at most four arcs in an $(n+1) \times (n+1)$ table, also $O(1)$. Applying the chosen move refreshes the loads and
positions of at most two routes, $O(n / K) = O(1)$ on our instances. The occasional exact recomputation of the
incumbent's cost is $O(n)$ but happens only on improvements and every 1000 iterations. So
$$T_{\text{TS}}(n) = O(n \cdot m) \quad \text{for fixed } m: \text{ predicted slope } 1.$$

## What delta evaluation saves

Without deltas, every candidate move would have to build the neighbouring solution and recompute its cost from
scratch, $\Theta(n)$ per move, so one iteration would cost $\Theta(n^2 m)$ instead of $\Theta(n m)$: the saving
grows linearly with $n$. We measured both on the same neighbourhoods (Figure \ref{fig:scaling}): a move costs 1.5–2.6 µs with
its delta at every size, while a full re-evaluation costs 20 µs at $n = 25$ and 414 µs at $n = 800$ (medians over
three instances), so the delta is about 12 times faster at the smallest size and about 220 times faster at the
largest. Every sampled delta was also checked against the recomputed cost.

## Empirical validation

`experiments/run_scaling.py` builds three instances for each $n \in \{25, 50, 100, 200, 400, 800\}$ with the same
generator as the team instance (other seeds), runs everything in one process, and records the median time per GA
generation (between consecutive generations, so the set-up is excluded), per TS iteration (difference of two runs
with different iteration limits, so the set-up cancels), and per TS move with and without deltas. Table
\ref{tbl:slopes} and Figure \ref{fig:scaling} give the least-squares slopes of $\log t$ against $\log n$.

```{.include}
tables/slopes.md
```

![Time per unit against $n$ on log–log axes, median of three instances per size. The legend gives the slope fitted for
$n \ge 100$; Table \ref{tbl:slopes} also gives it over all sizes.](figures/scaling.pdf){#fig:scaling width=75%}

**TODO (Mac):** the numbers in this chapter come from a preview measurement on the development laptop (Intel
i7-7700HQ, Windows 11); replace them with the final measurement and re-check the explanations below.

All four slopes agree with the predictions once $n \ge 100$. Over all sizes the GA slope is lower (1.85), because for
small $n$ the terms that are linear in $n$ (operators, duplicate tests, the two extra Split layers) are not yet
negligible next to the quadratic Split. For the same reason the full re-evaluation has slope 0.89 over all sizes:
copying the state and applying the move cost a constant that dominates short routes. The TS iteration is slightly
steeper than linear (1.10). The number of candidate moves per iteration grows exactly linearly (about $41n$, slope
1.01), so the excess comes from the cost per move, whose delta slope is 0.13 rather than 0. A likely reason is memory:
the distance and tabu tables have $(n+1)^2$ entries and are Python lists, together about 6 MB at $n = 400$ and 25 MB
at $n = 800$, against a 6 MB last-level cache on this processor, so from $n = 400$ on an $O(1)$ lookup is more and
more often a slower memory access.
