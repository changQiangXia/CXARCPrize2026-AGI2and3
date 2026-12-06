# ARC3 Candidate Portfolio Decision

Recorded: `2026-10-26T09:01:27Z`

Updated: `2026-10-26T09:55:00Z`

## Decision

The primary dev pair remains:

- control: `kaggle_kernels/arc3_agi_boys_public_control/`;
- treatment: `kaggle_kernels/candidate_duck_agi_boys_cache_safe/`.

The exact-state no-op guard is now promoted as the next matched enhancement
candidate over the revision-3 cache-safe treatment:

- control: `kaggle_kernels/candidate_duck_agi_boys_cache_safe/`;
- treatment:
  `kaggle_kernels/candidate_duck_agi_boys_cache_safe_noop_guard/`;
- single change: `ARC3_NOOP_REPEAT_GUARD=0 -> 1`.

The original public-control versus cache-safe pair remains the baseline
integration pair.

## Why

Offline replay covered:

- 111 recorded game event files;
- 15,082 action events;
- multiple model/harness versions.

With the safe public default of whole-frame state identity:

- actual interior no-op actions: 477;
- exact repeated no-op events: 1;
- potential blocked actions: 1;
- later-success conflicts: 0.

Border sensitivity:

| State identity border | Potential blocked actions | Later-success conflicts |
|---:|---:|---:|
| 0 | 1 | 0 |
| 1 | 3 | 0 |
| 2 | 6 | 0 |
| 4 | 6 | 1 |

The public report of a large no-op-guard gain does not transfer as a large
observed opportunity in our current traces. Border 2 creates only six possible
blocks across 111 game files and introduces a state-identity assumption that
the public-safe default avoids. Border 4 already has a later-success conflict.

Consequently:

1. The local trace exposure is small, so this remains an experiment rather than
   a claimed score gain.
2. The public replication and one-action override path justify promoting it
   after the two bounded memory improvements.
3. Do not make border-aware state identity the default.
4. Keep whole-frame border-0 identity for the promoted branch.
5. Keep startup hardening shared by both promoted arms.

Promotion freeze:
`research/ARC3_NOOP_GUARD_ENHANCED_FREEZE_20261026.json`.

## Claim boundary

Observed-sequence counterfactuals estimate guard exposure, not actual
complete-game gain. A blocked action changes the model's later trajectory.
No guard score claim exists.
