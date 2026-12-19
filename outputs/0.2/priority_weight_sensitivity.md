# Priority-weight sensitivity (synthetic)

Priority weights are management service scores, not money or clinical urgency.

| Scenario | Weight A | Weight B | Weight C | Objective | Accepted cohorts |
|---|---:|---:|---:|---:|---|
| Base | 10 | 1 | 2 | 12 | A=1, B=0, C=1 |
| Higher B priority | 10 | 13 | 2 | 13 | A=0, B=1, C=0 |

The optimal allocation changes because B overlaps the A/C allocation and its score rises above the alternative. This is a model sensitivity demonstration only; it does not validate any particular priority policy.
