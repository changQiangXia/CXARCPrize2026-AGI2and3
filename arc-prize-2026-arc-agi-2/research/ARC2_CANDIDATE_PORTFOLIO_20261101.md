# ARC2 candidate portfolio

Recorded:

- UTC: `2026-11-01T05:26:00Z`
- UTC+8: `2026-11-01T13:26:00+08:00`

## Update 2026-11-02 13:55 +08:00

Added a model-diversity challenger:
`kaggle_kernels/candidate_arc2_adapter_sparse_experts/`.

It combines the confirmed adapter-C diversity branch with the two sparse
attempt-2 experts. The adapter branch gained `31f7f899_0` on the 8-task pilot
and `8f3a5a89_0` on the independent 16-task panel, with zero selected losses.
The sparse experts independently gained three public-replay outputs with zero
known losses. The candidate is not remote-tested and has no scoring
authorization. See
`research/ARC2_ADAPTER_SPARSE_EXPERTS_20261102.md`.

The full local composite is
`kaggle_kernels/candidate_arc2_adapter_rule_sparse/`: adapter-C diversity plus
the exact-rule prefilter/attempt-2 overlay and both sparse experts. It is
`289,898` bytes, has notebook SHA-256
`baf97deb5aac9b2fa800e6462f099136a3d635d73e4b608227ffaa26dce2a7f2`, and
passes all construction checks. It is a high-upside challenger, not a
remote-validated finalist.

The stable-baseline composite is
`kaggle_kernels/candidate_arc2_evgen_consensus_sparse/`: exact scored Evgen
V21 plus the attempt-2 consensus gate and the same rule/sparse overlays. Its
notebook SHA-256 is
`95194e695c72024851a6ec3f684807ef67b93ea5aa99b06c0252ca7c8c02a6e2`; the
gate gained `a6f40cea_0` on the full 120-task audit with zero known losses.
This is the current local primary.

## Update 2026-11-02 13:28 +08:00

Official competition listing checked at `2026-11-02T05:36Z`:

- deadline: `2026-11-02 23:59:00Z`;
- teams: `3,595`;
- current account rank snapshot: `278`.

This leaves approximately 18 hours and makes final-candidate integration,
runtime margin and exact-rule prefilter more important than another broad
selector search.

The portfolio is now organized by evidence type:

| Tier | Candidate | Base evidence | Added deterministic coverage | Status |
|---|---|---|---|---|
| stability | `candidate_arc2_evgen_v21_sparse_experts` | scored V21 dual pass `32.64`; public range `31.81-32.64` | 76-task prefilter, 82-output rule floor, connector/code-pack | local finalist |
| upside | `candidate_arc2_koushik_object_union_connector` | Koushik public lineage, single `33.89` high draw | full rule union + connector/code-pack | local finalist |
| safe fallback | `candidate_arc2_nvarc_astra_rule` | frozen local 120-task `29.4444` | Astra/V23/rule overlays | local fallback |

Live Version 4 scored `28.47`, matching the typical local seed-0 draw rather
than the one-off `33.89`. The Evgen dual-pass candidate is therefore the more
stable base for the next scoring decision.

The sparse postprocessors add three exact public outputs with a combined
`+1.25` replay delta and zero known losses. The exact-rule layer skips 76
fully covered test-shaped tasks before GPU work after a 73-second verified
search, and restores all 82 exact outputs in the finalizer.

Two dev opportunities were used on connector-only production integration and
a `cbebaa4b` activation diagnostic. Both later reached `COMPLETE` with zero
`attempt_1` changes; connector promoted both `cbebaa4b` outputs, and all five
changed outputs were exact with zero known losses. Scoring authorization
remains closed.

## Update 2026-11-02 01:45 +08:00

Primary local finalist upgraded:

`kaggle_kernels/candidate_arc2_koushik_aggressive_object_union_skip/`

- Koushik/Astra object-union plus pre-starter rule skipping;
- 76/240 test-shaped tasks removed from the model queue;
- 82 rule-covered outputs;
- actual precompute smoke: 173 searched tasks, 9 verified entries,
  101.9s at 4 workers;
- notebook `922,935` bytes;
- static validation passed.

Deterministic CPU fallback added:

`kaggle_kernels/candidate_arc2_rule_only_object_union/`

- no model and no GPU;
- 82 exact rule-covered outputs / 76 tasks;
- runtime smoke: 240 tasks, 259 rows, 173 searched, 9 cache entries;
- notebook `843,906` bytes;
- full regression `204 passed`.

Preferred lower-risk finalist added:

`kaggle_kernels/candidate_arc2_koushik_aggressive_object_union/`

- Koushik v1 + D4 Astra + structural V23;
- exact-rule + object-remap + verified-search union;
- `attempt_1` frozen and only `attempt_2` may change;
- notebook `920,742` bytes;
- real search prefilter smoke: 67 tasks skipped, 173 searched, 9 entries;
- full regression `204 passed`.

New rule-side finalist:

`kaggle_kernels/candidate_arc2_rule_skip_object_remap_union/`

- test-shaped: `82` exact outputs / `76` tasks / floor `31.6667`;
- full training: `346` exact outputs / `328` tasks / wrong `0`;
- adds `342dd610_0` through an audited object move/recolour signature bank;
- final precompute was executed locally end-to-end: 9 verified-search
  entries, 76 skip tasks, 82 exact outputs, wrong `0`;
- corrected notebook SHA-256:
  `d1e63504b050ea9d65e94c7a133a8435ce1453fa059493c1a0f920bd7f63db59`;
- full regression: `201 passed`;
- no push, dev, scoring or upload.

Public negative results closed in this pass: demonstration-consistency
likelihood reranking, real-ARC cross-family P4 selection, the 44-primitive
symbolic fallback, stdlib depth 3 and all one-step stdlib primitives.

The three-task fill-only deep pass also closed negative: all tasks terminal,
no timeout and no loss, but zero net-new exact outputs. It remains out of the
candidate.

## Base

`ARC2 Woguoat Triple Pass Exact`

- unchanged public notebook v1;
- verified public score `31.94`;
- private/offline packaging;
- no task-ID dispatch.

## Buildable candidates

### 1. D4 Adapter Anchored Astra

Path:

`kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`

Mechanism:

- preserve the exact Qwen baseline submission;
- activate only when baseline attempt 1 equals primary A top-1;
- run adapter C only for primary outputs with at least 75% top-1 support;
- require adapter top-1 to equal the pinned primary top-1;
- allow the first lower-ranked novel adapter grid to fill attempt 2;
- run Astra last, attempt-2-only and fail-open.

Status:

- notebook and metadata statically validated;
- both known adapter gains preserved in replay;
- external source proxies have zero losses;
- D4 24-task confirmation and public-16 adapter-tail confirmation pending.

### 2. D4 Perm1 Adapter

Dataset:

`/root/arc2_artifacts/datasets/arc2_nabidnur_holdout760_d4_perm1/train.jsonl`

- same 760/240 task split as the D4 adapter;
- alternate color-permutation slot for every geometry;
- 6,080 rows;
- SHA-256
  `c45400f7383b49bc5548dec83d09ed28f25f64bf4cd780273446dd7387e43c92`;
- not trained yet.

Purpose:

- adapter diversity without changing model architecture or inference count;
- evaluate complements versus perm0 on the alternate public panel.

### 3. Starved Deep Fill

Path:

`research/arc2_starved_deep_fill/`

- fill-only low-probability deep pass;
- only outputs with one distinct grid and top-1 support no more than 4/16;
- attempt 1 and every two-distinct current pair remain unchanged;
- three tasks / four outputs;
- runner and unit tests complete;
- GPU run pending.

### 4. Line-structure rescue

Path:

`src/arc2_line_structure_selector.py`

- CPU-only structural ranking;
- public and independent seed-0 candidate pools both select the exact
  `d59b0160_0`;
- existing hazard panels have zero losses but no trigger;
- two transformed `d59b0160` panels are prepared with fresh salts;
- transformed runs pending.

## Rejected or held

- demo-swap / demonstration consistency: rejected on the full 172-output
  public panel;
- broad pixel supermajority: rejected after transformed stress;
- reverse-NLL verifier: rejected;
- generic symbolic portfolios: no public gain;
- cross-pool reranker: insufficient independent evidence;
- using KGMon rank 3 as attempt 2: one 24-task gain but broad public replay
  lost eight outputs;
- seed/threshold-only selector sweeps: closed.

## Next local GPU queue

Strictly serial:

1. finish the current D4 24-task control/treatment confirmation;
2. run the two transformed `d59b0160` tasks in one prepared panel;
3. run the public-16 adapter-tail treatment only;
4. run starved deep-fill on its three fixed tasks;
5. train the D4 LOO or perm1 adapter, then validate on the alternate public
   panel.

Only candidates that survive these gates are eligible for a user-approved
remote dev request.

## Shared controls

- no remote action without explicit user approval;
- one GPU job at a time locally;
- attempt 1 protected in every buildable candidate;
- adapter and Astra changes restricted to attempt 2;
- private-LB risk remains the deciding uncertainty.
