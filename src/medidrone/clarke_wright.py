"""Clarke-Wright savings (parallel version). O(n^2 log n): n(n-1)/2 savings, sorted."""
from .instance import Instance
from .solution import Solution


def clarke_wright(inst: Instance) -> Solution:
    n, d, q, Q = inst.n, inst.dist, inst.demand, inst.Q
    routes = {i: [i] for i in range(1, n + 1)}       # route id -> customers in order
    route_of = {i: i for i in routes}                # customer -> route id
    load = {i: int(q[i]) for i in routes}

    # Ties broken by (i, j) so the result is deterministic.
    savings = sorted(
        ((d[0, i] + d[0, j] - d[i, j], i, j) for i in range(1, n) for j in range(i + 1, n + 1)),
        key=lambda t: (-t[0], t[1], t[2]),
    )
    for s, i, j in savings:
        if s < 0:   # only possible with nint rounding; never worth it
            break
        ri, rj = route_of[i], route_of[j]
        if ri == rj or load[ri] + load[rj] > Q:
            continue
        a, b = routes[ri], routes[rj]
        if i not in (a[0], a[-1]) or j not in (b[0], b[-1]):   # only route endpoints can join
            continue
        if a[0] == i:        # orient so a ends with i, b starts with j (distances are symmetric)
            a.reverse()
        if b[-1] == j:
            b.reverse()
        a.extend(b)
        for c in b:
            route_of[c] = ri
        load[ri] += load.pop(rj)
        del routes[rj]
    # ponytail: may return more than K routes when capacity blocks merges; check() flags it.
    return list(routes.values())
