# ARC3 P0 Top3: All-History Candidate Prior

This arm holds the scored solved-level memory, H14 probe, RESET exposure, and one-shot level-1 retry fixed. The all-history top3 control candidate prior is enabled.

| Setting | Value |
|---|---:|
| `ARC3_SLM_ACTION_PRIOR` | `1` |
| `ARC3_SLM_ACTION_PRIOR_LIMIT` | `3` |
| `ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS` | `30` |
| Level-1 retry | `1` |
| Early fork | `0` |
| Phase guard | `0` |

Remote execution requires explicit approval. This notebook does not submit itself.
