# ARC2 score variance and finalist selection

Recorded:

- UTC: `2026-10-30T12:07:00Z`
- UTC+8: `2026-10-30T20:07:00+08:00`

## Public-version evidence

`koushikrudra/failed-in-aimo`:

| Version | Public score | Status |
|---:|---:|---|
| 1 | 33.89 | COMPLETE |
| 2 | - | CANCEL_ACKNOWLEDGED |

The exact v1 source has a successful 25.8-minute four-task run. It is the
highest currently visible scored public source, but the v1 score is a single
draw and is not a stable expected value.

`evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc`:

| Version | Public score | Family |
|---:|---:|---|
| 10 | 30.56 | original approach |
| 11 | 28.47 | original approach |
| 12 | 28.89 | original approach |
| 13 | 29.72 | original approach |
| 15 | 28.47 | original approach |
| 17 | 32.22 | dual-pass |
| 18 | 31.81 | dual-pass |
| 19 | 31.81 | dual-pass |
| 20 | 32.64 | dual-pass |
| 21 | 32.64 | dual-pass + Astra |
| 22 | - | unscored |

The dual-pass family is more stable on the observed public draws but still
below the current top-5% snapshot cutoff.

## Current ledger

The 2026-10-30 read-only snapshot contains 3,532 teams:

- top 5% cutoff: about `33.06`;
- v1 `33.89`: rank interval `142-146`, top `4.13%`;
- v21 `32.64`: rank interval `199-251`, top `7.11%`.

## Selection logic

1. `candidate_arc2_koushik_v1_exact` maximizes exact-source public evidence.
2. `candidate_arc2_koushik_v1_astra_expert` adds a locally validated
   `+0.833`, zero-loss treatment to that base.
3. `candidate_arc2_evgen_v21_scored` is the more stable public family but
   requires an unproven improvement to cross the current top-5% snapshot.
4. `candidate_arc2_astra_expert` is the stale-base rollback.

The first dev should therefore test Koushik v1 + Astra, because it exercises
the highest-scoring base and the only local treatment with replicated
no-loss evidence.

## Latest-public-source rescan

A bounded scan of the latest 100 competition kernels was followed by exact score
checks on the promising titles. Titles are not evidence:

| Public kernel | Verified score |
|---|---:|
| `quanganh27th/failed-in-aimo` | 29.31 |
| `medvax/arc-agi-2-qwen-ttt-with-symbolic-fallback` | 29.72 |
| `saiprakashnayak/arc2-nvarc-reproduction-lb33-89` | 30.56 |
| `yuvrajlamba01/arc-agi2-sota-33-89-plus-cognitive-solver` | 30.14 |
| `seasthaalores/cprs-arc-agi-2-apex-sota-engine-v7` | 30.56 |
| `beraterolelk/33-89-sota-arc-agi2-minimal-perfpatch-solver` | 30.14 |
| `sushanthtiruvaipati/arc-agi-2-triple-pass-nvarc-sota-35-9-lb` | 28.06 |
| `woguoat/arc2-nvarc-trm-evidence` | 30.69 |

The two symbolic/program-search kernels without a linked score returned `None`.
No newly listed accessible kernel beat Koushik v1's verified `33.89`.

Two apparent symbolic opportunities were also rejected after source audit:

- `medvax/arc-agi-2-qwen-ttt-with-symbolic-fallback` explicitly reports that
  its compact program search found **0** solved tasks on the public 120-task
  validation set, so it was no-op for the published run.
- `yangkuangou/arc-agi-2-copyable-program-search-atlas` reports only `9/1,076`
  exact outputs on its training diagnostic and no linked competition score.

Neither is worth adding to the Koushik v1 candidate.

## Risk statement

The historical `33.89` is not a hidden-score guarantee. A scoring decision
should use the dev artifact audit plus the user's risk preference:

- Koushik v1 + Astra: higher upside, more variance;
- Evgen v21: lower upside, stronger repeated-source stability but still below
  the snapshot cutoff.
