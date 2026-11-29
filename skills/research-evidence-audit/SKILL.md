---
name: research-evidence-audit
description: "Verify that a manuscript says only what its evidence supports: check every number in the LaTeX against the experimental log, require an arithmetic derivation for computed values, and run an independent read-only audit of claims, comparisons, and wording. Use after drafting or revising a paper, before submission, when the user asks to fact-check, ground, or verify results in a manuscript, or when a research-orchestra gate requires it. Citation existence is checked by research-literature-review; writing quality by research-content-refinement."
license: Apache-2.0
---

# Evidence audit

"The experimental log is the source of truth" is only a rule if something checks it. This skill checks it twice: a script for numbers, and an independent reader for everything a script cannot judge.

## Inputs

- the manuscript (`final_paper.tex`, or the draft under revision);
- `raw_materials/experimental_log.md`, and `idea.md` for method constants;
- `claims_grounding.json`, listing derived values;
- `citation_map.json`.

## Pass 1: numbers

```bash
python scripts/check_numbers.py final_paper.tex \
  --source raw_materials/experimental_log.md \
  --source raw_materials/idea.md \
  --claims claims_grounding.json \
  --citation-map literature_agent_output/citation_map.json \
  --report evidence_audit/numbers_report.json
```

The script reads the main file and everything it `\input`s. A number passes when it:

- appears in a source, allowing rounding of a more precise value and fraction-to-percent conversion; or
- is declared in `claims_grounding.json` with a derivation whose operands are all source values and whose result rounds to the printed value.

An unsupported decimal, percentage, or scientific-notation value is an error. An unsupported plain integer is a warning; read each one, or use `--strict`. A value that appears only on an `UNVERIFIED:` line is an error.

When it fails, fix the manuscript or declare the derivation. **Never add a number to the experimental log to make the check pass.** The log changes only when a real experiment produced a real value. The claims format is in `references/claims-grounding.md`.

## Pass 2: claims

A matching number in the wrong sentence passes pass 1. Hand the audit to a fresh subagent or context that did not write the paper, using `references/audit-prompt.md`. It checks:

- the value belongs to that method, dataset, metric, and direction;
- derivations combine the right quantities, not numbers that happen to give the result;
- comparisons and rankings follow from the tables;
- claim strength matches the evidence: significance, generality, causality;
- search scores are not presented as final results;
- implementation details are visible in source or in `idea.md`;
- the appendix meets the same standard as the main text.

Save the verdict to `evidence_audit/audit.json`. The auditor never edits the paper.

## Gate

The paper passes when the number report has `"ok": true` for the current file and the audit verdict is `pass`. Any later edit to the manuscript or the sources makes the report stale: run both passes again.

Fix findings by narrowing, qualifying, or removing claims. Do not request or invent new experiments here. If a claim needs an experiment that was not run, say so as a limitation, or send the work back to `research-ablation-study`.

## Limits

- Pass 1 is a floor. It matches magnitudes, so it misses flipped signs, swapped columns, and coincidental matches.
- Numbers written as words, drawn inside figures, or produced by macros it cannot expand are not read. Check figures against `research-plotting` data.
- A passing audit means the paper agrees with the log. It does not mean the log is right.

## Files

- `scripts/check_numbers.py` — numeric traceability, derivations, and citation keys.
- `references/claims-grounding.md` — `claims_grounding.json` format and examples.
- `references/audit-prompt.md` — read-only audit prompt and verdict format.

## Attribution

The claim-grounding ledger and the read-only evidence audit are adapted from [SakanaAI/AI-Scientist-v3](https://github.com/SakanaAI/AI-Scientist-v3) (`scientific-evidence`, `write-paper`, `validate-paper`, and the evidence-audit prompt; commit `f8ae47d`), Apache-2.0, Copyright 2026 Sakana AI. Changes: a new standard-library number checker with arithmetic derivations replaces the upstream reference-link verifier; sources are Markdown logs. See `NOTICE`.
