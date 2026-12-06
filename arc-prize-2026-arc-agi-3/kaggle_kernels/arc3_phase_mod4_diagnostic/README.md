# ARC3 Phase Key Diagnostic: Action Step mod 4

This private diagnostic is paired with `intoxicatinglips/arc3-phase-guard-retry-on`. It changes only the phase-failure key from the previous three action/effect transitions to the level-local action step modulo 4. Probe, RESET exposure, level-1 retry at 140 actions, the one-observation override, and all other guard settings remain fixed.

| Setting | Control | Diagnostic |
|---|---:|---:|
| Phase failure guard | `1` | `1` |
| Key mode | context-3 | action mod 4 |
| Hints | `0` | `0` |
| Immediate repeat latch | `0` | `0` |
| First-action guard | `0` | `0` |

The public model panel has 394 potential actions and one known `sk48` conflict; human replay has 25 potential actions and zero conflicts. Remote execution requires explicit approval. This notebook does not submit itself.
