# ARC2 hidden-test-matched local evaluation

Recorded:

- UTC: `2026-10-31T23:19:51Z`
- UTC+8: `2026-11-01T07:19:51+08:00`

Status: `evaluation_upgraded_selector_still_held`

## Why the old local mean was misweighted

The public evaluation and scored test challenge files have materially different
task distributions:

| Split | Tasks | Median max train-input area | Area >= 400 | Multiple test inputs | Mean outputs/task |
| --- | ---: | ---: | ---: | ---: | ---: |
| Public training | 1,000 | `144.0` | `16.3%` | `6.9%` | `1.076` |
| Public evaluation | 120 | `400.0` | `55.8%` | `40.8%` | `1.433` |
| Scored test challenge | 240 | `168.5` | `18.8%` | `7.1%` | `1.079` |

An unweighted score on the 120-task evaluation split therefore emphasises
larger, several-output tasks much more strongly than the scored test run.

## Matched evaluation design

A regularized logistic domain classifier estimates the test/evaluation density
ratio from challenge-only task features:

- input and output areas;
- number of demonstrations and test inputs;
- number of colours and background share;
- height/width changes;
- median input dimensions.

The classifier uses no evaluation or test answers. Its odds are normalized to
120 evaluation-task units:

- regularization: `0.01`;
- effective sample size: `72.72 / 120`;
- weight range: `0.151` to `6.548`;
- sum: `120.0`.

This is a more defensible local weighting, but it remains an approximation to
the hidden distribution.

## Replay results

The incumbent is the current Koushik v1 + Astra public candidate.

| Selector | Uniform score | Uniform delta | Matched score | Matched delta | Changed | Public loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | `27.778` | `0.000` | `30.789` | `0.000` | 0 | 0 |
| A/B top-3 supported by B top-2 | `28.611` | `+0.833` | `31.859` | `+1.070` | 5 | 0 |
| A/B 3-of-4 pixel supermajority | `29.861` | `+2.083` | `32.479` | `+1.690` | 33 | 0 |

The deployable A/B top-3 rule recovers only `800d221b_0` and has one correct
replacement among five changes. Its positive effect is concentrated in one
task-disjoint fold.

The pixel supermajority recovers:

```text
7ed72f31_0
800d221b_0
b5ca7ac4_0
```

but changes 33 outputs, only three of which are known correct. Its replacement
precision is `9.1%`.

Independent transformed and targeted panels did not add a recoverable answer:

- transformed support: A/B rule was inert;
- targeted seed X: inert;
- targeted seed Y: one wrong replacement, no exact gain, no exact loss.

## Decision

Keep both selectors held. Do not promote either as a standalone new candidate.

The weighted analysis improves how future mechanisms are judged, but it does
not turn a concentrated three-output public gain into hidden-transfer evidence.
Candidate-generation changes remain higher priority than another selector
threshold.

## Evidence

- module: `src/arc2_test_matched_weights.py`
- audit: `src/audit_arc2_test_matched.py`
- tests: `tests/test_arc2_test_matched_weights.py`,
  `tests/test_audit_arc2_test_matched.py`
- machine report: `research/ARC2_TEST_MATCHED_AUDIT_20261101.json`
- public discussion:
  `https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-2/discussions/745846`
