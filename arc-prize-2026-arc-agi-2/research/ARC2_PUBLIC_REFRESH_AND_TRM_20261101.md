# ARC2 public refresh and TRM feasibility

Recorded:

- UTC: `2026-10-31T22:32:00Z`
- UTC+8: `2026-11-01T06:32:00+08:00`

## Purpose

Refresh the public ARC-AGI-2 solution space and identify candidate-generation
ideas that can improve the current ARC2 finalist without another selector-only
sweep.

## Public refresh

Downloaded and audited these public sources:

| Source | SHA-256 | Relevant finding |
| --- | --- | --- |
| `evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc` | `3869a26872c6bb57a9b69809bdaa3ee62c0593eafd905943493add6b7d4eb46c` | V22 already combines NVARC, dual pass, cheap-first ordering, and the same Astra expert. Its observed public range is `31.81-32.64`, average `32.12`; this is not a missing mechanism. |
| `candiceevawilliams/arc2-a-correct-answer-is-not-a-better-demo` | `cb4277638472fa8740e279dce6513d38f8f39d62be4288a115fcfd102e04b401` | Demonstration-consistency and a separately trained ARC checker fail on the generator's near-miss errors. Borda selection also lost more outputs than it gained. |
| `ruicodex/rc-arc2-cpu-verified-search` | `9fb0dab7875aa2744e5c51c4052614354e1dad1db8c158956b2038278c285239` | A broad CPU-only verified program search. |
| `christopherdaleman/arc-proof-search-trm-2026-source` | Dataset `1.46 MB` | Contains the audited rule selector and TRM runtime source. |
| `victorzhong0110/trm-arc-v2-public` | Checkpoint `step_723914`, `27,327,690` bytes | Public MIT TRM checkpoint, 6.8M parameters, compressed from the official 2.47 GB state by replacing only the task-specific puzzle embedding with its mean row. |

The Boyko model reports `7,267,271,229` uncompressed bytes. The Sorokin model
reports `7,267,271,302` bytes, a difference of only 73 bytes. They are not a
diverse model family and should not be ensembled as if they were independent.

Verified version scores from the public API:

| Public source | Latest relevant version | Public score |
| --- | ---: | ---: |
| `koushikrudra/failed-in-aimo` | v1 | `33.89` |
| `evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc` | v20, pre-Astra | `32.64` |
| same | v21, Astra enabled | `32.64` |
| same | v22 | `31.39` |
| `woguoat/arc2-nvarc-full-cost-sota-triple-pass` | v1 | `31.94` |
| `christopherdaleman/arc-2026-nvarc-trm-evidence-cost-v1` | v2 | `31.11` |
| `christopherdaleman/arc-2026-nvarc-trm-aggressive-cost-order` | v1 | `31.11` |
| `madarshbb/arc-qwen-3-8-27b-agent` | v2 | `15.69` |

The Astra-enabled public V21 tied its pre-Astra V20 observation at `32.64`.
That does not prove Astra is 0, but it removes any claimed public gain. The
heavy TRM and 27B alternatives were measurably worse than the strongest Qwen
lineage in their published runs.

## Audited rule selector

The public TRM source includes a large exact-rule selector with a reported
`1,103/1,103` direct-selector precision over 2,080 held-out tasks. Its local
receipts report:

| Split | Tasks | Outputs | Fired outputs | Precision |
| --- | ---: | ---: | ---: | ---: |
| ARC-AGI training | 400 | 416 | 299 | `1.0` |
| ARC-AGI evaluation | 400 | 419 | 14 | `1.0` |
| ARC-AGI training2 | 1,000 | 1,076 | 310 | `1.0` |
| ARC-AGI evaluation2 (this competition) | 120 | 172 | **0** | n/a |
| ConceptARC | 160 | 480 | 480 | `1.0` |

This precision is real on the audited corpora, but the ARC-AGI-2 public
evaluation is the exact distribution that matters. On all 172 public-evaluation
outputs it fired zero times and produced no unique prediction. It therefore
cannot improve the current public candidate and is not a demonstrated transfer
mechanism for the hidden ARC-AGI-2 test.

## CPU verified search

The public verified search was evaluated without changing its source:

- depth 2, four workers: 120 tasks, 16 tasks with a train-fitting program, but
  `0` predictions applicable to test under the strict unseen-context rule;
- depth 3, eight workers: 16 tasks with a fitting program, `0` applicable
  predictions, nine tasks timed out.

Artifacts:

- `research/ARC2_PUBLIC_CPU_VERIFIED_SEARCH_20261101.json`;
- `research/ARC2_PUBLIC_CPU_VERIFIED_SEARCH_DEPTH3_20261101.json`;
- `src/audit_arc2_public_cpu_verified_search.py`.

Decision: close this solver for ARC-AGI-2. It does not produce a usable
candidate.

## TRM evidence

The public TRM source reports:

- zero-shot public TRM result: `6.2%`;
- epoch-4,000 rank-one TTT: `9.3056%`;
- epoch-4,000 native top-two: `10.1389%`;
- agreement between epoch-2,000 and epoch-4,000 rank one: `12/31` exact
  (`38.71%` precision), versus `4/136` (`2.94%`) when the two disagree.

An independent public experiment by the NVARC+TRM author reports that TRM had
only one or two puzzles absent from the Qwen pool, and naive cross-solver
selection lost more Qwen solves than it recovered. This confirms that the TRM
model itself can add coverage, while the merge rule is the central risk.

## Reverse-relation verifier

The skill-derived inverse-task verifier was tested in two fixed panels.

Selection-miss panel:

- ten outputs where the incumbent top-two missed a truth present in the
  candidate union;
- reverse-NLL truth at rank one: `1/10`;
- reverse-NLL truth in the top two: `5/10`;
- conclusion: the strict preregistered rank-one gate failed.

Worst-case non-regression panel:

- seven non-expert outputs where the incumbent `attempt_1` was wrong and
  `attempt_2` was correct;
- reverse-NLL truth at rank one: `0/7`;
- reverse-NLL truth in the top two: `1/7`;
- conclusion: replacing `attempt_2` would damage successful outputs.

Artifacts:

- `research/ARC2_REVERSE_VERIFIER_20261101.json`;
- `research/ARC2_REVERSE_VERIFIER_STRESS_20261101.json`.

Decision: reject the base-model reverse verifier. The apparent top-two signal
is an inspection-panel artifact and does not survive the correctness-preserving
stress test.

## Stable scoring seed

The fixed CRC32 scoring seed changed the selected grid for `36a08778_1` and
lost that correct output, with no gain:

- control: `4.0` task units;
- stable seed: `3.5` task units;
- decision: `reject_stable_seed`.

Artifact:

- `research/ARC2_KOUSHI_V1_STABLE_SEED_AUDIT.json`.

This is another confirmation that another ranking threshold is not the missing
mechanism. The next work must add candidate generation.

## Next experiment

Run a serial local TRM test on a fixed 20-task panel:

- inputs are the 20 smallest current public-evaluation tasks missed by the
  incumbent `submission_local_astra.json`;
- the model receives only demonstrations and test inputs;
- TRM TTT uses the public checkpoint and published source;
- labels are opened only after predictions are frozen;
- compare TRM alone and several label-free merge arms against the incumbent.

Panel:

`research/trm_panel_20261101/`

Promotion gates:

- at least one net-new exact output after merge;
- zero loss of an incumbent exact output;
- `attempt_1` remains unchanged;
- no unhandled invalid grid;
- TRM activation and runtime are recorded.

No parallel training is allowed. The current stable-seed Qwen panel must finish
before this experiment starts.

## Rejected directions

- Another Boyko-versus-Sorokin model ensemble: the model artifacts are
  effectively the same size/content family.
- Another independent ARC-LLM checker: measured negative on the relevant
  near-miss distribution.
- Another selector threshold or top-k sweep: repeated public and local
  failures.
- Adding the 1,103-rule selector for public-score gain: it fires on zero of
  the 172 relevant outputs.
- A broad CPU program search: no applicable public-evaluation predictions at
  depth 2 or depth 3.
