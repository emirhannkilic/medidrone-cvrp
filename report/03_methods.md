# Algorithms

<!-- Budget: about 4 pages. Pseudocode for all three methods is required. -->

**TODO**: this section is written next. Its sources are `report/pseudocode_A.md` (Clarke–Wright, Split, GA:
pseudocode, correctness and complexity, from role A), `ARCHITECTURE.md` 4.4 and `src/medidrone/tabu.py` (Tabu
Search; B's pseudocode is still to come).

## Solution representation and the independent checker

**TODO**: `list[list[int]]`, depot implicit; what `check()` verifies; costs always recomputed before a result is
recorded.

## Clarke–Wright savings

**TODO**: pseudocode, $O(n^2 \log n)$, the possibility of more than $K$ routes (A-n45-k6) and why we do not repair it.

## Genetic algorithm with giant tours and Split

**TODO**: the DAG, the recurrence, $O(n \cdot L)$ versus $O(n^2)$, the penalized $K+2$ layer variant and why it is
needed, the incumbent taken from the best $\le K$ cut, operators (binary tournament, OX, swap/inversion/insertion),
$(\mu+\lambda)$ replacement with duplicate rejection, parameters.

## Tabu Search

**TODO**: $K$ route slots, the four moves, the $O(1)$ delta formula for relocate, overload delta, the arc tabu list
and random tenure, aspiration, adaptive $\lambda$, candidate lists, parameters, pseudocode.
