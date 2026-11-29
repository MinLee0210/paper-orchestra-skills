# claims_grounding.json

The writer keeps this file at the project root and updates it with every revision. Its main job is to show where computed numbers come from.

```json
{
  "claims": [
    {
      "claim": "The method improves on the fixed window by 11.4 exact-match points on CopyLong.",
      "values": [{"value": "11.4", "derivation": "69.8 - 58.4"}],
      "source": "experimental_log.md, Main results",
      "citation_keys": []
    },
    {
      "claim": "Exact match rises by 19.5% relative to the fixed window.",
      "values": [{"value": "19.5", "derivation": "(69.8 - 58.4) / 58.4 * 100"}],
      "source": "experimental_log.md, Main results"
    }
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `claim` | yes | the sentence or statement, in words |
| `values` | no | derived numbers in that claim |
| `values[].value` | yes | the number exactly as printed, as a string, without `%` |
| `values[].derivation` | yes | arithmetic over source values |
| `source` | recommended | where in the log or idea file a reader can look |
| `citation_keys` | no | keys that must exist in `citation_map.json` |

## Derivations

- Operators: `+ - * / **`, parentheses, `abs(x)`, and `mean(a, b, ...)`.
- Every number must appear in a source file. The only free constants are `1` and `100`.
- The result is compared by magnitude and rounded to the printed precision.
- Use operands at the precision the log records them.

Pick operands for their meaning. A derivation that reaches the right result from unrelated numbers passes the script and must fail the audit.

## Which claims to list

Every derived number must be listed. Also list the claims that carry the argument, such as the headline result, each comparison against a baseline, and each ablation conclusion, even when their numbers are copied directly. The auditor reads this list first.
