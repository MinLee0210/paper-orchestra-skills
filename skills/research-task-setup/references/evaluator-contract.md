# Evaluator contract

The experiment loop and the checker rely on these rules. Keep them when you replace the demo task.

## Files

| File | Requirement |
|---|---|
| `task.md` | `Goal` and `Rubrics` headings with content; any heading level |
| `evaluate.py` | the only code that produces a score |
| `program_0/program_spec.toml` | `schema_version = 1`, `code_root = "src"`, `[entrypoint] path` |
| `program_0/src/<entrypoint>` | the baseline candidate |

## Command line

```bash
python evaluate.py --program_path <program_k>/src/<entrypoint> --results_dir <dir> [--num_replications N]
```

Also read `NUM_REPLICATIONS` from the environment as the default for `--num_replications`.

## Outputs

`metrics.json`: a flat JSON object. `combined_score` is a finite number, higher is better. Keep other metrics at the top level so rubric checks can look them up by name.

```json
{"combined_score": 0.0612, "min_gap": 0.0612, "num_replications": 1}
```

`correct.json`: whether the run satisfied every rule.

```json
{"correct": false, "error": "points[3] is outside [0, 1]"}
```

## Failure semantics

| What happened | Exit code | `correct` | `combined_score` |
|---|---|---|---|
| Candidate ran and obeyed the rules | 0 | `true` | the real score |
| Candidate crashed, timed out, or broke a rule | 0 | `false` | a finite worst-case value |
| The evaluator itself failed | non-zero | no file required | no file required |

The distinction matters. `correct: false` says the candidate was not accepted. A non-zero exit says nothing about the candidate and must not be counted as a scientific result.

## Scoring rules

- Compute the metric in evaluator code from artifacts the evaluator has validated. Never read a score the candidate printed or wrote.
- Validate type, shape, range, size, and finiteness before using any candidate artifact. Reject symlinks.
- Check hashes of external data.
- When a candidate is run several times, every replication stays in the aggregate. One failed replication fails the evaluation; do not average only the survivors.
- Seed every random stream from constants the task owns. Do not use wall-clock time, process IDs, or unseeded generators for anything that affects a score.

## Process rules

- Run the candidate in a scratch copy. Never write into the task directory; it may be mounted read-only.
- Start the candidate in its own process group. Kill the whole group on timeout, `SIGINT`, and `SIGTERM`, and on normal exit.
- Redirect candidate output to a file, not a pipe, so a leftover child process cannot hang the evaluator.
- Keep a bounded tail of the log in `--results_dir`. Print only summaries.
- Do not pass credentials to the candidate.
- Do not call a cluster scheduler from inside the evaluator.

## Rubrics

Write rubrics in `task.md` with stable snake_case ids:

```markdown
# Rubrics
- `beats_baseline`: combined_score > 0.075 (baseline 0.052, spread 0.011 over five seeds).
- `deterministic_construction`: the program places points without searching at run time.
```

Metric rubrics are checked against `metrics.json`. Judgment rubrics are checked by reading the source, so state them concretely enough that two readers would agree.

## Using the upstream harness

This layout follows the one used by `SakanaAI/AI-Scientist-v3`. To run a task under that harness, copy its `capture.py` into the task and run its own task checker; it has further requirements that this repository does not reproduce.
