# ARC3 Safe-Arbiter Breakthrough Gate

Recorded:

- UTC: `2026-10-31T04:50:18Z`
- UTC+8: `2026-10-31T12:50:18+08:00`

## Decision

Safe-arbiter v3 remains **dev-complete but not eligible for another dev or
scoring request**. The mechanism is real and can remove a redundant action,
but the measured effect is too sparse and too small to count as the
breakthrough required by the current goal.

## Exact v3 replacements

All three runtime replacements were restored from the exact native engine:

| Game/action | Requested -> replacement | Same-suffix result | Logical recovery |
|---|---|---|---|
| `sc25`/2 | `UP -> RIGHT` | converged at horizon 1 | both branches rejoin within 2 extra actions |
| `ar25`/22 | `SPACE -> RIGHT` | requested stayed at 1 level; replacement reached 6 | both branches rejoin within 2 extra actions |
| `sc25`/54 | `LEFT -> UP` | converged at horizon 4 | both branches rejoin within 2 extra actions |

The `ar25` difference under the recorded suffix is real but policy-biased:
that suffix was generated after `RIGHT`. The two-step logical-rejoin audit
shows the first action did not create an irreversible capability difference.

Artifacts:

- `research/ARC3_SAFE_ARBITER_V3_REPLACEMENT_FORK_AUDIT_20261031.md`
- `research/ARC3_SAFE_ARBITER_V3_REPLACEMENT_FORK_AUDIT_20261031.json`

## History-wide opportunity scan

The scan covered all 231 archived ARC3 event files currently available:

- 19 public games;
- 31,902 recorded actions;
- 13 states met the strict production conditions:
  advisor triggered, margin `>= 0.25`, primitive single action, and a
  different production fallback;
- all 13 states were in `ar25` level 2.

One of the 13 is the already-exercised v3 `SPACE -> RIGHT` replacement. The
other 12 were replayed as counterfactual forks:

- recorded branch: model requested `UP`;
- treatment branch: production fallback `RIGHT`;
- all 12 treatments are exact one-action shortcuts:
  `UP` followed by `RIGHT` reaches the same durable state as `RIGHT` alone;
- therefore the fallback removes one redundant action, but does not change
  the eventual state.

Strict opportunity prevalence is `13 / 31,902 = 0.041%` of actions. Even if
every opportunity saved one action, the aggregate action reduction is at most
`0.041%`. This is too small to justify another online slot.

Artifacts:

- `research/ARC3_SAFE_ARBITER_MINED_REPLACEMENT_FORKS_20261031.md`
- `research/ARC3_SAFE_ARBITER_MINED_REPLACEMENT_FORKS_20261031.json`
- `configs/arc3_safe_arbiter_mining_cases.json`

## Branch-independent surrogate

The local Qwen3-1.7B LoRA was used as a shared on-policy continuation model
for the three v3 forks. It ties all three branches at the 32-step horizon.
The surrogate immediately collapses into repeating its last action, so the tie
does not support either mechanism and is not a production-model result.

Artifacts:

- `research/ARC3_SAFE_ARBITER_QWEN_BRANCH_POLICY_20261031.md`
- `research/ARC3_SAFE_ARBITER_QWEN_BRANCH_POLICY_20261031.json`

## Public-intel update

One bounded read-only refresh found:

| Kernel | Verified public score |
|---|---:|
| `heliosli/try-merging-it-you-might-get-lucky-and-win-gold` | 32.60 |
| `vickyfym/arc-agi-3-lalalia-final` | 33.94 |
| AGI Boys v83 historical best | **35.35** |

The exact-score enumeration timed out once and was not retried. These checks
therefore do not prove there is no newer higher-scoring public notebook. They
do confirm that the known AGI Boys v83 anchor remains stronger than the two
recent high-vote alternatives checked.

The `vickyfym` source explicitly reports that prompt compaction and changing
from 10 to 12 streams were neutral on public games but cost about `7–8` hidden
points. This reinforces a conservative base policy.

## Verification

- full isolated project suite:
  `740 passed, 6 subtests passed` in the Python 3.12 Kaggle environment;
- all three audit JSON reports parse successfully;
- no local audit or model-inference process remains running;
- no Kaggle push, dev, or scoring action was made during this audit.

## What must change before dev

A future request should require all of the following:

1. a mechanism that activates on substantially more than `0.04%` of actions,
   or a scheduler/context change with a measured whole-game wall-clock effect;
2. an exact matched control and more than one stage/pass;
3. a game-level win/non-loss result, not a small mean-score difference;
4. evidence that the production model reacts to the mechanism;
5. no regression on the exact `35.35`-lineage AGI Boys control.

Small local guards, additional prompt helpers, and immediate-effect-only
arbiters do not meet this gate.
