# ARC-AGI-3 Score-First Candidate Plan

Recorded:

- UTC: `2026-10-24T19:43:12Z`
- UTC+8: `2026-10-25T03:43:12+08:00`

This document supersedes any interpretation that treats serving speed, action
count, or local operator match as the primary objective. The current candidate's
speed is already acceptable. The primary objective is to increase expected
hidden RHAE by completing more levels without introducing a coverage, timeout,
or artifact regression.

No Kaggle dev run, kernel push, or competition submission is authorized by this
document.

## Current fact base

- Scored control: submission `57567132`, public score `30.23`, rank `650/4770`.
- Nearest public milestones: top-10% `30.89`, top-5% `32.21`.
- RHAE gives zero to every unfinished level. The score then weights deeper
  levels more heavily and applies a squared action-efficiency term only after a
  level is completed.
- `candidate_duck_memory_hypothesis_probe` is locally ready, but it has no
  matched remote control/treatment result. Its canonical-state and action-match
  audits select better probes; they do not demonstrate extra level completion.
- Public controlled harness work reports a more important failure mode: stuck
  and successful passes often reach the same states, diverge within the first
  few moves of a level, and the stuck pass has often already tried the decisive
  action type. Repetition, stalled levels, and move counts become reliable only
  after most of the useful budget has already been spent.
- I replayed the 25 local pass-0 Tufa trajectories with the production cycle
  detector. Completed levels continued the same action after `8/8` detected
  persistent cycles; incomplete levels continued it after `18/24`. A generic
  "break every detected cycle" rule is therefore not a credible headline score
  mechanism.
- Almost all accessible high public notebooks are copies or small forks of the
  same Franzen/Duck/Qwen serving stack. Adding another generic memory or prompt
  layer without a paired completion gain is not a score strategy.
- A public source-level review found the base already contains Action7/UNDO,
  animation/diff support, persistent functions, stale/no-op guards, and the
  priority scheduler. These cannot be counted again as new candidate gains.

## Candidate decision

### 1. H14 hypothesis probe: keep as a screening branch

Continue only as a matched A/B screen against the frozen memory control.

Promotion is based on score outcomes:

- at least `+1.0` mean paired RHAE;
- at least `+2` net completed levels;
- no level-1 coverage regression;
- no game losing two or more levels;
- game-cluster paired bootstrap lower bound above zero;
- zero timeout, schema, or artifact regressions.

A higher canonical-state hit rate, lower action count, or lower latency without
those completion outcomes is recorded as a null result and does not justify a
competition submission.

### 2. Main next mechanism: early goal-hypothesis adjudication

The next code-level mechanism should target the first few decisions of a level,
where public controlled evidence places the principal failure mode.

The intended intervention is a narrow checkpoint:

- after the first visible level state and again only if the early action-effect
  evidence supports a real competing hypothesis;
- require two explicit, mutually exclusive goal hypotheses;
- expose the smallest visible observation that distinguishes them;
- execute one decisive action, then immediately return control to the normal
  agent loop;
- detach the old hypothesis when the observation contradicts it instead of
  carrying an early wrong goal forward.

This is materially different from H14's late context-drain, 50-action
no-progress, and repeated-cycle triggers. It is still a hypothesis: the public
controlled experiments also show that many prompt and world-model scaffolds are
ignored or score-neutral. It must therefore pass a matched completion-first A/B
before it can become a finalist.

### 3. Higher-upside route: adaptation from an existing checkpoint

If the harness-only mechanisms remain score-neutral, move the next round to
model adaptation rather than layering more prompt text.

The training target is early goal/action judgment, not reconstruction of every
optimal coordinate. The permitted design is:

- start from an existing pretrained checkpoint;
- use only legal, locally available/public trajectories;
- build game-disjoint training and validation splits;
- prefer state-matched success/failure contrast pairs over successful-only
  action imitation;
- include probes, contradictions, recovery, and a range of non-optimal states;
- train serially, with one job at a time;
- export a fixed adapter or merged checkpoint before evaluation.

This route is supported by a public self-report that reject-sampled LoRA on the
agent's own successful trajectories produced a measurable leaderboard lift.
That evidence is author-reported, not independently reproduced, and the
successful-only optimal-route dataset has no recovery demonstrations. The data
construction and game-disjoint holdout are therefore part of the experiment,
not optional cleanup.

## Rejected or deferred

- Generic cycle breaking: rejected as the headline mechanism because completed
  trajectories also continue through repeated interior states.
- `MULTIMODAL_UPSCALE=4`: deferred. It is primarily a token/throughput branch
  and has no established completion gain.
- Mandatory prediction grammar: deferred. It adds a model-compliance surface
  and has not demonstrated additional completed levels.
- Learned click-rank promotion: rejected. Leave-one-game-out top-1 was `15.4%`
  versus `32.0%` for the production fallback.
- Game-ID or public-coordinate special cases: not admissible as a generic
  candidate without a rules review and game-disjoint evidence.

## Local execution order

1. Completed: replay 500 public first-level histories through the exact public
   engines. The audit is in `research/ARC3_STATE_ALIGNMENT_AUDIT_20261025.md`.
2. Completed: across 1,176 success/failure pairs, 98.3% diverge within eight
   actions and 99.7% of failures later try a winning action type. Exact
   divergence states have only 10.3% game-level macro unanimity for the winning
   action. Do not add state lookup, action-type repetition, or another early
   fork. Continue only the already matched fork hypothesis and the separately
   tested retry arm.
   Adding the prior four actions raises pair-level unanimous winner support
   only to 38.9%, so a state-plus-history dictionary is still too ambiguous.
   Strict filtering leaves only 104 context preference pairs across 10 games,
   concentrated in three games; do not start preference fine-tuning yet.
3. Build the early-goal checkpoint behind an off/on switch and replay it on
   recorded trajectories to prove adoption and bounded prompt growth.
4. Evaluate H14 and the early-goal branch only through paired panels. Use four
   passes for screening and eight passes for a serious finalist.
5. If neither produces a completion gain, use the aligned states to construct
   game-disjoint contrastive SFT/LoRA data. Do not train on winning-only paths.

## Non-negotiable gates

- No Kaggle polling while waiting; a future remote check should be at least
  `300` seconds apart.
- No remote dev without explicit approval.
- No competition submission without separate explicit approval.
- No parallel training.
- No candidate promotion based on speed, token reduction, or local action
  similarity alone.

## Evidence sources

- `research/experiments/H14_HYPOTHESIS_PROBE.md`
- `research/SUBMISSION_57567132_ANALYSIS.md`
- `research/PUBLIC_EVALUATION_RESEARCH.md`
- `research/PRVSIYAN_ACTION7_SHADOW_AUDIT_20261024.md`
- `research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md`
- `research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.md`
- Kaggle discussion `743723`, "Harness or model? Notes from a week of
  controlled harness experiments".
- Kaggle discussion `739047`, open-sourced winning trajectories and a pilot
  LoRA for the Duck harness.
- Local `external/tufa_duck_example_run/events/*_p0_events.jsonl`.
