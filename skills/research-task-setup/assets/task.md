# Goal

TODO: replace this demo with your task.

- Place 10 numbers in the interval [0, 1] so that the smallest gap between any two of them is as large as possible.
- Maximize `combined_score` from `metrics.json`, the smallest gap, computed by the evaluator.
- Only files under `src/` may change. The evaluator is fixed.
- One evaluation takes under a second. Evaluate one variant with one fixed configuration at a time.

# Constraints

- The program writes `solution.json` in its working directory: `{"points": [ten numbers]}`.
- Every number is finite and lies in [0, 1].
- The program reads its seed from `TASK_SEED` and uses no other source of randomness.

# Rubrics

- `beats_baseline`: combined_score > 0.08.
- `constructive`: the points are computed by a stated rule, not typed in as literals.
- `evidence`: every evaluated program has `metrics.json` and `correct.json`.
