# ARC2 adapter-diversity + sparse experts candidate

Recorded:

- UTC: `2026-11-02T05:55:00Z`
- UTC+8: `2026-11-02T13:55:00+08:00`

Status: `local_composite_candidate_not_remote_tested`

## Why this candidate exists

The adapter-diversity branch was the strongest unsubmitted local
candidate-generation lever in the public-evaluation panels:

- 8-task pilot: base `22.9167`, confident adapter tail `35.4167`;
- 16-task independent confirmation: base `31.25`, composite `37.50`;
- gains: `31f7f899_0` and `8f3a5a89_0`;
- selected losses: zero;
- the base `attempt_1` is pinned; the adapter replaces only a subset of
  `attempt_2`.

The sparse experts are independent of the neural generator:

- connector assembly: `cbebaa4b` two held-out outputs exact;
- 2x2 code-panel packing: `f560132c` held-out output 1 exact;
- public replay delta: `+1.25`, three gains, zero known losses;
- both experts change only `attempt_2` and fail open.

## Candidate

Path:

`kaggle_kernels/candidate_arc2_adapter_sparse_experts/`

Kernel:

`intoxicatinglips/arc2-adapter-sparse-experts`

Construction:

- Woguoat/NVARC triple-pass source;
- base A main pass and base-seed B tail;
- adapter C only for confident-but-contested outputs;
- `arc2_confident_diversity_selector` chooses the diversity hedge;
- Astra after selection, `attempt_2` only and fail-open;
- connector and code-pack overlays after Astra, each `attempt_2` only and
  independently fail-open;
- every overlay asserts that `attempt_1` is unchanged.

Artifacts:

- notebook: `source.ipynb`, `138,433` bytes;
- notebook SHA-256:
  `1603a46653fad967312626c4c74847df9109f366c4f33a0fb0ffdf8f63fd3ce4`;
- metadata SHA-256:
  `7685e881bab6debc34bfeb0ecf7e94934ec0382e23072cff578b3917f42b6a67`;
- manifest SHA-256:
  `65e07c5470ad5d96bc598a4213e1d90d7c6974d9f6ee1b87cdab0482a1196f57`;
- constructor: `src/build_arc2_adapter_sparse_experts_candidate.py`;
- focused regression: `5 passed`.

## Evidence boundary

The adapter gain is measured on public-evaluation panels, not on the hidden
rerun or the test-shaped private distribution. The sparse-expert gain is
measured on the frozen public replay. The two mechanisms therefore do not
yet prove additive hidden-score improvement.

The candidate has no remote dev or scoring authorization. It is retained as a
higher-upside challenger to the deterministic Evgen V21 composite.

### Actual adapter-C smoke

The adapter composite was run serially on `31f7f899` with one RTX 4080 SUPER
worker and the local `arc2_nabidnur_sft_rot4` adapter mounted explicitly.

- A pass: `222.5s`;
- adapter C pass: `246.4s`;
- total: `496.6s`;
- adapter tensors loaded: `506`;
- selector branch: `adapter_diversity`;
- top-1 support: `12/16`;
- `attempt_1` exact: `false`;
- `attempt_2` exact: `true`;
- timeout / invalid grid / known loss: `0`.

This is the first actual local confirmation that adapter-C can supply an exact
candidate absent from the base attempt, rather than merely producing a novel
grid. It is still a one-task smoke, not a hidden-score claim.

Receipt: `research/ARC2_ADAPTER_C_SMOKE_20261102.json`.

A forced adapter-C run on the known generation miss `c7f57c3e` completed A and
C passes but still produced no exact grid in the combined pool:

- A `516.2s`, C `357.4s`;
- selector remained in `kgmon_agreement`;
- no exact candidate in either ranking top-eight;
- 0 timeout and 0 known loss.

This is a negative result for that task, not evidence against adapter-C on
the confident-diversity family. Receipt:
`research/ARC2_ADAPTER_C7_FORCE_C_20261102.json`.

A second forced-C run using the full-data D4 adapter did produce the exact
`c7f57c3e` grid at adapter rank 1. The current conservative selector abstained
because the base top-1 support was only `2/13`; the base attempts were incorrect
and no known loss would have occurred. This is a promising **shadow** signal
for a low-support adapter fallback, but it was not promoted because it has
only one independent task and would weaken the confidence gate.

Receipt: `research/ARC2_ADAPTER_FULL_D4_C7_20261102.json`.

## Rule-sparse extension

Added a second, more complete local candidate:

`kaggle_kernels/candidate_arc2_adapter_rule_sparse/`

Kernel:

`intoxicatinglips/arc2-adapter-rule-sparse`

It adds the audited exact-rule/object-remap/verified-search layer to the
adapter-diversity + connector/code-pack composite:

- test-shaped exact-rule coverage: `82` outputs / `76` tasks;
- full-training exact-rule audit: `346` exact / `328` tasks / wrong `0`;
- initial rule-covered task prefilter: `68/240`;
- verified search only on the remaining `172` tasks;
- connector and code-pack overlays remain attempt-2-only and fail-open;
- the final overlay preserves `attempt_1` and writes diagnostics.

Artifact:

- notebook: `289,898` bytes;
- notebook SHA-256:
  `baf97deb5aac9b2fa800e6462f099136a3d635d73e4b608227ffaa26dce2a7f2`;
- metadata SHA-256:
  `0f6614a65312ea830088f6b98a6528bb2778beba9c89ead561a7c0a3df2dfaa7`;
- manifest SHA-256:
  `4138234b51ca7d86ec32f5b018c4bb3d702c2aca07abfead8cd913885953d13e`;
- constructor: `src/build_arc2_adapter_rule_sparse_candidate.py`;
- focused regression: `6 passed`.

The adapter evidence is still panel-level and the rule evidence is
test-shaped/public-replay, so this remains a local composite rather than a
hidden-score claim. No remote dev or scoring action was performed.

## Consensus-gated second attempt

The full adapter pool also enabled a low-degree selector improvement:

- attempt 1 remains the KGMon top-1;
- if KGMon and full-probmul agree on top-1, keep the KGMon second attempt;
- if they disagree, use the first distinct full-probmul candidate for
  attempt 2;
- the adapter novelty branch is allowed only in the agreement branch.

On the frozen 16-task adapter pool:

| Policy | Score / 16 | Solved outputs | Change |
| --- | ---: | ---: | --- |
| KGMon top two | `9.8333` | `15` | - |
| full-probmul top two | `10.0000` | `15` | one gain, one loss |
| attempt-2-only consensus gate | **`10.3333`** | **`16`** | gained `36a08778_1`, no loss |

The selector is implemented in
`src/arc2_consensus_diversity_selector.py`; the composite builder now embeds
it and checks `attempt1 = base_kg[0]` statically.

The same gate was audited on the complete 120-task / 164-output local
NVARC-A pool:

- KGMon: `31.8333`;
- attempt-2 consensus gate: `32.8333`;
- gain: `a6f40cea_0`;
- known losses: none;
- only 16 outputs were in the disagreement branch.
- paired task bootstrap: `+0.8333` points, 95% CI `[0.0, 2.5]`,
  probability positive `0.63485`, one task gained and zero lost.

Machine receipt:
`research/ARC2_CONSENSUS_DIVERSITY_FULL_120_20261102.json`.

This full-panel result is much stronger than the 16-task adapter panel and
makes the consensus gate the preferred second-attempt policy for the stable
Evgen base.

### Adapter-path smoke caveat

A local `c7f57c3e` smoke of the adapter composite completed with return code
`0` in `614.5s`, but its log shows `global adapter mount not found; fail open`.
The safety fallback therefore ran the base path only; the run produced no
exact candidate in either KGMon or full-probmul top-six. This is not evidence
for or against the adapter mechanism, and it confirms that `c7f57c3e` remains
a genuine generation miss.
