# ARC2 Koushik object-union stable-seed finalist

Recorded:

- UTC: `2026-11-02T01:33:00Z`
- UTC+8: `2026-11-02T09:33:00+08:00`

Status: `high_score_challenger_not_remote_tested`

## Mechanism

This candidate preserves the full high-score Koushik/Astra/V23 path and all
audited CPU overlays:

- exact Koushik v1 + Astra D4;
- verified structural V23 experts;
- exact-rule + audited object-remap union;
- verified-search allowlist;
- pre-starter rule skip;
- `attempt_1` frozen and attempt-2-only overlays.

The only treatment is replacing process-random `hash(bk)` with stable CRC32
scoring-augmentation seeds. It does not change the model, TTT, Astra,
structural experts, rule union or scheduler.

## Candidate

Path:

`kaggle_kernels/candidate_arc2_koushik_object_union_stable_seed/`

Kernel:

`intoxicatinglips/arc2-koushik-object-union-stable-seed`

- notebook: `923,073` bytes;
- notebook SHA-256:
  `013b8749190209adfc661650c7adeaad4e1b3b491acb428a2698202a00919267`;
- metadata SHA-256:
  `57a6727dfdc216c2cbc32d53edfd172674c2be9a58108a7c7cd06a86f8cbf373`;
- manifest SHA-256:
  `ec52c89fff027d868e9e766d227e2d0cb37156f9a2587f362391394417214ef8`.

## Evidence boundary

The control lineage is the observed `33.89` Koushik/Astra public path. The
existing object-union skip audit provides:

- `82` unique exact test-shaped outputs / `76` tasks;
- task-normalized rule floor `31.6667`;
- full-training rule audit `346` exact / `328` tasks / wrong `0`;
- verified-search cache smoke: `173` searched tasks after prefilter, `9`
  entries, zero errors.

The stable seed is a determinism repair only. It does not claim a new score
until a matched panel and remote dev are run.

No push, dev, scoring or upload was performed. Explicit user approval is
required.
