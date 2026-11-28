"""Exact CVRP ground truth for tiny instances."""
from functools import cache
from math import inf

from .instance import Instance
from .solution import Solution


def exact_cvrp(inst: Instance) -> tuple[float, Solution] | None:
    """Return the optimum with at most K routes, or None if no packing is feasible.

    First find the cheapest depot tour for each capacity-feasible customer
    subset using Held–Karp. Then partition the customers into those subsets.
    The subset search is exponential, so this is for tiny ground-truth cases.
    """
    full = (1 << inst.n) - 1
    dist = inst.dist
    members: list[tuple[int, ...]] = [()]
    loads = [0]
    for mask in range(1, full + 1):
        first = mask & -mask
        rest = mask ^ first
        customer = first.bit_length()
        members.append((customer, *members[rest]))
        loads.append(loads[rest] + int(inst.demand[customer]))

    @cache
    def path(mask: int, last: int) -> tuple[float, tuple[int, ...]]:
        rest = mask ^ (1 << (last - 1))
        if not rest:
            return float(dist[0, last]), (last,)
        best_cost, best_path = inf, ()
        for previous in members[rest]:
            prefix_cost, prefix = path(rest, previous)
            candidate = prefix_cost + float(dist[previous, last])
            if candidate < best_cost:
                best_cost, best_path = candidate, (*prefix, last)
        return best_cost, best_path

    @cache
    def route(mask: int) -> tuple[float, tuple[int, ...]]:
        paths = (path(mask, last) for last in members[mask])
        return min((length + float(dist[visits[-1], 0]), visits) for length, visits in paths)

    @cache
    def partition(mask: int, vehicles: int) -> tuple[float, tuple[tuple[int, ...], ...]]:
        if not mask:
            return 0.0, ()
        if vehicles <= 0 or loads[mask] > vehicles * inst.Q:
            return inf, ()

        # The next route contains the first unserved customer to avoid route-order duplicates.
        first = mask & -mask
        optional = mask ^ first
        subset = optional
        best_cost, best_routes = inf, ()
        while True:
            group = first | subset
            if loads[group] <= inst.Q:
                remaining_cost, remaining_routes = partition(mask ^ group, vehicles - 1)
                if remaining_cost < inf:
                    length, visits = route(group)
                    if length + remaining_cost < best_cost:
                        best_cost, best_routes = length + remaining_cost, (visits, *remaining_routes)
            if not subset:
                break
            subset = (subset - 1) & optional
        return best_cost, best_routes

    optimum, routes = partition(full, min(inst.K, inst.n))
    return None if optimum == inf else (optimum, [list(route) for route in routes])
