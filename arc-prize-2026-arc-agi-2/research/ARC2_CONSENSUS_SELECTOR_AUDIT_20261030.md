# ARC2 consensus selector audit

Recorded:

- UTC: `2026-10-30T14:58:03Z`
- UTC+8: `2026-10-30T22:58:03+08:00`

## Result

The existing exact KGMon ranking and the public full-probmul ranking use the
same candidate pool. A zero-parameter agreement gate was evaluated:

- if both rankers agree on top-1, preserve the incumbent KGMon top-2;
- if their top-1 differs, use the full-probmul top-2.

Across the two independent public seed archives:

| Seed | KGMon | Consensus | Astra + KGMon | Astra + consensus |
|---|---:|---:|---:|---:|
| 0 | 28.472 | 28.472 | 29.306 | 29.306 |
| 1 | 26.528 | 27.361 | 27.361 | 28.194 |

Mean selector delta is `+0.4167` point. The gate changes no correct output on
either seed. Seed 1 gains `53fb4810_0`; its 20,000-task bootstrap delta is
`[0.0, 2.5]` with positive probability `0.63075`.

The Astra expert remains additive: the two-seed stacked mean also moves from
`28.333` to `28.750`, again with no correct-output loss.

On the existing four-task/five-output local dev panel, the selector changes
nothing. KGMon and consensus both solve four outputs before Astra; Astra then
promotes `0934a4d8_0` in both arms, reaching `5/5` solved outputs with no loss.
This confirms integration but does not add independent selector evidence.

## Why the disagreement gate matters

Using full-probmul unconditionally is not safe:

- seed 0 gains `b5ca7ac4_0` but loses `6e453dd6_0`, so its score is unchanged;
- seed 1 gains `53fb4810_0` with no loss.

The gate avoids both seed-0 changes because their top-1 candidates agree. The
beneficial seed-1 output has top-1 disagreement and therefore switches to
full-probmul. This is a mechanism-level explanation rather than a tuned
numeric threshold.

## External support

The medvax public notebook switched its final selector from KGMon to
full-probmul between public versions and moved from `28.89` to `29.72`, a
`+0.83` public gain. That is different lineage and is not treated as
reproduction evidence, but it establishes that the full-probmul ranking is a
serious alternative rather than an accidental local score.

## Candidate

Created:

- `kaggle_kernels/candidate_arc2_koushik_v1_consensus_astra_expert/`;
- kernel: `intoxicatinglips/arc2-koushik-v1-consensus-astra-expert`;
- control:
  `kaggle_kernels/candidate_arc2_koushik_v1_astra_expert/`.

Only `arc_decoder.py` and the finalizer differ from the control. The selector
adds no model call, training, GPU work, or postprocessor time. Astra still
changes only `attempt_2` after the selector.

No push, remote dev, or scoring was performed. The candidate remains blocked
by the user's explicit per-push approval requirement.

## Limits

This is a retrospective audit over public evaluation labels. The two-seed
coverage has 162 and 154 decoded output groups respectively; tasks with no
candidate group remain in the model's existing fallback path. The gate was
chosen after observing the selector disagreement, and hidden-test transfer
is unproven.

Evidence:

- `research/ARC2_CONSENSUS_SELECTOR_AUDIT_20261030.json`
- `research/ARC2_KOUSHI_V1_CONSENSUS_ASTRA_VALIDATION.json`

Current ARC2 regression: `31 passed`.

## Exact-model TTT panel

After the seed-archive audit, the exact local Qwen3-4B checkpoint and Koushik
v1 source were run serially on the three tasks that separate the selector
policies:

- `6e453dd6`;
- `53fb4810`;
- `b5ca7ac4`.

All three finished without timeout, but KGMon and full-probmul agreed on top-1
for all three, so the agreement gate changed nothing. Both selectors solved
`6e453dd6` and `53fb4810`; neither generated the correct `b5ca7ac4` grid in
its top two. Astra also made no additional promotion on this panel.

This result does not support promoting the selector on exact-model parity. It
also reveals why the seed archives are not equivalent to the serial local
reproduction: the archives came from four parallel L4 workers, while the local
panel used one RTX 4080 SUPER worker. The archive gain remains useful evidence
for the mechanism, but the consensus-on-Astra notebook is downgraded to a
shadow candidate rather than the ARC2 preferred treatment.

Evidence:
`research/ARC2_CONSENSUS_TTT_PANEL_20261030.json`.
