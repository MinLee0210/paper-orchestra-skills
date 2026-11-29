# Loop protocol

Files the agent keeps in the run directory, beside the ledger the script writes.

## Idea bundle

`ideas/<nn>_<slug>.json`:

```json
{
  "idea_id": "03_even_spacing",
  "title": "Place points on an even grid",
  "hypothesis": "The smallest gap is maximized by equal spacing including both endpoints.",
  "implementation_plan": ["replace random draws with i/(n-1)"],
  "target_rubrics": [
    {"id": "beats_baseline", "type": "metric", "description": "combined_score > 0.08"},
    {"id": "uses_grid", "type": "implementation", "description": "points are computed as i/(n-1)"}
  ]
}
```

Rubric rules:

- at least one `metric` and one `implementation` rubric;
- stable snake_case ids;
- concrete enough to check from the metrics or the source;
- written before the evaluation, never adjusted to fit the result.

## Rubric check

Written immediately after the evaluation, as `ideas/<nn>_<slug>.result.json`:

```json
{
  "program": "program_3",
  "overall_pass": false,
  "rubrics": [
    {"id": "beats_baseline", "pass": false, "evidence": "combined_score=0.071 in metrics.json"},
    {"id": "uses_grid", "pass": true, "evidence": "src/program.py line 9"}
  ],
  "next_recommendation": "include both endpoints in the grid"
}
```

`overall_pass` is true only when every rubric passes. For each failed rubric, propose one concrete change.

## Memory log

`memory.md` is append-only. Never rewrite earlier entries. Sections:

```markdown
# Memory log
## Context
## Ideas
## Evaluations
## Failures and regressions
## Next hypotheses
```

After every evaluation, append: time, program, score, correct, rubric summary, the evidence, and the next action. For a regression, add one hypothesis about its cause, labelled as a hypothesis.

## Conclusions

`conclusions.md` is a forward-looking guide for the next cycle or the next worker: which directions deserve effort and which to avoid. It is not a history. Keep it to one paragraph of at most 300 words, with qualitative thresholds ("low learning rate") and no long strings of numbers.

Change it only when the cycle:

| Trigger | Meaning | Action |
|---|---|---|
| a | contradicts a sentence | rewrite that sentence |
| b | opens a category not yet covered | add a sentence |
| c | flips a do or don't | flip it |
| d | narrows, broadens, sharpens, or qualifies a rule | edit the sentence and say which |

Plain re-confirmation changes nothing. Record in the memory entry whether the conclusions were updated or kept, and why.

## Parallel workers

Give each worker its own run directory and budget. Share conclusions, not working directories. Record which worker produced each program, and compare workers only on the same sealed task.
