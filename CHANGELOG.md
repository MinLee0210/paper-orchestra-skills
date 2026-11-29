# Changelog

## Unreleased

### Added

- `research-concept-figure`: draws the core concept figure (Figure 1, architecture or system overview). It renders figure pages from widely read arXiv papers for study, draws measured data at final print size with a small matplotlib kit and a pipeline template, and lints the PDF for printed font size, overlapping labels, lines through labels, word count, soft raster images, and Type 3 fonts. The collection grows from 19 to 20 skills.

### Changed

- `research-plotting` hands the core concept figure to `research-concept-figure` when it is installed.

## 0.2.0 - 2026-11-29

Adds the experiment half of the research cycle and an evidence gate, adapted from [SakanaAI/AI-Scientist-v3](https://github.com/SakanaAI/AI-Scientist-v3) (commit `f8ae47d`, Apache-2.0). The collection grows from 15 to 19 skills.

### Added

- `research-task-setup`: scored task scaffold with a runnable demo, evaluator contract, and a checker with replay and negative tests.
- `research-experiment-loop`: sealed task snapshot, append-only evaluation ledger with an enforced budget, idea, rubric, and memory protocol.
- `research-ablation-study`: ablation and baseline design, summary script, final-evaluation rules, post-hoc analyses.
- `research-evidence-audit`: number traceability check with declared derivations, and an independent claim audit prompt.
- Writing-style rules for section writing and revision.
- `claims_grounding.json` and `evidence_audit/` in the demo project.

### Changed

- **Behaviour change:** `pipeline_status.py` no longer reports a project as complete until `evidence_audit/numbers_report.json` passes and matches the current paper and sources. To finish a project started on 0.1.0, run `research-evidence-audit`.
- Section writing records derivations for computed values. Refinement rejects a revision that adds an unsupported number and ends with the evidence audit.
- The outline starts from one supported claim and plans negative-results papers when nothing beats the baseline.
- Reviews, captions, abstracts, and manuscripts are treated as untrusted data.
- Figure readability budgets, a post-draft citation gap pass, and routing from `research-autoresearch` to the new skills.

## 0.1.0

First version: the PaperOrchestra paper pipeline and six research companion skills, 15 skills under the `research-` prefix.
