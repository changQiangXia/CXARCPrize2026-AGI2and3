# ARC2 exact-rules safe overlay replay

Recorded:

- UTC: `2026-10-31T23:36:45Z`
- UTC+8: `2026-11-01T07:36:45+08:00`

Status: `integration_pass_but_not_promoted_after_matched_panel`

## What was replayed

The exact-rule safe candidate's finalizer was extracted from the generated
notebook and run locally over the complete public-evaluation candidate archive.
The replay exercised:

1. the existing decoder and submission assembly;
2. the Astra expert;
3. the exact-rule CPU overlay;
4. grid, key-count and `attempt_1` guards.

No model inference or TTT was required.

## Result

- output keys: `172`;
- candidate-bearing outputs before fallback: `164`;
- pre-overlay submission SHA-256:
  `cc96029f0cd81bd80f4b464fe4b04560361ece23fadf7893c5ccfd57ca615fc4`;
- post-overlay submission SHA-256:
  `cc96029f0cd81bd80f4b464fe4b04560361ece23fadf7893c5ccfd57ca615fc4`;
- exact-rule activations: `0`;
- rule errors: `0`;
- pre/post submission equal: `true`;
- `attempt_1` unchanged: `true`.

The runner's local benchmark for that candidate archive reported `33.8333`.
That number belongs to the existing Astra candidate pool, not to a measured
gain from the exact-rule overlay.

## Placeholder and public-evaluation checks

- public-evaluation exact-rule activations: `0`;
- public test placeholder: `68` unambiguous rule outputs;
- public training-label replay: `68/68` exact, precision `1.0`;
- ambiguous exact-rule groups: `0`;
- the one `near2:` transform is excluded.

The local `arc-agi_test_challenges.json` is a public training-task placeholder;
its 68/68 result validates rule execution and precision, not hidden-test
coverage.

## Expanded exact-rule audit

The same exact-only execution was replayed on full public splits:

| Split | Tasks | Outputs | Unambiguous rule outputs | Correct | Precision |
| --- | ---: | ---: | ---: | ---: | ---: |
| ARC training | 1,000 | 1,076 | 310 | 310 | `1.0` |
| ARC-AGI-2 public evaluation | 120 | 172 | 0 | n/a | n/a |
| Local test placeholder | 240 | 259 | 68 | 68 | `1.0` |

This establishes that the implementation is precise on the public corpora and
that it is completely inert on the unusually large/multi-output public
evaluation split. The rule portfolio is task-general code, but many rules were
derived from the public ARC corpus, so the 310/310 result is not an unbiased
estimate of hidden-test coverage.

Because the scored candidate only uses a rule to fill a duplicate or literal
`[[0]]` slot, an incorrect rule can add a wrong second attempt but cannot remove
the incumbent `attempt_1`. The deployment gate is therefore precision and
activation, not a claimed local score gain.

Expanded evidence:

- `research/ARC2_EXACT_RULE_TRAINING_COVERAGE_20261101.json`
- `research/ARC2_EXACT_RULE_EVALUATION_COVERAGE_20261101.json`

## Candidate

`kaggle_kernels/candidate_arc2_koushik_v1_exact_rules_safe/`

- kernel:
  `intoxicatinglips/arc2-koushik-v1-exact-rules-safe`
- notebook SHA-256:
  `23ed929a6093e389a27eb9fb660ac1dd89328f1fa915d5e4b2051a231e605f7e`
- static validator: `17/17` checks passed;
- overlay unit tests: `3/3` passed;
- complete local suite: `122 passed`;
- push/dev/scoring authorization: closed.

## Evidence

- candidate validator:
  `research/ARC2_KOUSHI_V1_EXACT_RULES_SAFE_VALIDATION.json`
- rule coverage:
  `research/ARC2_EXACT_RULE_TEST_COVERAGE_20261101.json`
- replay files:
  `research/exact_rules_safe_replay_full_20261101/`

## Matched-panel supersession

A preregistered eight-task Qwen/Astra panel subsequently showed that all eight
rule predictions were already present among Qwen's attempts. The safe overlay
activated `0/8` and gained `0`. The candidate is retained as an audited
artifact but withdrawn from dev promotion.

Decision:
`research/ARC2_EXACT_RULE_QWEN_PANEL_DECISION_20261101.md`.
