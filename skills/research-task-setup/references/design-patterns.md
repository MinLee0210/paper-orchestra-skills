# Task design patterns

## Layouts

**Single.** The program is the whole solution. The evaluator copies `src/` into scratch space and runs it.

**Overlay.** The candidate edits a few files inside a larger codebase it should not rewrite. Vendor the upstream checkout at a pinned commit under `resources/upstream/` without its `.git`, and record the URL, commit, and license beside it. Put the editable files in `program_0/src/` at the same relative paths. For each evaluation, copy upstream into scratch space, copy `src/` over it, run, and score.

Overlay keeps the edit boundary explicit, resets everything outside `src/` on every run, and makes program diffs show only the science.

## Search and full profiles

Search needs many evaluations, so one should take minutes. When the real benchmark is expensive:

- The default profile that agents see uses a cheaper proxy: fewer steps, a smaller model, fewer seeds. Write what the proxy omits into `task.md`.
- The full profile is the real benchmark. It is run by hand, or by a sealed final evaluator, on the selected winner.
- Check the proxy by scoring three to five diverse programs on both profiles. If the ranking changes, the search will optimize the wrong thing.
- A search score is a proxy. Never report it as a benchmark result.

## Leakage

- Split data before any tokenization or feature extraction. Compare normalized content hashes across splits; different ids do not prove disjoint data.
- Train in a scratch directory that holds only training data, then score in a separate step.
- Do not print targets, labels, or the scoring code path into logs the agent reads.
- Choosing a checkpoint on the evaluation split is leakage unless the benchmark allows it.
- If a final held-out evaluation will support the paper, build it now, keep it out of the agent's reach, and do not look at it during search.

## Legality in three layers

| Layer | Where | Examples |
|---|---|---|
| Static | evaluator, before the run | forbidden imports, files outside the edit boundary, size limits |
| Runtime | evaluator, after the run | output shape, examples consumed, wall time, determinism |
| Judgment | rubric in `task.md` | the spirit of a rule, no benchmark-specific hacks |

Static checks are cheap and easy to dodge with indirect calls or `exec`. Back each important one with a runtime check, or with a judgment rubric when no runtime check exists. Prove every check with a negative program.

## Controls that can fail

If the claim depends on a control (constant input, permuted labels, reset state), declare it and its expected outcome before scoring. Reject a vacuous control, such as an identity permutation. A method that is claimed to adapt to feedback needs a matched intervention: same state, seed, and history length, different feedback, and a different response.

## Cost and timeouts

- Measure the baseline on the target hardware with cold caches.
- Candidate timeout: about 1.5 to 2 times the baseline wall time. Outer timeout: that plus scoring and a margin.
- Count every episode, control, and cleanup when budgeting. A workload that fits in search but cannot finish in the final evaluation is infeasible.
- Put the expected wall time in `task.md`, so agents set long enough shell timeouts.

## Variance

Run the baseline at least twice. State the spread in `task.md` and set metric thresholds beyond it, so the search does not chase noise. If the benchmark fixes its seed, keep it and measure machine-to-machine variation instead. For sizing replications properly, use `research-statistical-power`.
