# Variant design

## Procedure

1. Diff the selected program against the reference program.
2. List the changes that plausibly matter, in the reader's terms ("restart schedule"), not line numbers.
3. For each, decide whether removing it tells the reader something. Drop cosmetic and plumbing changes.
4. Add the baselines a reviewer in this field would expect.
5. Check feasibility: each variant uses the same evaluator, adds no dataset or service, and needs no large refactor.

## Plan format

`ablation_plan.json`:

```json
{
  "decision": "propose_variants",
  "summary": "Two components were introduced; ablate each and compare with uniform spacing.",
  "variants": [
    {
      "variant_id": "ablation_no_endpoints",
      "title": "Grid without endpoints",
      "kind": "ablation",
      "hypothesis": "Excluding the endpoints narrows every gap.",
      "target_components": ["endpoint placement"],
      "implementation_plan": ["place points at (i + 0.5) / n"],
      "expected_effect": "lower combined_score"
    }
  ]
}
```

Use `"decision": "no_relevant_variants"` with an empty list when no comparison would be meaningful.

## Ablations

- Remove or disable one introduced mechanism. Keep all unrelated logic byte-for-byte.
- Name them `ablation_no_<component>`.
- If removing a component also removes the thing needed to measure the result, redesign the variant. Do not patch around it in a way that changes other behaviour.
- Components interact. Single removals do not measure interactions; if the claim is about a combination, add the factorial cells (see `research-experimental-design`).

## Baselines

- Use a recognized method, not an arbitrary weakening.
- Give it the tuning effort and compute the proposed method received. State any difference.
- Name them `baseline_<method>`.

## Hypotheses

Write the expected effect before running. Afterwards state in one clause whether the measured outcome supports it. A refuted hypothesis is reported, not rewritten.

## Controls that must fail

For claims about using information (adaptivity, conditioning, retrieval), add a control that removes the information while keeping state, seed, and budget identical, such as permuted or constant input. If the control behaves like the method, the claim does not hold.
