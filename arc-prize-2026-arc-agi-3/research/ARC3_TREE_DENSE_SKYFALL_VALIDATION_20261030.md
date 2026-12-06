# ARC3 tree advisor dense Skyfall validation

Recorded:

- UTC: `2026-10-30T13:26:15Z`
- UTC+8: `2026-10-30T21:26:15+08:00`

## Purpose

The earlier no-training Skyfall holdout had only 23 eligible states from 4
generated games. This audit increases checkpoint coverage while preserving the
rule that generated games are evaluation-only.

The source panel is the Apache-2.0 Skyfall repository at commit
`ac03407fdf00d5fc5df674bfd13547b24f4813d6`. The dense build examined all
`2,255` nonterminal trajectory prefixes and retained `216` states with one to
three immediately effective primitive actions. It produced zero probe errors.

This is still only immediate board-change evidence, not complete-game RHAE.

## Candidate result

The deployed v4 tree was evaluated before inspecting alternatives:

| Metric | v4 |
|---|---:|
| Eligible states | 216 |
| State-weighted top-one | 95.83% |
| State-weighted top-two recall | 97.69% |
| Game-balanced top-one | 92.68% |
| Game-balanced top-two recall | 99.23% |
| Mean game top-one excess over random | +30.77 pp |
| Game wins / ties / losses vs random | 4 / 0 / 0 |

Bootstrap intervals:

- state top-two 95% CI: `[95.37%, 99.54%]`;
- game-cluster top-two 95% CI: `[97.70%, 100%]`;
- game-cluster top-one excess 95% CI: `[+20.0 pp, +41.55 pp]`.

The pre-registered support condition was met: top-two recall exceeded 95% and
no game had top-one below random. The v4 local finalist remains unchanged.

## Model comparison

| Model | Top-one | Top-two | Game-balanced top-one | Game-balanced top-two |
|---|---:|---:|---:|---:|
| v4 | 95.83% | 97.69% | 92.68% | 99.23% |
| v5 | 95.37% | 97.22% | 89.55% | 99.08% |
| no-op weight 2 | 95.37% | 97.22% | 89.55% | 99.08% |
| no-op weight 4 | 95.37% | 97.22% | 89.55% | 99.08% |
| no-op weight 8 | 95.37% | 97.22% | 89.55% | 99.08% |
| no-op weight 16 | 93.98% | 97.22% | 80.18% | 99.08% |

The v4-minus-v5 difference is one state for both top-one and top-two. Its paired
bootstrap interval includes zero. The correct interpretation is noninferiority,
not a material v4 advantage.

## Failure structure

All five top-two misses are in `key-strip-rover`. In each case the only
effective action is `DOWN` or `DOWN/RIGHT`, while the tree ranks `UP/LEFT`
first. The recent trajectory in every miss contains a run of repeated `DOWN`
movement.

This is a useful transfer warning: pure board-level features can mistake
continued directional movement for an `UP` action, even with a high margin.
The dense states are not necessarily no-op triggers, so this does not establish
a regression in the deployed trigger domain.

The current `0.04` margin accepts `214/216` states with `97.66%` conditional
top-two recall. A higher margin does not provide a robust fix: at `0.40` it
accepts only 66 states, even though those retained states have 100% top-two
recall. Raising the gate would sacrifice activation coverage based on one
generated game. Keep `0.04`.

## Decision

- retain `arc3_tree_direction_advisor` as the local finalist;
- do not change the model, safe ranking, gate, or prompt from this evaluation;
- do not treat this as evidence of complete-game score improvement;
- request no Kaggle dev run.

## Artifacts

- `datasets/arc3_skyfall_counterfactual_direction_dense_v2/`
- `research/ARC3_TREE_DENSE_SKYFALL_V4_20261030.json`
- `research/ARC3_TREE_DENSE_SKYFALL_V5_20261030.json`
- `research/ARC3_TREE_DENSE_SKYFALL_NOOPW{2,4,8,16}_20261030.json`
- `research/ARC3_TREE_DENSE_SKYFALL_AUDIT_20261030.json`
- `research/experiments/plans/arc3_tree_dense_skyfall_ood_v2.json`

No Kaggle push, dev run, or scoring submission was performed.
