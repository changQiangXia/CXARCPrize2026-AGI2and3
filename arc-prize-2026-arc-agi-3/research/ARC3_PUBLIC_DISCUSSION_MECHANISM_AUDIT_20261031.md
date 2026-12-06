# ARC3 public discussion mechanism audit

Recorded:

- UTC: `2026-10-30T22:35:00Z`
- UTC+8: `2026-10-31T06:35:00+08:00`

## Scope

One bounded read-only query over the cached NVIDIA Kaggle discussion database:

- competition: `arc-prize-2026-arc-agi-3`;
- 151 discussions cached through `2026-10-29`;
- search terms focused on `plan` and `score`;
- no competition-state polling and no Kaggle writes.

## Findings that change decisions

### 1. Most harness layers do not survive matched testing

Discussion `743723`, "Harness or model? Notes from a week of controlled harness
experiments", reports:

- repeated runs of identical builds have a wide score spread;
- per-game outcomes are close to bimodal;
- consensus between sampled answers, reasoning-discipline text, high-resolution
  images, and an executable world model mostly scored at or below baseline;
- the model largely ignored the executable world-model scaffold;
- an unused scaffold measures instruction presence, not the method;
- stuck and successful runs often pass through the same early states; failure
  is mainly an early goal-judgment error rather than action-space coverage.

Implication: do not stack plausible prompt/tool layers merely because they are
available. A remote dev transcript must show mechanism activation before any
score attribution.

### 2. Animation and auxiliary tools had weak or null score effects

Discussion `734369`, "Write Up: Taaf Anim Agent", reports:

- animation metadata and a callable timeline tool;
- the model voluntarily used the tool, but only `2/181` calls landed on a
  genuinely informative animation;
- public matched score change was `+1.4%` with `p=0.92`;
- turns became `17%` more token-expensive, reducing actions under a wall-clock
  budget;
- the hard no-op guard looked weaker once wall-clock rather than action count
  was recognized as the real constraint.

Discussion `746295`, "Lexicon view", reports no visible score effect in a
matched run despite high object-name and world-size reconstruction quality.

Implication: a richer observation or helper is not enough. It must be used at
the right moment and must improve whole-game progress enough to offset token
cost.

### 3. The official winner warns that handcrafted tools can hinder the model

Discussion `717133`, the Tufa Labs winning write-up, states that better base
models and multimodality drove improvements, while handcrafted game-specific
tools sometimes reduced the model's creative problem solving.

Implication: retain the lightweight model-driven Duck/AGI Boys base. Keep the
tree intervention narrow and action-grounded.

## Ranking consequence

1. `arc3_agi_boys_tree_effect_safe_arbiter` remains preferred.
   - It changes one primitive action before execution.
   - Its telemetry directly records high-confidence and repeat-no-op overrides.
   - The local matched proxy has positive bootstrap lower bound and zero game
     losses across multiple checkpoints.
2. Checked-plan soft hint is shadow-only.
3. Checked-plan helper is shadow-only and lower priority than the soft hint.
   - The helper is executable and locally verified.
   - The public discussion evidence says model non-use is a first-class failure.
   - Promotion requires transcript evidence that `checked_plan` was actually
     called at informative moments, not just that the symbol exists.

## Measurement warning

The public controlled experiment reinforces that one full-game dev pass cannot
resolve a roughly one-point score difference against a baseline with larger
run-to-run variance. For the safe arbiter:

- require integration and telemetry first;
- compare full wins and per-game level losses before mean score;
- treat a small mean-score difference alone as inconclusive;
- do not stack the checked-plan treatments into a first scoring candidate.

## Sources

- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/743723
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/734369
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/746295
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/717133
