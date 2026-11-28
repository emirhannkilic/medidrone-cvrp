# Pseudocode, proofs and complexity for Clarke–Wright, Split and the GA (role A)

Handoff to C for the report (Sections "Methodology" and "Complexity analysis"). Every block below matches the code
(function names in brackets). If the code changes, change this file.

Notation: `n` customers `1..n`, depot `0`, `d` the distance matrix, `q_i >= 1` integer demands, capacity `Q`, fleet `K`.
`L` = the largest number of customers a capacity-feasible route can hold. Since demands are positive integers,
`L <= min(n, Q)` (and `L ≈ n/K` when the capacity is tight).

---

## 1. Clarke–Wright savings  [`clarke_wright.py: clarke_wright`]

```
CLARKE-WRIGHT(inst):
    for each customer i: route[i] ← [i];  load[i] ← q_i;  where[i] ← i
    S ← all pairs (i, j), i < j, with saving s(i,j) = d(0,i) + d(0,j) − d(i,j)
    sort S by s decreasing (ties by (i, j))
    for (s, i, j) in S:
        if s < 0: stop                                   # only possible with rounded distances
        a ← where[i];  b ← where[j]
        if a = b  or  load[a] + load[b] > Q:  continue
        if i is not an end of route[a]  or  j is not an end of route[b]:  continue
        orient route[a] so that it ends with i, route[b] so that it starts with j
        route[a] ← route[a] ++ route[b];  relabel where[c] ← a for c in route[b]
        load[a] ← load[a] + load[b];  delete route[b]
    return the remaining routes
```

Complexity: building all pairs is `O(n²)`; sorting `n(n−1)/2` numbers is `O(n² log n)`. The loop visits `O(n²)` pairs,
each in `O(1)` except a successful merge, which costs `O(|route[b]|) = O(n)` (reverse, append, relabel). There are at
most `n − 1` merges (each reduces the route count by one), so merges cost `O(n²)` in total.
**Total `O(n² log n)`, space `O(n²)`.** The result may use more than `K` routes (A-n45-k6: 7 routes, K = 6),
because capacity can block the last merges (a bin-packing effect).

---

## 2. Split  [`split.py`]

Input: a giant tour `T[1..n]` (a permutation of the customers). Output: the cheapest way to cut it into
consecutive, capacity-feasible routes.

**DAG.** Nodes `0..n` (positions in the tour). For `i < j` there is an arc `(i, j)` iff the route
`T[i+1], ..., T[j]` is feasible, i.e. `q(T[i+1]) + ... + q(T[j]) <= Q`. Its cost is

```
c(i, j) = d(0, T[i+1]) + Σ_{t=i+1}^{j−1} d(T[t], T[t+1]) + d(T[j], 0)
        = d(0, T[i+1]) + cum[j] − cum[i+1] + d(T[j], 0),     cum[j] = Σ_{t=1}^{j−1} d(T[t], T[t+1])
```

With the prefix sums `cum` (computed once in `O(n)`), each arc cost is `O(1)`.

**Correctness.** A path `0 = i_0 < i_1 < ... < i_m = n` in this DAG is exactly a cut of the tour into the routes
`T[i_{t−1}+1 .. i_t]`, all feasible, and its length is the total distance. So the shortest `0 → n` path is the best
split of this tour. All arcs go from a smaller to a larger node, so `0, 1, ..., n` is a topological order and the
shortest path satisfies the recurrence below (optimal substructure: a prefix of a shortest path is a shortest path).

**Recurrence, any number of routes** [`_dp_unlimited`, used by `split(max_routes=None)`]:

```
V[0] = 0
V[j] = min over i < j with load(i+1..j) <= Q of  V[i] + c(i, j)          j = 1..n
```

```
SPLIT(T):
    V[0] ← 0;  V[1..n] ← ∞
    for j in 1..n:
        load ← 0
        for i from j−1 down to 0:                 # grow the last route to the left
            load ← load + q(T[i+1])
            if load > Q: break
            if V[i] + c(i, j) < V[j]:  V[j] ← V[i] + c(i, j);  pred[j] ← i
    return V[n]; routes by following pred from n
```

**Complexity.** For each `j` the inner loop stops as soon as the load exceeds `Q`; since every demand is at least
1, a feasible route holds at most `L` customers, so the loop runs at most `L + 1` times, each in `O(1)`.
Total `O(n · L)`. In the worst case `L = n` (very small demands) this is `O(n²)`, which is the general bound; when
each route holds at most `L` customers it is `O(n·L)`. Backtracking is `O(n)`. Space `O(n)`.
Measured on A-n80-k10 (random tour): 0.3 ms.

**Layered version, at most `R` routes** [`_dp`, used by `split(max_routes=R)`]:

```
V[0][0] = 0
V[k][j] = min over i with load(i+1..j) <= Q of  V[k−1][i] + c(i, j)          k = 1..R, j = k..n
answer = min over k <= R of V[k][n]
```

Same inner loop, one extra dimension: `O(R · n · L)` time, `O(R · n)` space (the table is needed for backtracking).

**Penalized version used as the GA fitness** [`split_penalized`, `split_both`]: run the layered DP with
`R = K + 2` and choose

```
k* = argmin over k <= K+2 of  V[k][n] + P · max(0, k − K)           fitness = V[k*][n] + P · max(0, k* − K)
```

Complexity `O((K+2) · n · L)`. Reason for `K+2` layers: on A-n45-k6 (total demand 593, `K·Q = 600`) none of 300 random
tours could be cut into `<= K` routes, so a hard limit gives an infinite fitness to everybody.
`split_both` also returns the cheapest cut with `<= K` routes, `argmin_{k<=K} V[k][n]`: the penalized winner can use
`K+1` routes even though a cheaper-to-report `K`-route cut exists, so the GA takes its incumbent from that second answer.

---

## 3. Genetic algorithm  [`ga.py: run_ga`]

Chromosome: a permutation of the customers (giant tour). Fitness: the penalized Split fitness (lower is better).

```
RUN-GA(inst, seed, time_limit, pop_size, p_c, p_m, P):
    cw ← CLARKE-WRIGHT(inst);  if P not given: P ← cost(cw) / |cw|
    incumbent ← none
    EVALUATE(tour):
        (fit, cost, routes, feasible) ← SPLIT-BOTH(tour, P)        # feasible = best cut with <= K routes, or none
        if feasible exists and cost(feasible) < cost(incumbent):  incumbent ← feasible
        return (fit, tour)
    pop ← [flatten(cw)] ++ (pop_size − 1) random permutations;  remove duplicate tours;  evaluate all
    while time remains:
        offspring ← []
        repeat pop_size times:
            p1 ← TOURNAMENT(pop);  p2 ← TOURNAMENT(pop)               # 2 random individuals, the lower fitness wins
            child ← OX(p1, p2) with probability p_c, else a copy of p1
            with probability p_m: child ← MUTATE(child)
            if child is already in the population or in offspring:
                child ← MUTATE(child);  if it is still a duplicate: skip
            offspring.append(EVALUATE(child))
        pop ← the pop_size fittest of (pop ∪ offspring)                 # (μ + λ), elitist
    return incumbent
```

**OX (order crossover).** Pick cut points `a < b`; the child keeps `p1[a..b)` in place; the other positions
(starting after `b`, wrapping around) are filled with the remaining customers in the order they appear in `p2`
(starting after `b`). The child is always a permutation.

**MUTATE.** One of three moves chosen uniformly: swap two positions, reverse the segment between two positions
(inversion), or remove a customer and re-insert it at another position (insertion).

**Complexity of one generation.** At most `pop_size = M` children. Per child: tournaments `O(1)`, OX and mutation
`O(n)`, duplicate test (hashing the tuple) `O(n)`, and the evaluation: validity check `O(n log n)`, prefix sums `O(n)`,
penalized Split `O((K+2) · n · L)`, backtracking `O(n)`. Selecting the `M` fittest of `2M` individuals costs
`O(M log M)`, and rebuilding the duplicate set `O(M · n)`. The Split dominates:

```
T_generation = O( M · (K+2) · n · L )
```

Worst case `L = n` gives `O(M · K · n²)`. When the capacity is tight, `L ≈ n/K`, so a generation costs about
`O(M · n²)` (the factor `K` of the layers cancels the `1/K` of the route length). Measured: about 35 generations per second with `M = 50` on A-n32-k5
(pure Python); the number of generations in a fixed time budget depends on the machine, which is why the CSV records `iters`.

---

## 4. Measured facts for the discussion (reproducible)

- A-n32-k5, seed 3, `M = 50`: the number of distinct decoded plans (route sets up to route order and direction) among
  the 50 individuals is 50 at generation 5, 18 at generation 50, 4 at generation 100 and 1 from generation 200 on.
  All survivors use 5 routes. The best cost stays at 827 (gap 5.48 % to the optimum 784).
- Changing population size (25–200), mutation rate (0.2–0.6) and `P` (30, auto, 500) did not move the plateau.
  Removing duplicate decoded plans from the survivors and refilling with random immigrants did not help either
  (6 paired seeds, 30 s; worse on A-n45-k6).
- With the plain GA (no local search) the plateau is the observed result of this implementation and budget.
  The effect of local search on offspring (memetic GA, bonus) was not tested.
- One-factor-at-a-time parameter study (`scripts/tune_ga.py`, `results/ga_tuning.csv`; tuning seeds 1000-1004, 20 s per run,
  6 runs in parallel on 8 logical cores, so generation counts are lower than for a run alone). Mean gap to the best known value,
  default (pop 50, p_mut 0.2, p_cx 0.9, P = average CW route cost): A-n32-k5 5.54 %, A-n45-k6 3.77 %.
  On A-n32-k5 every setting ends between 5.48 % and 5.89 % and the best cost is 827 for all of them.
  On A-n45-k6 only extreme settings hurt: population 200 (4.81 %, only 64 generations in 20 s) and mutation rate 0.8 (4.41 %).
  P at a quarter of the default gave the lowest mean (3.28 %) but with a standard deviation of 0.64 over 5 seeds, which does not
  separate it from the default. The default is kept for the final runs.
