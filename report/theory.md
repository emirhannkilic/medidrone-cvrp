# Problem definition and complexity (Task 1)

Draft of the report's complexity chapter (role C). Every number quoted here is reproducible from the repository
(see "Reproducing the numbers" at the end).

## 1.0 Problem definition

An instance is a complete undirected graph $G = (V, E)$ with $V = \{0, 1, \dots, n\}$, where vertex 0 is the depot
(the central lab) and $1, \dots, n$ are the customers (clinics); a distance $d : E \to \mathbb{R}_{\ge 0}$ that satisfies
the triangle inequality; a demand $q_i \in \mathbb{Z}^+$ for every customer with $q_i \le Q$; a vehicle capacity
$Q \in \mathbb{Z}^+$; and a fleet of $K$ identical vehicles.

A **route** is a sequence of distinct customers $r = (r_1, \dots, r_\ell)$, flown as $0 \to r_1 \to \dots \to r_\ell \to 0$.
Its load is $q(r) = \sum_{t} q_{r_t}$ and its cost is
$c(r) = d(0, r_1) + \sum_{t=1}^{\ell-1} d(r_t, r_{t+1}) + d(r_\ell, 0)$.
A **feasible solution** is a set of at most $K$ non-empty routes such that every customer lies on exactly one route,
exactly once, and $q(r) \le Q$ for every route. Its cost is $c(S) = \sum_{r \in S} c(r)$.

- **Optimization version (CVRP).** Find a feasible solution of minimum cost.
- **Decision version (CVRP-D).** Given $(G, d, q, Q, K)$ and a bound $B$, is there a feasible solution with $c(S) \le B$?

The two versions are polynomially equivalent for our purposes: an algorithm for the optimization version answers the
decision version by comparing the optimum with $B$. So hardness of CVRP-D carries over to CVRP.

## 1.1 CVRP-D is in NP

**Certificate.** A list of at most $\min(K, n)$ non-empty routes, each a list of customer ids. Together the routes hold
exactly $n$ ids, so the certificate has $O(n)$ numbers of $O(\log n)$ bits each, polynomial in the input size (the
input alone contains $\Theta(n^2)$ distances).

**Verifier.** Given the instance and a certificate $S$:

1. Every id is in $1..n$ and every customer appears exactly once: one pass with a boolean array of size $n$, $O(n)$.
2. The number of routes is at most $K$: $O(1)$ after reading the certificate.
3. Every route load is at most $Q$: one addition per customer, $O(n)$ in total.
4. The cost is at most $B$: a route with $\ell$ customers has $\ell + 1$ edges, so the solution has
   $n + |S| \le 2n$ edges, each an $O(1)$ lookup in the distance matrix; $O(n)$.

The verifier runs in $O(n)$ arithmetic operations, polynomial in the input size (each operation is on numbers from the
input, so it is also polynomial in their bit length). It accepts exactly when $S$ is a feasible solution of cost at
most $B$. If the instance is a YES instance, such an $S$ exists and is accepted; if some certificate is accepted, that
certificate is itself a feasible solution of cost at most $B$, so the instance is a YES instance. Hence CVRP-D $\in$ NP.

Our implementation of this verifier is `check()` + `cost()` in `src/medidrone/solution.py`. Every solution we report is
passed through it (steps 1–3), and its cost is recomputed from scratch (step 4).

## 1.2 NP-hardness by a chain of reductions

We show HAMILTONIAN CYCLE $\le_p$ TSP-D $\le_p$ CVRP-D. Both reductions produce **metric** instances. This matters
because our problem definition requires $d$ to satisfy the triangle inequality, so we prove that CVRP-D stays NP-hard
even when restricted to metric distances.

### Step A: HAMILTONIAN CYCLE $\le_p$ TSP-D

*HC:* given an undirected graph $H = (V_H, E_H)$ with $m = |V_H| \ge 3$, does $H$ have a cycle that visits every vertex
exactly once? *TSP-D:* given a complete graph with edge weights $w$ and a bound $B$, is there a tour (Hamiltonian cycle
of the complete graph) of total weight at most $B$?

**Construction.** Take the complete graph on $V_H$ with
$w(u, v) = 1$ if $\{u, v\} \in E_H$ and $w(u, v) = 2$ otherwise, and set $B = m$.
(Graphs with $m < 3$ have no Hamiltonian cycle; map them to a fixed NO instance.)

**Polynomial.** There are $m(m-1)/2$ weights, each computed in $O(1)$ with an adjacency matrix: $O(m^2)$ time.

**Metric.** All weights lie in $\{1, 2\}$, so $w(u, v) \le 2 \le w(u, x) + w(x, v)$ for every $x$.

**YES $\Rightarrow$ YES.** A Hamiltonian cycle of $H$ is a tour of the complete graph that uses only edges of $E_H$.
Each has weight 1, so the tour has weight $m = B$.

**YES $\Leftarrow$ YES.** A tour has exactly $m$ edges, each of weight at least 1, so its weight is at least $m$. A tour
of weight at most $B = m$ therefore has weight exactly $m$, so every edge has weight 1, i.e. lies in $E_H$. The tour is
then a Hamiltonian cycle of $H$.

### Step B: TSP-D $\le_p$ CVRP-D

The idea (the hint in the assignment): choose demands, $Q$ and $K$ so that capacity never binds and only one vehicle
exists. Then a CVRP solution is a single closed tour through all vertices, i.e. a TSP tour.

**Construction.** Given a metric TSP-D instance on cities $c_0, \dots, c_{m-1}$ ($m \ge 3$) with weights $w$ and bound
$B$, let the depot be $0 := c_0$ and the customers be $i := c_i$ for $i = 1, \dots, n$ with $n = m - 1$. Set
$d(i, j) = w(c_i, c_j)$, $q_i = 1$ for every customer, $Q = n$, $K = 1$, and keep the same bound $B$.

**Polynomial.** Copying $O(m^2)$ weights and writing $O(m)$ demands: $O(m^2)$ time.

**Valid instance.** $d$ is metric because $w$ is, and $q_i = 1 \le n = Q$.

**YES $\Rightarrow$ YES.** Take a tour of weight at most $B$ and rotate it to start at $c_0$:
$c_0, c_{\pi(1)}, \dots, c_{\pi(n)}, c_0$. The single route $(\pi(1), \dots, \pi(n))$ visits every customer exactly
once, has load $n \le Q$, uses $1 \le K$ vehicles, and its cost equals the tour weight, at most $B$.

**YES $\Leftarrow$ YES.** A feasible solution has at most $K = 1$ route and visits every customer ($n \ge 1$). So it is
exactly one route $0, \pi(1), \dots, \pi(n), 0$, a closed tour that visits every city exactly once. Its weight is the
solution cost, at most $B$.

### Composing the two reductions

Let $f$ reduce $L_1$ to $L_2$ in time $p(|x|)$ and $g$ reduce $L_2$ to $L_3$ in time $r(|y|)$, with $p, r$ polynomials.
Then $x \in L_1 \iff f(x) \in L_2 \iff g(f(x)) \in L_3$, so $g \circ f$ is a correct reduction. A machine that runs for
$p(|x|)$ steps writes at most $p(|x|)$ symbols, so $|f(x)| \le p(|x|)$. Computing $g(f(x))$ therefore takes at most
$p(|x|) + r(p(|x|))$ steps. Sums and compositions of polynomials are polynomials, so $g \circ f$ runs in polynomial time.

HC is NP-complete (Karp, 1972), so HC $\le_p$ CVRP-D makes CVRP-D NP-hard, and with Section 1.1 it is NP-complete.
This is how hardness "travels" along the chain: a polynomial algorithm for CVRP-D, run on $g(f(x))$, would decide HC in
polynomial time, which is impossible unless P = NP. The direction matters. We reduce the known hard problem *to* CVRP,
never the other way round.

## 1.3 The hidden second NP-hard problem: feasibility alone

Ignore distances and ask only: *can all customers be served by at most $K$ vehicles of capacity $Q$?* Call this
CVRP-FEAS. A solution of CVRP-FEAS is a partition of the customers into at most $K$ groups with load at most $Q$ each.
Any such partition becomes a feasible CVRP solution by visiting each group in any order, so CVRP-FEAS is exactly the
question "does the CVRP instance have any feasible solution?".

**In NP.** Certificate: the group of every customer. Check the loads in $O(n)$.

**BIN PACKING $\le_p$ CVRP-FEAS.** *BIN PACKING:* given item sizes $s_1, \dots, s_n \in \mathbb{Z}^+$, a bin capacity
$C$ and a number of bins $k$, can the items be packed into $k$ bins? It is NP-complete (Garey & Johnson, 1979,
problem SR1). Map it to $q_i = s_i$, $Q = C$, $K = k$ (any locations, e.g. all distances 1). If some $s_i > C$, the
answer is NO, and we map the input to a fixed NO instance (our problem definition requires $q_i \le Q$). The map takes
$O(n)$ time. A packing into $k$ bins is exactly a partition into at most $k$ non-empty groups of load at most $C$ (empty
bins are unused vehicles), so the answers coincide. Hence CVRP-FEAS is NP-complete.
(The special case $K = 2$, $Q = \frac12 \sum_i q_i$ is exactly PARTITION, which gives the same conclusion.)

**What this means for our metaheuristics.** Unless P = NP, no polynomial procedure can guarantee even a *feasible*
starting solution on every instance, let alone a good one. A method that only ever moves between feasible solutions may
face a feasible region that is tiny or disconnected, and a repair operator cannot be guaranteed to succeed. We see this
on real data. On A-n45-k6 the demands fill 593 of the $K \cdot Q = 600$ units of capacity (1.2 % slack). Of 300 random
giant tours, **none** can be cut into 6 capacity-feasible routes (A-n32-k5: 300/300, A-n60-k9: 132/300, A-n80-k10:
74/300), and Clarke–Wright itself ends with 7 routes. This is why both of our metaheuristics search *through* infeasible
space with a penalty: the GA decodes with a Split that allows up to $K+2$ routes and charges $P$ per extra route, and
Tabu Search allows overloaded routes at a cost of $\lambda \cdot \text{overload}$ with adaptive $\lambda$. Only
$K$-feasible solutions that pass `check()` are ever reported. If a run finds none, it reports none.

## 1.4 The Bosphorus penalty keeps the distance metric

Each point $i$ has a side $s(i) \in \{\text{Europe}, \text{Asia}\}$ ($x < 500$ is Europe, $x \ge 500$ is Asia, so the
depot at $(500, 500)$ is on the Asian side). With $e$ the Euclidean distance and $P = 150$ the team instance uses
$$d'(i, j) = e(i, j) + P \cdot \chi(i, j), \qquad \chi(i, j) = [\, s(i) \ne s(j) \,].$$

**Claim.** For every $P \ge 0$, $d'$ satisfies the triangle inequality $d'(i, j) \le d'(i, k) + d'(k, j)$. It is also
symmetric with $d'(i, i) = 0$, as both $e$ and $\chi$ are.

**Lemma.** $\chi(i, j) \le \chi(i, k) + \chi(k, j)$ for all $i, j, k$.
*Proof.* If $\chi(i, j) = 0$ the right-hand side is $\ge 0$. If $\chi(i, j) = 1$, then $s(i) \ne s(j)$. The point $k$
has one side, so it differs from at least one of $s(i), s(j)$, and the right-hand side is $\ge 1$. $\square$

*Proof of the claim.* $e$ satisfies the triangle inequality and so does $\chi$ (lemma). Multiplying the lemma by
$P \ge 0$ and adding it to $e(i, j) \le e(i, k) + e(k, j)$ gives
$d'(i, j) \le d'(i, k) + d'(k, j)$. $\square$

In words: if $i$ and $j$ are on different sides, any detour through $k$ also crosses the strait at least once, so it
pays $P$ at least once as well. If they are on the same side, the left-hand side has no penalty and the Euclidean
triangle inequality suffices. The argument never uses that there are only two sides, so it holds for any partition of
the plane into regions.

**$P \ge 0$ is necessary.** Take $i = (499, 0)$ and $j = (499, 1000)$ in Europe and $k = (501, 500)$ in Asia. Then
$e(i, k) + e(k, j) = 2\sqrt{4 + 500^2} \approx 1000.008$ while $e(i, j) = 1000$. The inequality requires
$1000 \le 1000.008 + 2P$, which fails for every $P < -0.004$. So the definition is correct exactly because the
penalty is non-negative.

**Check on our data.** On the team instance (float distances, no rounding) we tested all $101^3$ ordered triples:
there are no violations. The instance has 59 customers in Europe and 41 in Asia, so every European customer pays $P$
on both depot legs of its route.

**A note on the benchmarks.** CVRPLIB distances are rounded to the nearest integer ($\operatorname{nint}$), and rounding
can break the triangle inequality, but only by 1. Since $|\operatorname{nint}(x) - x| \le \frac12$,
$\operatorname{nint}(a) + \operatorname{nint}(b) \ge a + b - 1 \ge c - 1 \ge \operatorname{nint}(c) - \frac32$, and
the left-hand side is an integer, so $\operatorname{nint}(a) + \operatorname{nint}(b) \ge \operatorname{nint}(c) - 1$.
Example: collinear points at 0, 1.4 and 2.8 give $1 + 1 < 3$. We measured this on the benchmark matrices. The
inequality fails for 66 / 152 / 430 / 1194 ordered triples on A-n32 / A-n45 / A-n60 / A-n80, always by exactly 1.
Our algorithms do not rely on the metric property. The Split DP, the Tabu Search deltas and the exact solver work for
any distance matrix. The only visible effect is in Clarke–Wright, where a saving $d(0,i) + d(0,j) - d(i,j)$ can become
negative (4 pairs on A-n45-k6). Our implementation never merges on a negative saving. We keep the rounded distances
anyway, because the best-known values are defined on them (decision D5).

## Bonus: approximation algorithms for CVRP

The classic guarantee comes from **iterated tour partitioning** (ITP; Haimovich & Rinnooy Kan, 1985). Compute a TSP
tour through the depot and all customers, cut it into consecutive segments whose demand fits in $Q$, and connect both
ends of every segment to the depot. Two lower bounds make the analysis work, and both need the triangle inequality:
$\text{OPT} \ge \text{TSP}^*$ (concatenate the optimal routes at the depot and shortcut repeated visits), and the radial
bound $\text{OPT} \ge \frac{2}{Q} \sum_i q_i\, d(0, i)$ (a route with load at most $Q$ must reach its farthest
customer and come back). If the tour is an $\alpha$-approximation, ITP is a $\big(1 + (1 - \frac1Q)\alpha\big)$-
approximation for unit or splittable demands (Haimovich & Rinnooy Kan, 1985; Altinkemer & Gavish, 1990). With unsplittable
demands, as in our problem where each clinic is served by one drone, a variant gives about $\alpha + 2 - \frac{2\alpha}{Q}$
(Altinkemer & Gavish, 1987). With Christofides' $\alpha = \frac32$ this is roughly 2.5 and 3.5 times the optimum. The
TSP ratio carries over linearly: the better the tour, the better the routes. The ITP bound itself is not optimal.
Blauth, Traub & Vygen (2023) improved the unit-demand case to $\alpha + 1 - \varepsilon$ with $\varepsilon > 1/3000$
for $\alpha = 3/2$. These guarantees are worst-case factors of 2.5 to 3.5. The metaheuristics in this project have no
guarantee at all, yet they are within a few percent of the best-known solutions on the benchmarks (Chapter 7). This
contrast is the subject of the theory-vs-practice discussion.

## Team seed

The seed is the sum of the last four digits of the team members' student IDs:
`s = (last four digits, member 1) + (member 2) + (member 3) = 11019`.
The individual numbers appear only in the submitted PDF, not in the repository.

## References

- Altinkemer, K. & Gavish, B. (1987). Heuristics for unequal weight delivery problems with a fixed error guarantee. *Operations Research Letters* 6(4).
- Altinkemer, K. & Gavish, B. (1990). Heuristics for delivery problems with constant error guarantees. *Transportation Science* 24(4).
- Blauth, J., Traub, V. & Vygen, J. (2023). Improving the approximation ratio for capacitated vehicle routing. *Mathematical Programming* 197, 451–497.
- Garey, M. R. & Johnson, D. S. (1979). *Computers and Intractability.* W. H. Freeman.
- Haimovich, M. & Rinnooy Kan, A. H. G. (1985). Bounds and heuristics for capacitated routing problems. *Mathematics of Operations Research* 10(4).
- Karp, R. M. (1972). Reducibility among combinatorial problems. In *Complexity of Computer Computations*, Plenum.

## Reproducing the numbers

- Capacity slack, random tours splittable into $\le K$ routes, Clarke–Wright route counts, triangle-inequality
  violations and negative savings: `PYTHONPATH=src .venv/bin/python experiments/theory_facts.py` (about 10 s).
