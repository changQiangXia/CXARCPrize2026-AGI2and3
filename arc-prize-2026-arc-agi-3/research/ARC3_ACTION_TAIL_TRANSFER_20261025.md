# ARC3 Cross-Level Action-Tail Transfer Audit

Recorded:

- UTC: `2026-10-25T07:29:00Z`
- UTC+8: `2026-10-25T15:29:00+08:00`
- Finalized UTC: `2026-10-25T07:43:41Z`

## Question

Does solved-level memory's winning action tail transfer to the next level as a
useful candidate prior, or only add stale action bias?

## Method

Source: 25 verified public optimal routes, replayed against their exact bundled
engines.

- `183` level starts;
- `158` non-initial transitions with a previous level;
- `95` transitions whose verified first action is directly represented by a
  current control action;
- zero replay errors.

For each level start, the audit compared:

- repeat the previous level's last action;
- action frequency in the previous level's last 30 actions;
- action frequency across all earlier levels;
- random control-action expectation;
- the verified route's first action as an oracle reference.

It also branched every legal control action from the exact level-start state and
classified the immediate effect. This is not a goal-progress or RHAE estimate.

## Results

### Control-leading route-first matching

The `95` control-leading transitions:

| Policy | Exact route-first top1 | Route-first in top3 |
|---|---:|---:|
| random control | `23.86%` | not applicable |
| repeat previous last | `28.42%` | `28.42%` |
| previous-level tail frequency | `26.32%` | `74.74%` |
| all-history frequency | `40.00%` | `80.00%` |

Top1 transfer is weak. Top3 recall is materially stronger, especially when all
earlier levels contribute rather than only the immediately previous level.

### Support gate

All-history top3 recall on control-leading transitions:

| Minimum prior controls | Eligible transitions | Games | Top3 recall |
|---:|---:|---:|---:|
| 20 | 76 | 16 | `80.3%` |
| 30 | 71 | 16 | `81.7%` |
| 40 | 65 | 15 | `83.1%` |
| 60 | 55 | 14 | `85.5%` |
| 100 | 37 | 13 | `83.8%` |

The generated candidate uses a 30-control gate. It avoids injecting a prior
from only one short level while retaining 16 of the 17 games with
control-leading transitions.

Per-game ungated-vs-gated comparison:

| Gate | Coverage | Games | Recall W/T/L | Effect W/T/L | Mean recall delta | Mean effect delta |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | `80.0%` | 16 | `4/9/3` | `5/11/0` | `+2.16pp` | `+5.61pp` |
| 30 | `74.7%` | 16 | `6/8/2` | `5/11/0` | `+3.66pp` | `+5.70pp` |
| 40 | `68.4%` | 15 | `7/7/1` | `4/11/0` | `+6.02pp` | `+2.75pp` |
| 60 | `57.9%` | 14 | `8/5/1` | `3/9/2` | `+10.97pp` | `+1.51pp` |

The 30 gate is not driven by one large game: recall improves in six games and
immediate effect never regresses in the per-game comparison. This remains a
route proxy.

### Exploratory agreement analysis

Among the 71 transitions passing the 30-control gate:

| Previous-tail/all-history top3 overlap | Transitions | Games | All-history top3 recall |
|---:|---:|---:|---:|
| 1 | 2 | 2 | `50.0%` |
| 2 | 33 | 14 | `78.8%` |
| 3 | 36 | 15 | `86.1%` |

Full agreement is suggestive, but this split is post hoc and leaves only 36
transitions. It is **not** adopted as a candidate gate without a separate
game-held-out confirmation.

### Immediate effect

Across all `158` transitions:

| Policy | Immediate gameplay-change rate |
|---|---:|
| random single control | `53.15%` |
| previous-tail frequency top1 | `55.70%` |
| all-history frequency top1 | `56.96%` |
| previous-tail top3, any effective | `65.82%` |

Previous-tail top1 minus random is `+2.54` percentage points, with a
game-cluster bootstrap lower bound of `+0.61`. This supports a compact candidate
prior, not a hard action rule. The top3 "any effective" rate uses three chances
and is not comparable to a one-action random baseline.

## Decision

`candidate_set_prior_only`.

- Do not force the most frequent remembered action as an action command.
- Preserve action history as a small top3 candidate prior.
- Prefer all earlier successful levels when building that candidate set; the
  all-history top1/top3 rates exceeded previous-tail-only rates.
- Keep the full raw sequence only as supporting evidence, not as a directive.
- Rule text remains model-interpretable only. This audit cannot establish that
  natural-language rules transfer across levels.

The next candidate experiment should compare raw action-tail memory against a
structured `top3 action prior + supporting tail` representation. It still needs
paired model evaluation; no hidden-score gain is established.

Generated local candidate:

`kaggle_kernels/candidate_duck_memory_top3prior_fork_retry_frontier_epistemic_lean/`

It adds a bounded `evidence, not command` top3 line while retaining raw action
tails. The matched control is `ARC3_SLM_ACTION_PRIOR=0`; the treatment is
`ARC3_SLM_ACTION_PRIOR=1` with
`ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS=30`.

Minimal P0 follow-up:

`kaggle_kernels/arc3_p0_top3_arms/`

This pair removes the frontier/epistemic confound. Both arms use the same
patched solved-memory and retry-only settings; only the action-prior switch
differs. The treatment prints an `action_prior active` telemetry line only
when a nonempty prior is actually rendered. See
`research/experiments/P0_TOP3_MINIMAL_ARMS.md`.

Pass-0 adoption audit (`research/ARC3_TOP3_PASS0_ADOPTION_20261025.md`):

- 30-gate injections: `7/42` level starts, `5/25` games;
- control-leading first actions: `6`;
- top3 match: `5/6`; top1 match: `0/6`;
- top3 matches with immediate effect: `4/5`.

This supports candidate-set exposure concentrated on deeper levels. It does not
demonstrate adoption or causal score improvement.

Artifacts:

- `research/ARC3_ACTION_TAIL_TRANSFER.json`
- `src/audit_arc3_action_tail_transfer.py`
- `tests/test_audit_arc3_action_tail_transfer.py`
- `research/ARC3_TOP3_PRIOR_CANDIDATE_READINESS.json`
- `research/ARC3_TOP3_PRIOR_VALIDATION.json`
- `research/ARC3_TOP3_PASS0_ADOPTION.json`
- `research/DEV_REQUEST_TOP3_PRIOR.md`

No kernel push, remote dev, submission, polling, or training is included.

## Short-prefix follow-up

Recorded UTC: `2026-10-25T08:36:48Z`.

Prefix5 and prefix10 frequency policies were tested against all-history
frequency. Prefix10 raised top1 route match from `40.4%` to `43.6%`, but top3
recall stayed `80.9%`, effective-top3 coverage fell from `98.9%` to `96.8%`,
and the game-cluster top1 delta 95% CI crossed zero at
`[-1.67, +9.31]` points.

Decision: keep the existing all-history top3 prior. Details:

`research/ARC3_OPENING_ACTION_TRANSFER_20261025.md`
