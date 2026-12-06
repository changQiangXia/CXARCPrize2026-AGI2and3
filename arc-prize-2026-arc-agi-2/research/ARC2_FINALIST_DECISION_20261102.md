# ARC2 finalist decision

## Latest local finalist — 2026-11-02 22:03 +08:00

The current safe primary candidate is:

`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`

Frozen 120-task candidate-pool reference:

`34.8333 structural -> 35.8333 semantics -> 36.8333 Astra`

`-> 38.3333 with connector/code-pack`

Final reference is `31.9444%`, with five net-new exact outputs versus structural
selection, zero known losses across eight panels, and a paired task-bootstrap
interval of `[+0.4167, +6.2500]` percentage points.

The actual three-task Evgen A/B panel proves that horizontal semantics restores
`b5ca7ac4_0` after pooled structural selection loses it. The same run rejects
the pixel high-quorum and secondary hedge as primary mechanisms:
`3dc255db_0` and `4c7dc4dd_0` do not transfer, and the pixel guard only changes
an incorrect `4c` output to another incorrect grid.

The earlier Evgen consensus/sparse package remains the lower-complexity
fallback. The aggressive cross-expert package remains archived but is not the
primary.

Recorded:

- UTC: `2026-11-02T05:44:00Z`
- UTC+8: `2026-11-02T13:44:00+08:00`
- official deadline: `2026-11-02T23:59:00Z`

## Evidence table

| Candidate | Hidden observations | Public/local evidence | Main risk |
|---|---|---|---|
| Evgen V21 consensus/sparse | no hidden run | stable V21 base + KGMon/probmul attempt-2 agreement gate + sparse experts | finalizer integration not remote-tested |
| Koushik V1 + Astra v4 | **28.47** measured | source maximum 33.89; local seed-0 28.4722 | high draw variance |
| Evgen V21 dual pass | **32.64** scored; public range 31.81-32.64 over four runs | scored source | older/more expensive base |
| Koushik rule/sparse composite | no hidden run | public replay 28.1944 -> 29.4444; stronger rule-prefilter runtime | base may repeat 28.5 draw |
| Evgen V21 rule/sparse composite | no hidden run | stable base + exact-rule prefilter + same sparse delta | final integration not remotely dev-tested |

## Deterministic additions

### Exact rules and verified search

- initial unique rule coverage: 68/240 test-shaped tasks;
- search only the remaining 172;
- 9 verified cache entries, zero timeouts;
- final coverage: 76 tasks / 82 outputs;
- full training audit: zero wrong unique predictions.

### Connector assembly

- `cbebaa4b` 2/2 training exact;
- 2/2 held-out public outputs exact;
- 64 D4/color variants: 128/128 outputs exact.

### Code-panel packing

- `f560132c` 2/2 training exact;
- held-out output 1 exact;
- output 0 safely abstains;
- 64 D4/color variants: 64/64 exact.

### Combined public replay

- percentage: 28.1944 -> 29.4444;
- delta: **+1.25**;
- gains: 3;
- losses: 0;
- attempt-1 changes: 0.

## Ranking

1. **Evgen V21 consensus/sparse composite** — recommended primary for final
   scoring, because it preserves the repeated-evidence V21 base and adds a
   no-loss attempt-2 selector gain (`31.8333 -> 32.8333` on the full 120-task
   NVARC-A panel; `9.8333 -> 10.3333` on the 16-task adapter panel).
2. Evgen V21 rule/sparse composite — fallback with the same stable base and
   sparse experts but no consensus selector.
3. Koushik rule/sparse composite — higher theoretical upside if the rare
   33.89-style draw repeats, but measured V4 evidence argues against relying
   on it.
4. Unmodified Evgen V21 — fallback if any integration check fails.
5. Unmodified Koushik V1 + Astra — only when preserving the previously scored
   base is more important than additional coverage.

## Recommendation

Use the Evgen consensus/sparse composite as the first finalist candidate,
subject to a remote dev/static integration check and explicit user scoring
approval. Keep the unmodified Evgen V21 source as the rollback.

No scoring is authorized by this document.

The recommended candidate is:

`kaggle_kernels/candidate_arc2_evgen_consensus_sparse/`

- notebook: `284,136` bytes;
- notebook SHA-256:
  `95194e695c72024851a6ec3f684807ef67b93ea5aa99b06c0252ca7c8c02a6e2`;
- metadata SHA-256:
  `41623c0330d8edc0347dc4803b4f8241be6a2700f5822f1db09b8cea6a6a8f12`;
- manifest SHA-256:
  `4cd4a5e33b6baa721d521d8985b85a6eeb944a6daea1981e8060af0ec414d602`.

## New high-upside challenger

Local candidate:

`kaggle_kernels/candidate_arc2_adapter_rule_sparse/`

- adapter-C diversity branch: `31f7f899_0` gain on 8 tasks and `8f3a5a89_0`
  gain on an independent 16-task panel, with no selected loss;
- exact-rule/object-remap/verified-search overlay: `82` test-shaped exact
  outputs / `76` tasks, wrong `0`;
- connector and code-pack experts: three public-replay gains, zero known
  losses;
- actual adapter-C `31f7f899` smoke: A+C `496.6s`, adapter diversity branch,
  `attempt_2` exact, zero loss;
- full-D4 adapter on `c7f57c3e`: p3 rank-1 exact, but base support was only
  `2/13`, so the conservative gate abstained; this is a shadow fallback lead,
  not a promoted change;
- all overlays preserve `attempt_1` and fail open;
- notebook SHA-256:
  `baf97deb5aac9b2fa800e6462f099136a3d635d73e4b608227ffaa26dce2a7f2`.

This challenger has higher theoretical upside than the Evgen composite but
more model-runtime complexity and no hidden-rerun observation. It should not
replace the stable finalist without a remote dev result or stronger
matched-panel evidence.

## Dev authorization status

Update recorded at `2026-11-02T05:45:00Z`
(`2026-11-02T13:45:00+08:00`):

- the user authorized two dev pushes;
- both were consumed by the connector production integration and the
  `cbebaa4b` diagnostic kernel;
- neither remote snapshot contains the final global-D4 code-pack guard, and
  neither tests the recommended Evgen V21 composite;
- watcher PID `95315` completed after polling both kernels at the allowed
  window; it made no scoring call;
- scoring remains unauthorized.

Dev result at `2026-11-02T06:20:26Z`:

- production and diagnostic both finished `COMPLETE` and output pulls returned
  code `0`;
- both submissions are schema-valid with `120` tasks / `172` outputs;
- `attempt_1` changed on zero outputs;
- connector promoted `cbebaa4b:0` and `cbebaa4b:1`;
- exact-rule replacements: `0`;
- changed outputs: `0934a4d8:0`, `b9e38dc0:0`, `cbebaa4b:0`,
  `cbebaa4b:1`, `db695cfb:0`;
- all five changed outputs are exact against the local evaluation solutions;
- local dev task units: production `3.0 -> 7.0`, diagnostic `0.0 -> 4.0`;
- no changed output is known-wrong;
- code-pack was not part of the remote v1 snapshot and remains untested
  remotely.

Local revalidation immediately before the first remote poll:

- full regression: `240 passed in 37.03s`;
- Evgen V21 sparse composite:
  `1bc522e212556abc1fb394099a786bb7986bfb7a4aba40de9eefc5e3d5765f0c`;
- Koushik connector/code-pack composite:
  `1476caae236b15814c694180e8af9be8c008240983995c6dde0bd4090e86d977`;
- both finalist validators pass every construction, source-hash, fail-open,
  `attempt_1` guard, and size check.

Actual local solver smoke for the recommended candidate:

- `8f3a5a89`: `1/1` exact, `attempt_2` recovered, `178.3s`;
- `36a08778`: `2/2` exact, both on `attempt_1`, `767.6s`;
- `a6f40cea`: `1/1` exact on `attempt_1`, `156.3s`;
- `c7f57c3e`: `0/1`, `451.3s`, no exact candidate in the actual Evgen pool;
- zero timeout, invalid-grid, or known-loss events;
- recorded in `research/ARC2_EVGEN_CONSENSUS_LOCAL_SMOKE_20261102.json`.

## Adapter selector correction — 11:13 UTC

The fixed holdout-adapter panel was replayed after the two finalist dev pushes
started. The already-running challenger uses the older aggressive selector.
On public16 it gains `31f7f899_0` and `8f3a5a89_0`, but loses
`d8e07eb2_0`.

The corrected anchored rank-3 policy:

- requires primary top-1 agreement;
- permits rank 2 promotion of a lower-ranked base candidate;
- permits rank 3 only when absent from the complete base pool;
- freezes fully supported outputs;
- keeps attempt 1 pinned.

It scores `11.0` vs `9.0` control on public16 with both gains and no known
loss; the three-panel evidence is `pilot8 1.8333 -> 2.8333`,
`eval16 5.0 -> 6.0`, and `public16 9.0 -> 11.0`.

The corrected candidate is local-only:

`kaggle_kernels/candidate_arc2_adapter_rule_sparse_anchored/`

It is not a replacement for the currently running immutable dev snapshot and
has not consumed another dev opportunity. Full regression at this point:
`251 passed`.

## Adapter challenger dev failure

`intoxicatinglips/arc2-adapter-rule-sparse` v1 terminated with
`KernelWorkerStatus.ERROR` before model execution.

Remote evidence:

- notebook `In [10]`, line 58;
- `SyntaxError: positional argument follows keyword argument`;
- generated `env = dict(...)` placed `os.environ` after a keyword argument.

The builder has been corrected and now compiles the generated dev setup cell
at build time. Fixed local notebook hashes:

- aggressive rule-sparse:
  `c9f0152be83710a440157c6e9fd609377a78b4981bd8458facdb74b3a4f1ba4f`;
- anchored rule-sparse:
  `3cbd0cf86ff51eb2237f9ce92b320a99fb23ac6902922991c802ae899a75a1d0`.

No retry or scoring submission was issued. Receipt:
`research/ARC2_ADAPTER_RULE_SPARSE_FAILURE_20261102.json`.

## Stable consensus dev success

`intoxicatinglips/arc2-evgen-consensus-sparse` v1 completed successfully:

- `120` tasks / `172` outputs;
- `attempt_1` changes: `0`;
- changed outputs: `0934a4d8_0`, `cbebaa4b_0`, `cbebaa4b_1`,
  `f560132c_1`;
- all four changed outputs are exact on the public evaluation solutions;
- known losses: `0`;
- full local task units: `3.0 -> 5.5`;
- four-task dev units: `3.0 -> 4.0`;
- connector `ok:2`, code-pack `ok:1`, Astra `1` (`0934a4d8_0`),
  exact rules `0`;
- pass A `18.9m`, pass B `17.3m`, `36.1m` remaining, no timeout.

Receipt:
`research/ARC2_EVGEN_CONSENSUS_DEV_SUCCESS_20261102.json`.

This is a dev integration result for four fresh GPU tasks; the 120-task file
contains fallback outputs for the other tasks and is not a full-pool CV
estimate. The full-pool selector reference remains
`ARC2_CONSENSUS_DIVERSITY_FULL_120_20261102.json` (NVARC-A local selector
pool, not a full Evgen model run). The separate Koushik/Astra
sparse full-pool replay remains
`ARC2_KOUSHIK_ASTRA_SPARSE_FULL_120_20261102.json`; it is not evidence for
the Evgen base. This is now the strongest remote-dev-validated finalist. No
scoring action was taken.

## Final selection matrix — 11:43 UTC

| Candidate | Remote evidence | Public/local evidence | Decision |
| --- | --- | --- | --- |
| Evgen Consensus Sparse v1 | `COMPLETE`, 120/172, attempt-1 changes `0`, 0 known losses | full selector reference `32.8333`; four exact dev changes | **first finalist** |
| Koushik/Astra sparse full pool | no full remote run for this composite | public replay `33.3333 -> 34.8333`; prior V4 hidden draw `28.47` | shadow only; do not replace v1 |
| Adapter Rule Sparse anchored | aggressive v1 syntax failure; corrected version not re-run | public16 `9.0 -> 11.0`, no known loss; real 8f/31f recoveries | second finalist only if a new dev is authorized |

The decision follows the evidence hierarchy: remote dev integration first,
then repeated public evidence, then local replay. Public-local gains alone do
not displace a remote-validated candidate.

## Anchored adapter dev result — 12:43 UTC

`intoxicatinglips/arc2-adapter-rule-sparse-anchored` v1 completed with schema
valid 120 tasks / 172 outputs. The three real dev tasks were:

- `31f7f899`;
- `8f3a5a89`;
- `6e453dd6`.

Only `8f3a5a89_0` was exact. The candidate had zero changed outputs relative to
its frozen Qwen baseline, zero attempt-1 changes, and no known losses.
`selection_diagnostics.json` reports `adapter_anchor_in_primary=false` for all
three tasks, so the anchored adapter branch was never exercised.

This is a successful integration run, not a demonstrated adapter gain. The arm
drops behind the Evgen structural finalist.

Audit receipt:

`research/ARC2_ADAPTER_ANCHORED_DEV_AUDIT_20261102.json`.

## Lux A/B evidence and composite — 12:48 UTC

The half-cost Lux A/B source was exercised end to end on one local GPU:

- Pass A `889.80 s`;
- Pass B `1040.74 s`;
- `c7f57c3e` absent in A, rank-1 in B under all three rankers, rank-1 pooled;
- `800d221b` rank-2 in A;
- pooled selection `2/2`, attempt-1 changes `0`.

A new local high-upside challenger was built:

`kaggle_kernels/candidate_arc2_lux_expert_composite/`

It adds Astra, the audited 82-output exact-rule layer, connector, and code-pack
to the Lux A/B base. Static validation passes and the matched two-task finalizer
replay is `2/2` with no output changes.

Notebook SHA-256:

`a84ddfa4bd00938889fd1f05b9bd30f02ab4660f7d3467282025e4f3b3d8b1f9`.

It remains a high-variance challenger until full-pool parity or remote dev is
available. The Evgen structural arm remains the safer finalist because its base
has repeated scored evidence and the existing consensus/sparse integration has
already completed remote dev.
