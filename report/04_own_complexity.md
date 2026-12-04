# Complexity analysis of our implementation

<!-- Budget: about 1.5 pages. Task 6. -->

## Cost of one GA generation and one TS iteration

**TODO**: GA: pop_size $\cdot\, O((K+2) \cdot n \cdot L)$ for the Splits plus pop_size $\cdot\, O(n)$ for the
operators; with $K \propto n$ and $L$ bounded by $Q / \min_i q_i$ this is about $O(n^2)$ per generation. TS: $O(n \cdot m)$
candidate moves with $O(1)$ deltas, plus $O(\text{route length})$ to apply the chosen move.

## What delta evaluation saves

**TODO**: $O(1)$ per move against $O(n)$ for a full recomputation; measured times from `experiments/run_scaling.py`.

## Empirical validation

**TODO**: log–log plot of the time per generation / iteration against $n$, fitted slopes against the predictions,
and an explanation of any difference.
