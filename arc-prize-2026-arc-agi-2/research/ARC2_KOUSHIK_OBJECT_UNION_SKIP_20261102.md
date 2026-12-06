# ARC2 Koushik object-union task skipping

Recorded:

- UTC: `2026-11-01T18:23:00Z`
- UTC+8: `2026-11-02T02:23:00+08:00`

Status: `local_primary_finalist_not_submitted`

## Mechanism

This finalist combines the lower-variance Koushik/Astra path with the same
rule union as the triple-pass candidate and moves rule precompute before the
model starter:

1. write exact-rule and verified-search modules before `starter.py`;
2. search only tasks not fully covered by base exact rules;
3. compute the final exact-rule union;
4. write `rule_skip_tasks.json` and `rule_coverage.json`;
5. export `ARC_SKIP_TASKS_FILE` to the model process;
6. `starter.py` removes fully covered tasks from its model queue;
7. the finalizer overlays the unique union into `attempt_2`;
8. `attempt_1` remains byte-frozen;
9. any search/precompute error falls back to the full model run.

## Runtime smoke

The actual order was executed locally:

- test-shaped tasks: `240`;
- exact-rule-prefiltered tasks: `67`;
- searched tasks: `173`;
- verified cache entries: `9`;
- rule-covered tasks skipped by starter: `76`;
- rule-covered outputs: `82`;
- precompute wall time: `101.9s` at 4 workers;
- search errors: `0`.

Artifact:

`research/ARC2_KOUSHIK_OBJECT_UNION_SKIP_RUNTIME_SMOKE_20261102.json`

SHA-256:

`a38da3884adc38eb1e3016fcf6051f5e5b5a8bc50940ca4d293beeedb225d334`

## Public-evaluation / dev smoke

The same precompute was run without the competition rerun flag:

- tasks: `120`;
- exact prefiltered tasks: `0`;
- searched tasks: `120`;
- verified cache entries: `0`;
- rule-covered/skipped tasks: `0`;
- wall time: `100.6s` at 4 workers.

This confirms that the candidate falls back exactly to the Koushik model path
on the public evaluation set; its rule/skip benefit is specific to the
provided test-shaped distribution.

Artifact:

`research/ARC2_KOUSHIK_OBJECT_UNION_SKIP_EVAL_SMOKE_20261102.json`

SHA-256:

`55327156ec82ffb12d14a5a8e948148c7d70c481cd4568a4252c61882da8f527`

## Candidate

Path:

`kaggle_kernels/candidate_arc2_koushik_aggressive_object_union_skip/`

Kernel:

`intoxicatinglips/arc2-koushik-astra-object-union-skip`

- notebook: `922,935` bytes;
- notebook SHA-256:
  `98ae73539edd31367215d005e0b90501837bba8d62223a60b0149d9a8957345f`;
- metadata SHA-256:
  `b01bb90f8b583d23bb8b91fc84b94d157ebe2401b1168b81deab75db7840564a`;
- manifest SHA-256:
  `7144232bfce29e9b89300924d327157ed11fc863fd6c5f9f92556dd69976d714`.

Static validation passed.
Full regression with the `kaggle` conda environment: `204 passed`.

## Selection

This is now the primary local finalist:

- known Koushik/Astra public lineage;
- exact-rule floor `31.6667`;
- 76 tasks removed from the model queue before GPU work;
- more notebook headroom than triple pass;
- no selector threshold change and no attempt-1 mutation.

No push, dev, scoring, dataset upload, or scoring slot was consumed.
