# Writing style

Write for a reader who skims the abstract, looks at the figures, and reads the results once. These rules apply when drafting and to every passage revised later.

## Story

- Choose one central claim that the evidence supports, and organize the paper around it.
- Tell the reader what is true, not what happened during the project. Avoid headings and phrases about milestones, rounds, phases, "first valid result", or "we then tried". Describe discovery order only when the claim is about search dynamics.
- Keep pipeline vocabulary out of the paper: worker ids, program indexes, rubric names, `combined_score`, "correctness rate".

## Abstract

- At most two headline numbers, in interpretable terms: a relative change, a multiple of the noise, or a position against a known reference.
- No per-ablation deltas, statistical machinery, or internal configuration names.
- Define or avoid jargon a researcher from a neighbouring area would not know.
- Background and setting take one or two sentences; spend the rest on method, finding, and takeaway.
- End on the implication, not on a list of unresolved findings. A failed final evaluation is a finding: state it plainly.

## Results

- Open each paragraph with its finding as a claim, point to the table or figure, then give the caveat.
- Tables and figures carry the numbers; prose interprets them. Do not restate every cell.
- Report each effect once, against one named reference. Alternatives go to the appendix.
- Write paragraphs. Use lists only for real enumerations.
- State an unverified mechanism in at most one sentence, labelled as a hypothesis, or leave it out.
- Mention work that was not done once, in the limitations, not throughout the results.
- Report measured outcomes. For an ablation with a prior hypothesis, say in one clause whether the result supports it.
- Keep search scores and run counts in the protocol or appendix. The exception is a study with no winner, where search coverage is the evidence; report it separately from final results.

## Consistency

- Match precision to measured uncertainty: in prose, about one digit beyond the noise; full precision in tables.
- Keep claim strength identical in abstract, introduction, results, and conclusion.
- One name per concept, method, and baseline, defined once.
- The conclusion states implications. It does not repeat the numbers.

## Prose

- Connected sentences with transitions that carry the argument; no runs of short single-fact sentences.
- Captions say what is shown and how to read it. Conclusions belong in the text.

## What the evidence allows

| Evidence | You may say |
|---|---|
| Sequential search over configurations | this configuration scored higher than that one |
| Controlled ablation with replications | removing this component changed the result |
| Gap smaller than the run-to-run spread | the two are not separated by these runs |
| One seed or one setting | the result in that setting, with no generality claim |
| No candidate beat the baseline | a negative result, with what was tried and its limits |

An unscored or failed run is missing evidence, not a measured loss. A final evaluation that did not meet its bar does not by itself show that the method is worse.

## Source

Adapted from the shared writing-style prompt of [SakanaAI/AI-Scientist-v3](https://github.com/SakanaAI/AI-Scientist-v3) (commit `f8ae47d`), Apache-2.0, Copyright 2026 Sakana AI, shortened and made harness-independent.
