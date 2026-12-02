"""Tabu Search for the CVRP (role B). Own implementation; the ideas follow the granular tabu search of
Toth & Vigo (2003) / Taburoute (Gendreau et al. 1994): a nearest-neighbour candidate list, an infeasible-space
search with an adaptive capacity penalty, and a tabu list on arcs. See ARCHITECTURE.md D4 and 4.4.

Search space: exactly K route slots (some may be empty), so the fleet limit holds by construction. Capacity may be
violated; the objective is  f = distance + lam * overload,  overload = sum_r max(0, load_r - Q).
A start solution with more than K routes (Clarke-Wright on A-n45-k6) is folded into K slots and the
resulting overload is driven out by the penalty.

Moves (all defined by the candidate list: i and one of its m nearest customers j):
  relocate   i goes right after / right before j (same or other route, or into an empty route)
  swap       i and j exchange routes (different routes)
  2-opt      reverse the segment between i and j (same route)
  2-opt*     (a) i and j exchange their tails, (b) i joins j, succ(i) joins succ(j) (reversed pieces)
Every move changes at most 4 arcs, so its distance delta and its load delta are O(1) (prefix loads are kept per route).

Tabu list: arcs. After a move the arcs it removed may not be added again for `tenure` iterations (tenure random
in [tenure_min, tenure_max]). A move is tabu if it adds at least one tabu arc. Aspiration: a tabu move is allowed
when it produces a feasible solution better than the best feasible one so far.
"""
import math
import random
import time
from dataclasses import dataclass

from .instance import Instance
from .solution import Result, Solution, cost

LAM_MIN, LAM_MAX = 1e-6, 1e9     # bounds for the adaptive penalty (without LAM_MAX it overflows to inf -> nan)
RESYNC_PERIOD = 1000             # every this many iterations the running distance is recomputed (float drift)
EPS = 1e-9                       # tolerance for "strictly better" cost comparisons


@dataclass
class TSParams:
    tenure_min: int = 8
    tenure_max: int = 16
    n_neighbors: int = 10            # candidate list size m
    lam_init: float | None = None    # None -> cost(init) / total demand (distance per unit of load)
    lam_factor: float = 1.5          # lam is multiplied / divided by this when the window is all (in)feasible
    lam_period: int = 10             # window length (iterations) for the adaptation
    max_iters: int | None = None     # extra stopping rule (tests); the wall-clock limit always applies

    def __post_init__(self):
        if not 1 <= self.tenure_min <= self.tenure_max:
            raise ValueError(f"need 1 <= tenure_min <= tenure_max, got {self.tenure_min}, {self.tenure_max}")
        if self.n_neighbors < 1:
            raise ValueError(f"n_neighbors must be >= 1, got {self.n_neighbors}")
        if self.lam_init is not None and self.lam_init <= 0:
            raise ValueError(f"lam_init must be > 0, got {self.lam_init}")
        if self.lam_factor <= 1:
            raise ValueError(f"lam_factor must be > 1, got {self.lam_factor}")
        if self.lam_period < 1:
            raise ValueError(f"lam_period must be >= 1, got {self.lam_period}")


def adapt_lambda(lam: float, feasible_iters: int, p: TSParams) -> float:
    """Penalty update at the end of a window of p.lam_period iterations (D4): all feasible -> lam / factor,
    all infeasible -> lam * factor, mixed -> unchanged. Clamped to [LAM_MIN, LAM_MAX]."""
    if feasible_iters == p.lam_period:
        lam /= p.lam_factor
    elif feasible_iters == 0:
        lam *= p.lam_factor
    return min(max(lam, LAM_MIN), LAM_MAX)


def _check_partition(inst: Instance, sol: Solution) -> None:
    """Raise ValueError unless every customer 1..n appears exactly once in sol."""
    visited = sorted(c for r in sol for c in r)
    if visited != list(range(1, inst.n + 1)):
        raise ValueError("init must visit every customer 1..n exactly once")


def fold_to_k(inst: Instance, init: Solution) -> list[list[int]]:
    """Return exactly K route slots. Surplus routes (CW may return > K) are appended to the lightest other route,
    which creates an overload that the penalty removes; missing routes are empty slots."""
    routes = [list(r) for r in init if r]
    q = inst.demand
    while len(routes) > inst.K:
        routes.sort(key=lambda r: sum(int(q[c]) for c in r))
        extra = routes.pop(0)
        routes[0] = routes[0] + extra
    routes += [[] for _ in range(inst.K - len(routes))]
    return routes


class TSState:
    """K route slots + O(1) bookkeeping. `moves()` enumerates the granular neighbourhood with O(1) deltas."""

    def __init__(self, inst: Instance, routes: list[list[int]], n_neighbors: int):
        self.inst, self.Q, self.n = inst, inst.Q, inst.n
        self.d = inst.dist.tolist()
        self.q = inst.demand.tolist()
        self.routes = [list(r) for r in routes]
        self.K = len(self.routes)
        self.load = [0] * self.K
        self.pre = [[] for _ in range(self.K)]       # pre[r][p] = load of routes[r][:p+1]
        self.route_of = [-1] * (self.n + 1)
        self.pos_of = [0] * (self.n + 1)
        for r in range(self.K):
            self._refresh(r)
        self.dist = cost(inst, self.routes)
        self.over = sum(self._overload(l) for l in self.load)
        m = min(n_neighbors, self.n - 1)
        order = inst.dist[1:, 1:].argsort(axis=1, kind="stable")      # column c <-> customer c+1
        self.neigh = [[]] + [[int(c) + 1 for c in order[i - 1] if c + 1 != i][:m] for i in range(1, self.n + 1)]

    def copy(self) -> "TSState":
        """Independent copy of the mutable part; the read-only tables (distances, demands, neighbours) are shared."""
        c = object.__new__(TSState)
        c.__dict__.update(self.__dict__)
        c.routes = [r[:] for r in self.routes]
        c.load, c.pre = self.load[:], [p[:] for p in self.pre]
        c.route_of, c.pos_of = self.route_of[:], self.pos_of[:]
        return c

    def _overload(self, load):
        """Capacity excess of a route with this load (0 if it fits)."""
        return load - self.Q if load > self.Q else 0

    def _refresh(self, r):
        """Recompute prefix loads, total load and the position index of route r: O(len(route))."""
        acc, pre = 0, []
        for p, c in enumerate(self.routes[r]):
            acc += self.q[c]
            pre.append(acc)
            self.route_of[c], self.pos_of[c] = r, p
        self.pre[r], self.load[r] = pre, acc

    def _prev(self, r, p):
        return self.routes[r][p - 1] if p > 0 else 0

    def _next(self, r, p):
        R = self.routes[r]
        return R[p + 1] if p + 1 < len(R) else 0

    # ---- move evaluation: each returns (delta_distance, delta_overload, added_arcs, removed_arcs) or None ----

    def eval_relocate(self, i, r2, k):
        """Move customer i so that it sits at index k of route r2 (index in r2 after i has been taken out)."""
        d, r1, p1 = self.d, self.route_of[i], self.pos_of[i]
        R1, R2 = self.routes[r1], self.routes[r2]
        p, s = self._prev(r1, p1), self._next(r1, p1)
        if r1 == r2:
            if k == p1:
                return None
            n2 = len(R2) - 1                                           # length without i

            def el(idx):                                               # element of R2 with i removed (0 = depot)
                if idx < 0 or idx >= n2:
                    return 0
                return R2[idx] if idx < p1 else R2[idx + 1]
            a, b, dover = el(k - 1), el(k), 0
        else:
            a = R2[k - 1] if k > 0 else 0
            b = R2[k] if k < len(R2) else 0
            qi, l1, l2, ov = self.q[i], self.load[r1], self.load[r2], self._overload
            dover = ov(l1 - qi) - ov(l1) + ov(l2 + qi) - ov(l2)
        dd = d[p][s] + d[a][i] + d[i][b] - d[p][i] - d[i][s] - d[a][b]
        return dd, dover, ((p, s), (a, i), (i, b)), ((p, i), (i, s), (a, b))

    def eval_swap(self, i, j):
        """i and j (different routes) exchange their positions."""
        d, r1, p1, r2, p2 = self.d, self.route_of[i], self.pos_of[i], self.route_of[j], self.pos_of[j]
        if r1 == r2:
            return None
        pi, si, pj, sj = self._prev(r1, p1), self._next(r1, p1), self._prev(r2, p2), self._next(r2, p2)
        dd = (d[pi][j] + d[j][si] + d[pj][i] + d[i][sj]
              - d[pi][i] - d[i][si] - d[pj][j] - d[j][sj])
        qi, qj, l1, l2, ov = self.q[i], self.q[j], self.load[r1], self.load[r2], self._overload
        dover = ov(l1 - qi + qj) - ov(l1) + ov(l2 - qj + qi) - ov(l2)
        return dd, dover, ((pi, j), (j, si), (pj, i), (i, sj)), ((pi, i), (i, si), (pj, j), (j, sj))

    def eval_2opt(self, i, j):
        """Reverse the segment from i to j (same route, i before j)."""
        d, r, p1, p2 = self.d, self.route_of[i], self.pos_of[i], self.pos_of[j]
        if self.route_of[j] != r or p1 >= p2:
            return None
        pa, sb = self._prev(r, p1), self._next(r, p2)
        if pa == 0 and sb == 0:                                        # whole route reversed: same tour (symmetric d)
            return None
        dd =d[pa][j] + d[i][sb] - d[pa][i] - d[j][sb]
        return dd, 0, ((pa, j), (i, sb)), ((pa, i), (j, sb))

    def eval_2optstar_a(self, i, j):
        """Tail exchange: route1 = head1..i + tail2 (after j), route2 = head2..j + tail1 (after i)."""
        d, r1, p1, r2, p2 = self.d, self.route_of[i], self.pos_of[i], self.route_of[j], self.pos_of[j]
        if r1 == r2:
            return None
        si, sj = self._next(r1, p1), self._next(r2, p2)
        if si == 0 and sj == 0:
            return None
        dd = d[i][sj] + d[j][si] - d[i][si] - d[j][sj]
        l1, l2, h1, h2, ov = self.load[r1], self.load[r2], self.pre[r1][p1], self.pre[r2][p2], self._overload
        dover = ov(h1 + l2 - h2) + ov(h2 + l1 - h1) - ov(l1) - ov(l2)
        return dd, dover, ((i, sj), (j, si)), ((i, si), (j, sj))

    def eval_2optstar_b(self, i, j):
        """route1 = head1..i + reversed(head2..j), route2 = reversed(tail1) + tail2: new arcs (i,j) and (succ i, succ j)."""
        d, r1, p1, r2, p2 = self.d, self.route_of[i], self.pos_of[i], self.route_of[j], self.pos_of[j]
        if r1 == r2:
            return None
        si, sj = self._next(r1, p1), self._next(r2, p2)
        dd = d[i][j] + d[si][sj] - d[i][si] - d[j][sj]
        l1, l2, h1, h2, ov = self.load[r1], self.load[r2], self.pre[r1][p1], self.pre[r2][p2], self._overload
        dover = ov(h1 + h2) + ov(l1 - h1 + l2 - h2) - ov(l1) - ov(l2)
        return dd, dover, ((i, j), (si, sj)), ((i, si), (j, sj))

    def moves(self):
        """Yield (delta_distance, delta_overload, added_arcs, removed_arcs, move) for the whole granular neighbourhood."""
        empty = next((r for r in range(self.K) if not self.routes[r]), None)
        for i in range(1, self.n + 1):
            r1, p1 = self.route_of[i], self.pos_of[i]
            if empty is not None and len(self.routes[r1]) > 1:         # a lone customer would just change slot
                e = self.eval_relocate(i, empty, 0)
                yield (*e, ("rel", i, empty, 0))
            for j in self.neigh[i]:
                r2, p2 = self.route_of[j], self.pos_of[j]
                if r1 != r2:
                    for k in (p2 + 1, p2):                             # right after j / right before j
                        yield (*self.eval_relocate(i, r2, k), ("rel", i, r2, k))
                    for name, f in (("swap", self.eval_swap), ("2s_a", self.eval_2optstar_a),
                                    ("2s_b", self.eval_2optstar_b)):
                        e = f(i, j)
                        if e is not None:
                            yield (*e, (name, i, j))
                else:
                    idx = p2 if p2 < p1 else p2 - 1                    # index of j once i is removed
                    for k in (idx + 1, idx):
                        e = self.eval_relocate(i, r2, k)
                        if e is not None:
                            yield (*e, ("rel", i, r2, k))
                    a, b = (i, j) if p1 < p2 else (j, i)
                    e = self.eval_2opt(a, b)
                    if e is not None:
                        yield (*e, ("2opt", a, b))

    # ---- applying a move: O(length of the touched routes) ----

    def apply(self, move, dd, dover):
        """Carry out `move` (as yielded by moves()) and add its precomputed deltas to the running totals."""
        kind = move[0]
        if kind == "rel":
            _, i, r2, k = move
            r1 = self.route_of[i]
            self.routes[r1].pop(self.pos_of[i])
            self.routes[r2].insert(k, i)
            touched = {r1, r2}
        else:
            _, i, j = move
            r1, p1, r2, p2 = self.route_of[i], self.pos_of[i], self.route_of[j], self.pos_of[j]
            R1, R2 = self.routes[r1], self.routes[r2]
            touched = {r1, r2}
            if kind == "swap":
                R1[p1], R2[p2] = j, i
            elif kind == "2opt":
                R1[p1:p2 + 1] = R1[p1:p2 + 1][::-1]
            elif kind == "2s_a":
                self.routes[r1], self.routes[r2] = R1[:p1 + 1] + R2[p2 + 1:], R2[:p2 + 1] + R1[p1 + 1:]
            elif kind == "2s_b":
                self.routes[r1], self.routes[r2] = R1[:p1 + 1] + R2[:p2 + 1][::-1], R1[p1 + 1:][::-1] + R2[p2 + 1:]
            else:
                raise ValueError(kind)
        for r in touched:
            self._refresh(r)
        self.dist += dd
        self.over += dover


def run_ts(inst: Instance, seed: int, time_limit: float, params: TSParams | None = None,
           init: Solution | None = None, trace: bool = False) -> Result:
    """Tabu Search from `init` (Clarke-Wright if None) until `time_limit` seconds (or p.max_iters) are used up.
    The clock starts before Clarke-Wright, as in run_ga. Returns the best K-feasible solution seen
    (best_sol None / best_cost inf if the search never reached one)."""
    p = params or TSParams()
    rng = random.Random(seed)
    start = time.perf_counter()
    if init is None:
        from .clarke_wright import clarke_wright
        init = clarke_wright(inst)
    _check_partition(inst, init)

    st = TSState(inst, fold_to_k(inst, init), p.n_neighbors)
    n = inst.n
    lam = p.lam_init if p.lam_init is not None else cost(inst, init) / float(sum(st.q))
    lam = min(max(lam, LAM_MIN), LAM_MAX)
    tabu_until = [[0] * (n + 1) for _ in range(n + 1)]                # tabu_until[a][b]: arc (a,b) tabu up to this it

    best_cost, best_sol = math.inf, None
    tr = [] if trace else None

    def record_if_better():
        """Store the current (feasible) solution if its exactly recomputed cost beats the incumbent."""
        nonlocal best_cost, best_sol
        exact = cost(inst, st.routes)                                  # recomputed: no float drift in the incumbent
        if exact < best_cost - EPS:
            best_cost, best_sol = exact, [r[:] for r in st.routes if r]
            if tr is not None:
                tr.append((time.perf_counter() - start, exact))

    if st.over == 0:
        record_if_better()

    it, feas_in_window = 0, 0
    while time.perf_counter() - start < time_limit and (p.max_iters is None or it < p.max_iters):
        it += 1
        # best admissible move: lowest penalized delta; tabu moves only through aspiration (new feasible best)
        chosen, chosen_f = None, math.inf
        for dd, dover, added, removed, move in st.moves():
            f = dd + lam * dover
            if f >= chosen_f:
                continue
            if any(tabu_until[a][b] >= it for a, b in added):
                if not (st.over + dover == 0 and st.dist + dd < best_cost - EPS):
                    continue
            chosen, chosen_f = (dd, dover, removed, move), f

        if chosen is not None:                                         # None: every move tabu, just let tenures run
            dd, dover, removed, move = chosen
            st.apply(move, dd, dover)
            tenure = rng.randint(p.tenure_min, p.tenure_max)
            for a, b in removed:
                tabu_until[a][b] = tabu_until[b][a] = it + tenure
            if st.over == 0 and st.dist < best_cost - EPS:
                record_if_better()
        if it % RESYNC_PERIOD == 0:
            st.dist = cost(inst, st.routes)

        feas_in_window += st.over == 0                                 # adaptive penalty (D4)
        if it % p.lam_period == 0:
            lam = adapt_lambda(lam, feas_in_window, p)
            feas_in_window = 0

    return Result(best_sol, best_cost, it, time.perf_counter() - start, tr)
