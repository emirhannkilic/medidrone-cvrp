"""Split: optimal cut of a giant tour into capacity-feasible routes (shortest path in a DAG).

DAG: nodes 0..n (positions in the tour); arc (i, j), i < j, = one route serving tour[i+1..j],
present iff its load <= Q; cost(i, j) = d(0,T[i+1]) + sum of consecutive legs + d(T[j],0).
cost(i, j) is O(1) via a prefix sum of consecutive legs.

Unlimited fleet:   V[j]    = min_i V[i] + cost(i, j)                    O(n*L)   (L = max customers/route)
At most R routes:  V[k][j] = min_i V[k-1][i] + cost(i, j), k = 1..R     O(R*n*L) (worst case O(R*n^2))

Two entry points:
  split(...)           max_routes=None: classic 1-D Split; max_routes=R: layered DP, None if the tour cannot be cut into <= R routes
  split_penalized(...) allows up to K+extra routes, each route beyond K costs `penalty`
                       (needed on tight instances such as A-n45-k6, where random tours are never K-splittable)
"""
import math

from .instance import Instance


def _arcs(inst: Instance, tour: list[int]):
    """Return (T, arc): T = [0, *tour] (1-indexed), arc(i, j) = cost of the route serving T[i+1..j] in O(1)."""
    n, d = inst.n, inst.dist
    if sorted(tour) != list(range(1, n + 1)):
        raise ValueError("tour must be a permutation of 1..n")
    # cum[j] = d(T1,T2) + ... + d(T_{j-1},T_j); cost(i,j) = d0[T_{i+1}] + cum[j] - cum[i+1] + d0[T_j]
    T = [0, *tour]
    cum = [0.0] * (n + 1)
    for t in range(2, n + 1):
        cum[t] = cum[t - 1] + d[T[t - 1], T[t]]

    def arc(i, j):
        return d[0, T[i + 1]] + cum[j] - cum[i + 1] + d[T[j], 0]

    return T, arc


def _dp_unlimited(inst: Instance, tour: list[int]):
    """Classic Split (Prins 2004): V[j] = best cost of serving the first j customers, any number of routes. O(n*L)."""
    n, q, Q = inst.n, inst.demand, inst.Q
    T, arc = _arcs(inst, tour)
    INF = math.inf
    V = [INF] * (n + 1)
    pred = [-1] * (n + 1)
    V[0] = 0.0
    for j in range(1, n + 1):
        load = 0
        for i in range(j - 1, -1, -1):            # route = T[i+1..j], grow it leftwards
            load += int(q[T[i + 1]])
            if load > Q:
                break
            c = V[i] + arc(i, j)
            if c < V[j]:
                V[j], pred[j] = c, i
    return V, pred


def _dp(inst: Instance, tour: list[int], R: int):
    """Fill V[k][j] (best cost of serving the first j customers with exactly k routes) and pred."""
    n, q, Q = inst.n, inst.demand, inst.Q
    T, arc = _arcs(inst, tour)
    INF = math.inf
    V = [[INF] * (n + 1) for _ in range(R + 1)]
    pred = [[-1] * (n + 1) for _ in range(R + 1)]
    V[0][0] = 0.0
    for k in range(1, R + 1):
        Vk, Vp, Pk = V[k], V[k - 1], pred[k]
        for j in range(k, n + 1):                 # k routes need at least k customers
            load = 0
            for i in range(j - 1, k - 2, -1):     # route = T[i+1..j], grow it leftwards
                load += int(q[T[i + 1]])
                if load > Q:
                    break
                if Vp[i] < INF:
                    c = Vp[i] + arc(i, j)
                    if c < Vk[j]:
                        Vk[j], Pk[j] = c, i
    return V, pred


def _routes(tour, pred, k):
    routes, j = [], len(tour)
    while j > 0:
        i = pred[k][j]
        routes.append(tour[i:j])
        j, k = i, k - 1
    routes.reverse()
    return routes


def split(inst: Instance, tour: list[int], max_routes: int | None = None):
    """Return (cost, routes) for the best split of `tour`, or None if no split fits in max_routes.

    max_routes=None -> unlimited fleet. Routes are consecutive segments of `tour`.
    """
    if max_routes is None:
        V1, pred1 = _dp_unlimited(inst, tour)
        routes, j = [], inst.n
        while j > 0:
            routes.append(tour[pred1[j]:j])
            j = pred1[j]
        routes.reverse()
        return float(V1[inst.n]), routes
    R = min(max_routes, inst.n)
    if R < 1:
        return None
    V, pred = _dp(inst, tour, R)
    k_best = min(range(1, R + 1), key=lambda k: V[k][inst.n])
    if V[k_best][inst.n] == math.inf:
        return None
    return float(V[k_best][inst.n]), _routes(tour, pred, k_best)


def split_penalized(inst: Instance, tour: list[int], penalty: float, extra: int = 2):
    """Best split into at most K+extra routes under fitness = cost + penalty * max(0, routes - K).

    Returns (fitness, cost, routes), or None if the tour cannot be cut into K+extra routes at all.
    penalty > 0 is the price of one route beyond K. fitness == cost whenever routes <= K.
    """
    n, K = inst.n, inst.K
    R = min(K + extra, n)
    V, pred = _dp(inst, tour, R)
    k_best = min(range(1, R + 1), key=lambda k: V[k][n] + penalty * max(0, k - K))
    if V[k_best][n] == math.inf:
        return None
    c = float(V[k_best][n])
    return c + penalty * max(0, k_best - K), c, _routes(tour, pred, k_best)


def split_both(inst: Instance, tour: list[int], penalty: float, extra: int = 2):
    """One DP, two answers: the penalized winner and the best split with at most K routes.

    Returns None if the tour cannot be cut into K+extra routes; otherwise
    (fitness, cost, routes, feasible) where feasible = (cost, routes) of the cheapest cut using
    <= K routes, or None if there is none. The penalized winner may use K+1 routes even though a
    cheaper-to-report K-route cut exists, so the incumbent must be taken from `feasible`.
    """
    n, K = inst.n, inst.K
    R = min(K + extra, n)
    V, pred = _dp(inst, tour, R)
    k_pen = min(range(1, R + 1), key=lambda k: V[k][n] + penalty * max(0, k - K))
    if V[k_pen][n] == math.inf:
        return None
    c = float(V[k_pen][n])
    feasible = None
    k_f = min(range(1, min(K, R) + 1), key=lambda k: V[k][n])
    if V[k_f][n] < math.inf:
        feasible = (float(V[k_f][n]), _routes(tour, pred, k_f))
    return c + penalty * max(0, k_pen - K), c, _routes(tour, pred, k_pen), feasible
