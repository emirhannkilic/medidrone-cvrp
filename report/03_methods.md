# Algorithms

<!-- Budget: about 4 pages. Sources: report/pseudocode_A.md (CW, Split, GA, by role A), src/medidrone/tabu.py and
ARCHITECTURE.md 4.4 (TS, by role B). -->

All three methods are our own implementations in Python. Published ideas we follow are cited where they are used;
Section 4 analyses the running time of the code described here.

## Representation, evaluation and the independent checker

A solution is a list of routes, each a list of customer ids; the depot is implicit at both ends. The distance matrix
is computed once, so every distance is an $O(1)$ lookup. Benchmark distances are rounded to the nearest integer as in
CVRPLIB, otherwise gaps to the best-known values would be meaningless; the team instance keeps exact Euclidean
distances plus the Bosphorus surcharge. The checker `check()` is independent of all three algorithms. It verifies that
every customer appears exactly once, that every route load is at most $Q$ and that at most $K$ routes are used, and
the experiment scripts recompute every reported cost from scratch. A run whose solution fails these tests is not
recorded; the experiment stops with an error instead.

## Clarke–Wright savings

Clarke and Wright (1964) start with one route $0 \to i \to 0$ per customer and merge routes greedily. Joining a route
that ends in $i$ with a route that starts in $j$ saves $s(i, j) = d(0, i) + d(0, j) - d(i, j)$.

```
CLARKE-WRIGHT:
    route[i] <- [i], load[i] <- q_i for every customer i
    for (i, j) in all pairs by decreasing saving s(i, j):           # ties broken by (i, j)
        if s(i, j) < 0: stop                                         # only possible with rounded distances
        a <- route of i;  b <- route of j
        if a = b or load[a] + load[b] > Q: continue
        if i is not an end of a or j is not an end of b: continue
        turn a so that it ends with i and b so that it starts with j
        a <- a ++ b;  load[a] <- load[a] + load[b];  delete b
    return the remaining routes
```

**Complexity.** There are $n(n-1)/2$ savings, and sorting them costs $O(n^2 \log n)$. The loop visits each pair once in
$O(1)$, except for a successful merge, which costs $O(n)$ to reverse, append and relabel. At most $n-1$ merges happen,
so merges cost $O(n^2)$ in total. The algorithm runs in $O(n^2 \log n)$ time and $O(n^2)$ space.

Capacity can block the last merges, so the result may need more than $K$ routes. This happens on A-n45-k6, where Clarke–Wright
ends with 7 routes for $K = 6$: the demands fill 98.8 % of the fleet capacity, and Section 2 explains why packing them
is hard in general. We do not repair the baseline. The GA receives it as one giant tour, which Split cuts anew, and the
Tabu Search starts from it and removes the extra route through its capacity penalty.

## Genetic algorithm with giant tours and Split

Following Prins (2004), a chromosome is a *giant tour*: a permutation of the customers without route delimiters. An
exact dynamic program, Split, decides where to cut it into routes.

### Split as a shortest path in a DAG

For a giant tour $T[1..n]$, the DAG has one node per position $0, \dots, n$. An arc $(i, j)$ with $i < j$ stands
for the route $T[i+1], \dots, T[j]$ and exists if and only if that route's load is at most $Q$. Its cost is
$$c(i, j) = d(0, T[i+1]) + \textstyle\sum_{t=i+1}^{j-1} d(T[t], T[t+1]) + d(T[j], 0),$$
which is $O(1)$ with prefix sums of the consecutive legs. A path $0 = i_0 < i_1 < \dots < i_r = n$ is exactly a cut
of the tour into $r$ feasible routes, and its length is their total distance. So the shortest path gives the best
cut. Since all arcs point forward, $0, 1, \dots, n$ is a topological order and
$$V[0] = 0, \qquad V[j] = \min_{i < j,\ q(T[i+1..j]) \le Q} \big( V[i] + c(i, j) \big).$$
For each $j$ the inner loop grows the last route to the left and stops as soon as the load exceeds $Q$. Every demand
is at least 1, so the loop runs at most $L + 1$ times, where $L$ is the largest number of customers in a feasible
route. This gives $O(n \cdot L)$ time, which is $O(n^2)$ in the worst case $L = n$.

**$K+2$ layers with a penalty.** The plain recurrence ignores the fleet size. Adding the number of routes $k$ to the
state, $V[k][j] = \min_i V[k-1][i] + c(i, j)$, enforces it at a cost of $O(R \cdot n \cdot L)$ for at most $R$
routes. A hard limit $R = K$ is too strict on tight instances: of 300 random giant tours of A-n45-k6, none can be cut
into 6 routes, so every individual would get an infinite fitness. We therefore allow $R = K + 2$ routes and use the
fitness $\min_{k \le K+2} V[k][n] + P \cdot \max(0, k - K)$, where $P$ is a penalty per extra route. The reported
solution must use at most $K$ routes. From the same table we also read the best cut with at most $K$ routes,
$\min_{k \le K} V[k][n]$, and keep the best of these as the incumbent. The penalized winner may use $K + 1$ routes
even when a feasible cut exists, so it is not used as the incumbent.

### Operators, replacement and parameters

```
RUN-GA(time_limit, M, p_c, p_m, P):
    cw <- CLARKE-WRIGHT;  P <- average route cost of cw unless given
    population <- the giant tour of cw + (M - 1) random permutations, duplicates removed, all evaluated by Split
    while time remains:
        repeat M times:
            p1, p2 <- two binary tournaments                          # the fitter of two random individuals
            child <- OX(p1, p2) with probability p_c, else a copy of p1
            with probability p_m: child <- MUTATE(child)              # swap, inversion or insertion
            if child is a duplicate: mutate once more; if still a duplicate, drop it
            evaluate child by Split (updates the incumbent)
        population <- the M fittest of population + children         # (mu + lambda), elitist
    return the incumbent
```

*Binary tournament* gives mild selection pressure in $O(1)$. *Order crossover* (OX) copies a slice of one parent
and fills the remaining positions in the order of the other parent. It always yields a permutation and preserves the
relative order of customers, which is the information Split uses. The three *mutations* (swapping two customers,
reversing a segment, moving one customer) change the tour at different scales. $(\mu + \lambda)$ *replacement* is
elitist by construction, so no separate elite count is needed, and *rejecting duplicate tours* slows the loss of
diversity. The parameters, $M = 50$, $p_c = 0.9$, $p_m = 0.2$ and $P$ equal to the average Clarke–Wright route cost,
were chosen by a one-factor-at-a-time study on the tuning seeds 1000–1004 (Section 5).

## Tabu Search

The Tabu Search works directly on routes. Its design follows the granular tabu search of Toth and Vigo (2003) and the
penalized infeasible search of Taburoute (Gendreau, Hertz and Laporte, 1994).

**Search space and objective.** The search keeps exactly $K$ route slots, some possibly empty, so the fleet limit holds
by construction. A start with more than $K$ routes, such as Clarke–Wright on A-n45-k6, is folded into $K$ slots by
appending the lightest route to the next lightest one. Capacity may be violated during the search, at a price:
$$f = \text{distance} + \lambda \cdot \text{overload}, \qquad \text{overload} = \textstyle\sum_r \max(0,\ \text{load}_r - Q).$$
We chose penalties over forbidding infeasible moves because a feasible-only search gets stuck on tight instances
(Section 2): it cannot pass through overloaded intermediate solutions to reach a better feasible one.

**Neighbourhood.** For each customer $i$ only its $m$ nearest customers $j$ are considered (candidate list). The move
types are: *relocate* $i$ right after or right before $j$, or into an empty slot; *swap* $i$ and $j$ between two
routes; *2-opt*, reversing the segment between $i$ and $j$ in one route; and *2-opt\** between two routes, either
exchanging the tails after $i$ and $j$ or joining $i$ to $j$ and their successors to each other. Each move changes at
most four arcs, so its distance change is $O(1)$ (the formula for relocate is in Section 4). With route loads and
prefix loads stored per route, its overload change is $O(1)$ as well.

**Tabu list, aspiration and penalty adaptation.** When a move is applied, the arcs it removed become tabu for a
tenure drawn uniformly from $[8, 16]$ iterations, and a move is tabu if it would add a tabu arc. Arcs are a finer
attribute than customers, and forbidding re-insertion of removed arcs stops the search from undoing its last steps;
the random tenure breaks the cycles a fixed tenure can enter. A tabu move is still allowed if it produces a
*feasible* solution better than the best feasible one so far (aspiration). $\lambda$ starts at the start cost divided
by the total demand, a distance per unit of load. After every window of 10 iterations it is divided by 1.5 if all
were feasible, multiplied by 1.5 if all were infeasible, and otherwise left unchanged; it stays within
$[10^{-6}, 10^{9}]$.

```
RUN-TS(time_limit, m, tenure range, lambda adaptation):
    S <- FOLD-TO-K(CLARKE-WRIGHT);  lambda <- cost(S) / total demand;  best <- S if S is feasible
    while time remains:
        among the O(n m) candidate moves, pick the one with the lowest Delta_distance + lambda * Delta_overload
            that adds no tabu arc, or that gives a feasible solution better than best (aspiration)
        if there is one: apply it;  make its removed arcs tabu for a random tenure
        if S is feasible and better than best: best <- S, its cost recomputed from scratch
        every 10 iterations: adapt lambda
    return best (the best K-feasible solution seen)
```

The incumbent's cost is always recomputed from scratch before it is stored, and the running distance is resynchronized
every 1000 iterations, so rounding errors in the deltas cannot accumulate. The parameters are $m = 10$, tenure in
$[8, 16]$, factor 1.5 and window 10; the stopping criterion is the wall-clock budget. **TODO** (role B): confirm this
description and the pseudocode against `tabu.py`, and add the TS parameter study.
