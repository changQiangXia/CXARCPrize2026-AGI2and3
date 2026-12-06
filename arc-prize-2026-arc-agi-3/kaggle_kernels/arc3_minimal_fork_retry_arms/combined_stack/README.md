# ARC3 Minimal Arm: Fork and Retry Stack

Current P0 treatment: probe and fixed RESET exposure plus the action-8 fork and one-shot 140-action retry.

All five arm notebooks share byte-identical non-title, non-activation cells. The activation cell uses direct environment assignments; all other switches remain fixed to the minimal candidate.

| Switch | Value |
|---|---:|
| `ARC3_HP_ACTION_EFFECTS` | `0` |
| `ARC3_HP_CARRY_CHECKPOINT` | `1` |
| `ARC3_HP_CONTEXT_DRAIN` | `0` |
| `ARC3_HP_CYCLE_TRIGGER` | `0` |
| `ARC3_HP_EARLY_FORK` | `1` |
| `ARC3_HP_EARLY_FORK_ACTIONS` | `8` |
| `ARC3_HP_EARLY_FORK_RETRY` | `1` |
| `ARC3_HP_EVIDENCE` | `0` |
| `ARC3_HP_LEVEL1_RETRY` | `1` |
| `ARC3_HP_LEVEL1_RETRY_ACTIONS` | `140` |
| `ARC3_HP_MAX_CARRY_CHARS` | `250` |
| `ARC3_HP_MAX_PER_LEVEL` | `2` |
| `ARC3_HP_MAX_PROMPT_CHARS` | `3500` |
| `ARC3_HP_NEW_LEVEL` | `0` |
| `ARC3_HP_NO_PROGRESS_ACTIONS` | `1000000000` |
| `ARC3_HP_PROBE_FEEDBACK` | `1` |
| `ARC3_HP_REPEAT_ACTIONS` | `0` |
| `ARC3_HP_REPEAT_GUARD` | `0` |
| `ARC3_HYPOTHESIS_PROBE` | `1` |
| `EXPOSE_RESET` | `1` |

This is a local artifact. Do not push, run remote dev, or submit without explicit approval.
