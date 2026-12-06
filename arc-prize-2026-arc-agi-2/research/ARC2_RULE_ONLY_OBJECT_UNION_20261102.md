# ARC2 pure rule-only fallback

Recorded:

- UTC: `2026-11-01T18:30:00Z`
- UTC+8: `2026-11-02T02:30:00+08:00`

Status: `local_deterministic_floor`

## Purpose

Provide a CPU-only fallback that does not depend on model inference, GPU
memory, TTT, or scheduler behavior. This is a hedge for the case where a model
notebook fails or produces a lower score than the rule floor.

## Mechanism

For every test output:

- `attempt_1` is the test input;
- if the exact-rule + object-remap + allowlisted verified-search union has
  exactly one output, `attempt_2` is that output;
- otherwise `attempt_2` is the test input;
- only outputs with one unique rule grid are used.

The final test-shaped smoke:

- `240` tasks / `259` outputs;
- `76` fully covered tasks;
- `82` covered outputs;
- `173` searched tasks after prefiltering `67`;
- `9` verified-search cache entries;
- zero schema errors;
- wall time `100.4s` at 4 workers.

Artifact:

`research/ARC2_RULE_ONLY_OBJECT_UNION_RUNTIME_SMOKE_20261102.json`

SHA-256:

`6fd8399dc9d3afb7d9ed374e86a8fc07311eeb4f2c11a63121fa08ecc0b31772`

## Candidate

`kaggle_kernels/candidate_arc2_rule_only_object_union/`

Kernel:

`intoxicatinglips/arc2-rule-only-object-union`

- notebook: `843,906` bytes;
- notebook SHA-256:
  `623df6a7f86906e71c8cb4ff2958123023f5263a19e7a2347e3d1249356d904c`;
- metadata SHA-256:
  `bb6c48165488edaeaa292fea1eb5731491de6613081c3ddb8b9df6b230ee3097`;
- manifest SHA-256:
  `2d2c89dd8d8ac22249176f6058e3b49d2b496f9d9ec1bdf1f6b91ff3ad915fc1`.

Metadata is CPU-only, private, offline, with no model sources.

Static validation passed, and full regression is `204 passed`.

No push, dev, scoring, dataset upload, or scoring slot was consumed.
