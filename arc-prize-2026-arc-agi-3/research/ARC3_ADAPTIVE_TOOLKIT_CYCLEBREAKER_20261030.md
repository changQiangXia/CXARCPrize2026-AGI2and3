# ARC3 adaptive toolkit + level-1 cycle breaker

Recorded:

- UTC: `2026-10-29T16:58:37Z`
- UTC+8: `2026-10-30T00:58:37+08:00`
- Competition: `arc-prize-2026-arc-agi-3`

## Why H70/H71 were insufficient

H70/H71 establish a safe experimental floor but change little of the agent's
actual problem-solving behavior. They are therefore retained only as controls,
not as the primary score candidate.

The primary treatment is H82:

- kernel: `intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker`;
- notebook SHA-256:
  `4ce0b632a8e8b19d18910e662cea6d5688e92f0256c0f8469c6bfa64a5064139`;
- bytes: `650,379`.

## H82 treatment stack

H82 preserves H71 and adds:

1. the reusable planning/verification toolkit from public kernel
   `laimerbotrolenk/lb-score-31-21`;
2. an exact whole-frame level-1 no-op cycle breaker.

The toolkit exposes eight tools inside the existing Python sandbox:

- `board` and `scene` for observation-derived component geometry;
- persistent 16 KiB JSON `notes`;
- BFS `route`;
- uniform-cost/A* `bounded_search`;
- exact XOR `solve_toggle`;
- `check_model` against recorded transitions;
- `follow_plan`, a verified executor capped at six predicted steps that stops
  on the first mismatch or terminal flag.

The cycle breaker is deliberately narrower than a generic hard loop ban:

- only exact whole-frame identity;
- only the same normalized action in the same state;
- only after that pair previously produced a visible no-op;
- RESET is excluded;
- an immediate re-issue overrides the refusal;
- level changes clear the store and gameplay changes delete stale verdicts.

## Exact public-source provenance

The best public version was archived directly as v2:

- public LB `31.21`;
- source window
  `v002__scriptVersionId-361078328`;
- notebook SHA-256:
  `7b7f3f45271cc94bc0794ae555c226d87a6d8d064cefa5379d9eed9c46039090`;
- tools source SHA-256:
  `ae8ecffb0d1d984f4b9c58b1b0ecbfdcfbfabee652899406b1e902212429441f`;
- runtime source SHA-256:
  `ef5d6d73e029cdbde45275cd9b7c49b05729ae3b67b4421e23c938551b36d767`.

The archived v2 and cached v3 notebooks have identical source strings for all
32 cells. Their public scores are `31.21` and `28.09`, respectively. The roughly
three-point gap is therefore a run-variance warning, not evidence of a source
improvement.

## Level-1 cycle-breaker evidence

All 500 Tufa histories were replayed against the exact public environments:

| Cohort | Runs | Actions | Level-1 repeated no-op | Rate | Runs exposed |
|---|---:|---:|---:|---:|---:|
| All | 500 | 68,682 | 1,885 | 2.74% | 107 |
| Positive score | 252 | 30,737 | 150 | 0.49% | 13 |
| Zero score | 248 | 37,945 | 1,735 | 4.57% | 94 |

The zero-score exposure is 9.37x the positive-cohort action rate and covers
`94/248 = 37.9%` of zero-score runs. This concentration motivates the private
mechanism.

This is exposure evidence, not causal proof of completion gain. Exact frames
can still hide timers, counters, or cooldown state; the immediate re-issue
override is the deliberate escape hatch for that case.

## Local verification

- full project regression: `650 passed, 6 subtests passed`;
- H82 package validator: 47/47 checks;
- H81 toolkit validator: 45/45 checks before the cycle-breaker layer;
- toolkit helper audit: all checks pass, including 96 exact toggle cases;
- actual patched `ToolAgent` installation: installed with eight tools;
- persistent-note cap: 16,384 bytes;
- scoring prompt occurs exactly once after toolkit installation;
- deployment metadata audit: H66-H82 all pass;
- matched-dev launcher dry-run: both arms pass, no push.

No kernel has been pushed, no remote dev has been run, and no scoring
submission has been made.

## Next matched dev

- control:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`;
- treatment:
  `intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker`;
- plan:
  `research/experiments/plans/arc3_scoring_prompt_vs_adaptive_toolkit_cyclebreaker_dev_1p.json`.

Approval phrase:

`批准 ARC3 scoring-prompt vs adaptive-toolkit-cyclebreaker matched dev，不提交`

## Promotion gate

Reject H82 if:

- the toolkit does not report `installed=true`;
- any incumbent full win becomes a non-win;
- any game loses two or more completed levels;
- level-1 guard refusal or immediate override is broken;
- startup, worker, timeout, OOM, or shared-scorecard behavior regresses.

Promotion needs a paired score/completion signal rather than a single flattering
game.
