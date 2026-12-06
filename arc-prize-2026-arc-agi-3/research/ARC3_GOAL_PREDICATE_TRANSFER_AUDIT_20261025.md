# ARC3 Goal Predicate Prefix-Transfer Audit

Recorded:

- UTC: `2026-10-25T08:18:33Z`
- UTC+8: `2026-10-25T16:18:33+08:00`

Revision: `3`.

Revision 1 deduplicated predicates by their prediction vector. Every
history-perfect predicate necessarily has the same training prediction vector,
so that deduplication hid extrapolation choices. Revision 2 enumerates
structural threshold representatives: lower interval edge, midpoint, and upper
interval edge.

Revision 3 adds game-cluster bootstrap and negative-support stratification.
It also rejects the mechanism-similarity gate after a no-target-leakage
normalization reversed its apparent signal.

## Question

If a goal predicate exactly matches all previously observed transitions, is
that agreement enough to trust it on the next level?

The goal-predicate candidate initially marked a predicate ready after one
observed boundary. This audit tests that gate before any online experiment.

## Method

Source: 25 exact public optimal routes from:

`external/maoxin123_arc3_25_optimal`

Replay:

- `5,502` pre-action frames;
- `183` real level boundaries;
- 25 games;
- zero replay errors.

For each target level after level 1:

1. train only on frames from earlier levels in the same game;
2. require at least one prior boundary and two prior negatives;
3. enumerate structural one-feature threshold representatives that exactly
   separate every prior boundary from every prior negative;
4. apply those predicates, without refitting, to the next level;
5. require an exact match on that target level's single real boundary and all
   its negatives.

The candidate family is deliberately simple and auditable: `feature >= t` or
`feature <= t` over the 37 existing static frame features.

This is not a test of model-authored predicates. It measures whether exact
agreement on a short observed history is, by itself, a sufficient transfer
gate.

## Coverage

| Quantity | Result |
|---|---:|
| eligible later-level targets | `158` |
| targets with at least one history-perfect threshold predicate | `34` |
| target coverage | `21.52%` |
| total history-perfect structural candidates | `450` |

Most eligible targets had no single-threshold predicate that fit even the
already observed history. This reinforces the earlier result that generic
static visual conditions are weak.

## Transfer by boundary support

| Prior observed boundaries | Targets with candidates | Candidates | Future-exact candidates | Target levels with any exact |
|---:|---:|---:|---:|---:|
| `1` | `22` | `378` | `12` (`3.2%`) | `2/22` |
| `2+` | `12` | `72` | `64` (`88.9%`) | `10/12` |

Game-cluster bootstrap (`10,000` resamples) shows the uncertainty caused by
game concentration:

| Group | Games | Point | 95% CI |
|---|---:|---:|---:|
| one boundary | `22` | `3.2%` | `[0.0%, 9.2%]` |
| two or more | `3` | `88.9%` | `[0.0%, 100%]` |

Negative support adds another useful separation inside the `2+` group:

| Prior negatives | Targets | Candidates | Future-exact |
|---:|---:|---:|---:|
| `<= 10` | `1` | `3` | `0` (`0.0%`) |
| `> 10` | `11` | `69` | `64` (`92.8%`) |

For the joint `2+` and `>10` negative gate, the point estimate is `92.8%`
with a game-cluster bootstrap 95% CI of `[66.7%, 100%]`, based on only two
games (`ls20`, `sb26`). The gate is retained as a conservative risk control;
it is not evidence of broad cross-game effectiveness.

The two-boundary opportunity is not itself scarce. All 25 public games have
6-10 levels; `133/158 = 84.2%` of later-level targets contain at least two
prior boundaries.

What is scarce is a simple history-perfect predicate:

| Prior boundaries | Eligible targets | Targets with a candidate | Coverage |
|---:|---:|---:|---:|
| `1` | `25` | `22` | `88.0%` |
| `2+` | `133` | `12` | `9.0%` |

Thus the double-boundary gate retains opportunity, but the current
one-feature threshold family cannot exploit most of it. Better predicate
synthesis must come from model-visible semantics, not a broader blind
threshold search.

The one-boundary result remains strongly negative after the correction:

```text
378 structural predicates fit the complete observed prefix
12/378 remained exact on the next observed level
only 2/22 target levels had any future-exact predicate
```

All `10/12` successful two-or-more-boundary target levels came from only
`ls20` and `sb26`. The result therefore does not establish a cross-game
mechanism. It does provide enough evidence to stop treating one-boundary
agreement as planning-ready.

## Mechanism-similarity gate: rejected

A preliminary globally standardized comparison suggested that visual
mechanism similarity might separate successful and failed cross-level
predicates. That signal did not survive a no-target-leakage normalization:

- normalize each target using only its prior-level frames;
- compare target and prior level centroids;
- evaluate candidate transfer.

For the `2+` boundary group, mean cosine was `-0.382` on successful targets and
`-0.089` on failures, the opposite of the preliminary direction. A
`cosine >= 0.5` gate retained `0/12` eligible target levels.

Decision: `reject_mechanism_similarity_gate`. The preliminary signal was
normalization-sensitive and too game-concentrated. No similarity gate is added
to the candidate.

## Decision

Change the default readiness gate from:

```text
one boundary + two negatives
```

to:

```text
two boundaries + ten negatives
```

`min_boundaries` remains an explicit verifier argument for controlled
diagnostics, but the score-bearing candidate hard-clamps boundaries at `2` and
negatives at `10`.

The candidate remains:

`local_ready_unmeasured`

It is not promoted, combined with top3/R100/phase-failure, pushed, submitted,
or run online.

## Limitations

- The predicate family is static threshold logic, not natural-language or
  model-authored goal logic.
- The public routes are development evidence, not hidden games.
- Successful `2+` support is concentrated in two games.
- Exact observed-history matching does not establish current-goal truth or
  score.
- This audit cannot estimate complete-game RHAE.
- The mechanism-similarity analysis is descriptive and rejects the proposed
  gate; it is not used for readiness.

## Artifacts

- `src/audit_arc3_goal_predicate_prefix.py`
- `tests/test_audit_arc3_goal_predicate_prefix.py`
- `research/ARC3_GOAL_PREDICATE_PREFIX_AUDIT.json`
