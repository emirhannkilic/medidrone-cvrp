# Introduction

MediDrone Istanbul flies blood samples, vaccines and urgent medication from one central laboratory to clinics on both
sides of the city. Every morning a planner must decide which drone visits which clinics and in what order. Each
clinic is served exactly once, no drone may carry more than its payload, every drone returns to the laboratory, and
the total flight distance should be as small as possible. Crossing the Bosphorus is allowed but costs extra. The
planner wants a good plan within seconds rather than a proof of optimality, together with evidence that the method
works and scales.

This is the Capacitated Vehicle Routing Problem (CVRP). It generalizes the Traveling Salesperson Problem, so we cannot
expect an exact algorithm that is fast on every instance (Section 2). We therefore compare a fast constructive
baseline with two metaheuristics, a population-based Genetic Algorithm and a trajectory-based Tabu Search, under
equal time budgets.

## Modeling the problem

| In the story | In the model |
|---|---|
| central laboratory | depot, vertex $0$ |
| clinic $i$ | customer $i \in \{1, \dots, n\}$ with an integer demand $q_i$ (units of payload) |
| drone payload | capacity $Q$, the same for every drone |
| fleet | $K$ identical vehicles; a plan uses at most $K$ routes, so a drone may stay at the lab |
| flight distance | $d(i, j)$; on our team instance the Euclidean distance plus $P = 150$ when $i$ and $j$ lie on different sides of the strait |
| daily plan | a set of routes $0 \to i_1 \to \dots \to i_\ell \to 0$ |

We make the remaining assumptions explicit. A clinic's order is never split between two drones (unsplittable
demand). One route corresponds to one drone, which flies once per plan. There are no time windows and no battery range
limit other than what the distance objective rewards. Distances are symmetric. The objective is the classical CVRP
objective, the total distance; the number of drones used and the latest return time are not optimized.

## What we did

- **Theory (Section 2).** CVRP is in NP and NP-hard through Hamiltonian Cycle $\to$ TSP $\to$ CVRP. Already
  deciding whether any feasible plan exists is NP-complete (Bin Packing), and the Bosphorus surcharge keeps the
  distance metric.
- **Algorithms (Section 3).** Clarke–Wright savings as the baseline. A Genetic Algorithm on giant tours that are
  decoded by an exact Split dynamic program, which may use up to $K+2$ routes and pays a penalty per extra route. A
  Tabu Search on routes with four move types, $O(1)$ move evaluation, a tabu list of arcs and an adaptive penalty for
  overloaded routes.
- **Complexity of our own code (Section 4).** The cost of one GA generation and one TS iteration, derived and then
  measured on a log–log scale.
- **Experiments (Section 5).** Four CVRPLIB Set A benchmarks with 31–79 customers, our team instance with 100
  customers, and three tiny instances whose optimum we computed exactly; 10 seeds per algorithm and instance, the same
  wall-clock budget for both metaheuristics.
- **Discussion (Section 6).** Which method wins where and why, the effect of the Bosphorus surcharge, parameter
  sensitivity, and theory versus practice.

**TODO** (after the final run): two or three sentences with the main findings.

The code is our own Python 3.12 + NumPy implementation; no routing or metaheuristic library is used. Instance
parsing and generation, solution evaluation, the three algorithms and the experiment scripts live in separate modules.
An independent checker validates every reported solution: every customer is visited exactly once, no route exceeds
the capacity, at most $K$ routes are used, and the cost is recomputed from scratch. The repository README lists the
command that reproduces every table and figure.
