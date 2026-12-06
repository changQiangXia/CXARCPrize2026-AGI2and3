# Experiment Card — ARC3 Adaptive Public Portfolio

- Experiment ID: `arc3_adaptive_public_impl_20261029`
- Date: `2026-10-29T00:27:13+08:00`
- Change: add bounded per-agent adaptive context/image budget to the frozen
  memory-v3 lineage and expose 34 public mechanisms through safe profiles.
- Base: scored memory-v3, public `30.23`.
- Primary future metric: completed levels with public LB as the noisy external
  anchor.
- MDE for the first scored comparison: `+0.5` public score and no level-loss
  regression.
- Cost so far: local implementation and test time only.

## Variants

- `v3`: exact control;
- `adaptive_floor`: context/image budget only;
- `adaptive`: evidence-gated public mechanisms.

## Verification

- Full workspace tests: `536 passed, 6 subtests passed`.
- Focused new tests: `23 passed`.
- All three static validators pass.
- Same-source identity audit passes.
- Skill doctor: `16 PASS / 1 allowed WARN / 0 FAIL`.
- Memory-v3 request replay: 10 games, 573 requests, dynamic budget stayed
  within bounds and is capped at eight changes per level; only one prompt
  crossed the static budget. Prefix-cache hit share was `94.77%`. Image-share
  replay selected a scale below 10 in two games and 92 turns, but historical
  payloads were generated at 10x and cannot prove level preservation.
- The fixed 58k history drain was replaced by a per-agent proportional drain
  bounded to 24,576-58,368 tokens, preventing a minimum budget from dropping
  nearly half of context in one eviction.

## Decision

`keep_local_ready`; promote to remote dev only after explicit approval.

## Kill / Revert

- Revert to `v3` on any stable-game level loss, two-level loss, unexpected
  circuit-breaker fallback, missing adaptive telemetry, or budget/image bound
  violation.
- If the adaptive-floor arm is healthy but shows no direction after matched
  passes, keep the v3 control and stop adding context policies.

No remote dev, scoring submission, or score claim was made.
