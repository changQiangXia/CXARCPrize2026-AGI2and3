# ARC2 Koushik / Astra object-union finalist

Recorded:

- UTC: `2026-11-01T18:20:00Z`
- UTC+8: `2026-11-02T02:20:00+08:00`

Status: `local_finalist_not_submitted`

## Purpose

Provide a lower-moving-parts hedge against the triple-pass candidate while
preserving the strongest known public Koushik/Astra lineage:

- Koushik v1 + Astra D4 + structural V23;
- exact-rule plus supplemental rules;
- audited object move/recolour programme;
- allowlisted verified-search programmes.

The public parent has an observed `33.89` score in its lineage. That score is
not attributed to this modified candidate.

## Mechanism

1. Preserve the Koushik/Astra/structural model path unchanged.
2. Before the finalizer, compute exact-rule coverage.
3. Run verified search only on tasks not fully covered by exact rules.
4. Union the allowlisted search cache with the extended exact-rule bank.
5. Run the Astra/structural experts as in the parent.
6. Replace only `attempt_2` with a unique union output.
7. Keep `attempt_1` byte-frozen.
8. Fail open on search or rule errors.

No task ID or stored answer is used at inference.

## Rule evidence

The rule union is the same audited portfolio used by the triple-pass
candidate:

- test-shaped: `82` unique exact outputs / `76` tasks / floor `31.6667`;
- full training: `346` unique exact outputs / `328` tasks / wrong `0`;
- public evaluation: zero unique rule firings.

Audit:

`research/ARC2_EXTENDED_RULES_AUDIT_20261102.json`

## Search runtime smoke

The actual candidate search precompute cell was materialized and executed
locally:

- test-shaped tasks: `240`;
- exact-rule prefiltered: `67`;
- searched: `173`;
- verified-search entries: `9`;
- cache errors: `0`;
- wall time: `76.0s` at 4 workers.

Artifact:

`research/ARC2_KOUSHIK_OBJECT_UNION_RUNTIME_SMOKE_20261102.json`

SHA-256:

`6cadb71a22144cdaf47007b9aa5ff3b4347ffd762b35c4475c0f2035eb074c33`

## Candidate artifacts

Path:

`kaggle_kernels/candidate_arc2_koushik_aggressive_object_union/`

Kernel:

`intoxicatinglips/arc2-koushik-astra-object-union`

- notebook: `920,742` bytes;
- notebook SHA-256:
  `94f2ead93646bea9bedf179fbe187a342ce39f9d9ae43c28baaa31622f903620`;
- metadata SHA-256:
  `40c3769019a5a31a6deb70a311b294ac246801c8b81fd0963239f87692a00b5d`;
- manifest SHA-256:
  `e700bf1762a670d33db3f6d9de8e5d4c960196abbe00d69cc6cc6223ad26db13`.

Static validation passed all checks.
Full regression with the `kaggle` conda environment: `204 passed`.

## Selection

This is now the preferred lower-risk local finalist. The triple-pass object
union remains the higher-variance challenger:

- Koushik: known public lineage, more size headroom, fewer model passes;
- triple pass: higher claimed public ceiling, tighter 1 MB margin and more
  scheduler variance.

Neither candidate has a new remote score.

No push, dev, scoring, dataset upload, or scoring slot was consumed.
