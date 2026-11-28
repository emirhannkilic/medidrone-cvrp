"""Solution = list of routes; each route is a list of customer ids (depot 0 implicit)."""
from dataclasses import dataclass

from .instance import Instance

Solution = list[list[int]]


def route_cost(inst: Instance, route: list[int]) -> float:
    d = inst.dist
    path = [0, *route, 0]
    return float(sum(d[a, b] for a, b in zip(path, path[1:])))


def cost(inst: Instance, sol: Solution) -> float:
    return sum(route_cost(inst, r) for r in sol)


def check(inst: Instance, sol: Solution) -> list[str]:
    """Independent validator. Empty list == feasible."""
    errors = []
    if len(sol) > inst.K:
        errors.append(f"{len(sol)} routes > K={inst.K}")
    seen = {}
    for ri, route in enumerate(sol):
        if not route:
            errors.append(f"route {ri} is empty")
        load = 0
        for c in route:
            if not (1 <= c <= inst.n):
                errors.append(f"route {ri}: invalid customer id {c}")
                continue
            if c in seen:
                errors.append(f"customer {c} visited twice (routes {seen[c]}, {ri})")
            seen[c] = ri
            load += int(inst.demand[c])
        if load > inst.Q:
            errors.append(f"route {ri}: load {load} > Q={inst.Q}")
    missing = set(range(1, inst.n + 1)) - set(seen)
    if missing:
        errors.append(f"customers never visited: {sorted(missing)}")
    return errors


@dataclass
class Result:
    """Outcome of one GA/TS run. best_sol is the best K-feasible solution found (None if none was found)."""
    best_sol: Solution | None
    best_cost: float                                  # math.inf when best_sol is None
    iters: int                                        # generations (GA) / iterations (TS)
    elapsed: float                                    # wall-clock seconds
    trace: list[tuple[float, float]] | None = None    # (time, best K-feasible cost) at each improvement
