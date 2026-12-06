# ARC3 Qwen Behavioral Effect Audit

- Exact accepted decisions: `13`
- Accepted with control state: `6`
- Comparable accepted: `5`
- Same first action as control: `5`
- Followed recommendations: `4`
- Followed but already control's first action: `4`
- Causal action divergences: `0`

| Artifact | Game | Recommendation | Control first | V7 first | Followed |
|---:|---|---|---|---|---|
| 1 | `tu93` | `UP` | `UP` | `UP` | true |
| 3 | `sb26` | `SPACE` | `-` | `MOUSE(ROW=29, COL=34)` | false |
| 5 | `sb26` | `SPACE` | `-` | `MOUSE(ROW=45, COL=10)` | false |
| 6 | `sb26` | `SPACE` | `-` | `MOUSE(ROW=3, COL=24)` | false |
| 7 | `sb26` | `SPACE` | `-` | `MOUSE(ROW=22, COL=22)` | true |
| 8 | `sb26` | `SPACE` | `-` | `MOUSE(ROW=29, COL=35)` | false |
| 9 | `sb26` | `SPACE` | `-` | `SPACE` | true |
| 10 | `sc25` | `RIGHT` | `-` | `LEFT` | false |
| 11 | `tu93` | `UP` | `UP` | `UP` | true |
| 17 | `tu93` | `RIGHT` | `RIGHT` | `RIGHT` | true |
| 21 | `tu93` | `LEFT` | `LEFT` | `LEFT` | true |
| 24 | `tu93` | `UP` | `LEFT` | `LEFT` | false |
| 26 | `tu93` | `RIGHT` | `LEFT` | `-` | false |

H87 v7's aggregate gain cannot be attributed to the Qwen advisor from these exact-state comparisons. The safe-gate and router candidates are downgraded until a behavioral effect is observed.
