# ARC2 adapter selector risk audit

Recorded:

- UTC: `2026-11-02T10:56:00Z`
- UTC+8: `2026-11-02T18:56:00+08:00`

## Finding

The aggressive adapter selector used by the already-running
`arc2-adapter-rule-sparse` dev was replayed against three fixed evaluation
panels with an adapter output cache generated before this audit.

| Panel | Control | Aggressive | Anchored rank-3 |
| --- | ---: | ---: | ---: |
| `pilot8` | `1.8333` | `2.8333` (+1, 0 loss) | `2.8333` (+1, 0 loss) |
| `eval16` | `5.0000` | `6.0000` (+1, 0 loss) | `6.0000` (+1, 0 loss) |
| `public16` | `9.0000` | `10.5000` (+2 gains, 1 loss) | `11.0000` (+2, 0 loss) |

The public16 loss is `d8e07eb2_0`. The aggressive selector receives adapter
support at rank 3+ for this output even though the adapter's rank 1 matches
the incumbent anchor. The base rank 2 already contains the exact grid; the
aggressive replacement spends attempt 2 on a lower-ranked novel grid and
regresses this known-correct output.

The anchored policy requires:

1. adapter top-1 equals the primary top-1;
2. the replacement is adapter rank 2 or 3;
3. the primary view support is at least 75%;
4. the output is not already fully supported;
5. attempt 1 remains frozen.

For rank 2, the candidate may match a lower-ranked base grid when the adapter
independently promotes it; this is required by the real `8f3a5a89` run, where
the truth is base rank 3 but adapter rank 2. Rank 3 remains stricter and must
be absent from the complete base pool. This asymmetry is what recovers
`31f7f899_0` without allowing the wrong rank-3 grid on `d8e07eb2_0`.

Task-bootstrap on public16 (20,000 resamples):

- aggressive: `+9.375` points, 95% CI `[-6.25, 28.125]`, P(positive)
  `0.79635`;
- anchored rank-3: `+12.5` points, 95% CI `[0.0, 31.25]`, P(positive)
  `0.87955`.

## Corrected candidate

`kaggle_kernels/candidate_arc2_adapter_rule_sparse_anchored/`

- kernel: `intoxicatinglips/arc2-adapter-rule-sparse-anchored`;
- notebook SHA-256:
  `3cbd0cf86ff51eb2237f9ce92b320a99fb23ac6902922991c802ae899a75a1d0`;
- metadata SHA-256:
  `ea453deddafcb4ae212a7e68dff057cbeb2fc803b3567857fa9e5757a3a2aa29`;
- manifest SHA-256:
  `51b458af5cc9bcd08390a4feee488b02b4a7b66439e483d7a3a1f8c5603b892f`;
- full regression: `251 passed in 40.27s`;
- selector tests cover anchor rejection, rank-2 acceptance, rank-3
  acceptance, lower-rank base promotion, and full-support freezing.

The already-running dev kernel remains an immutable aggressive snapshot. It
has not been edited, retried, or submitted to scoring. The corrected
candidate is local-only and does not consume another dev opportunity.

### Remote failure root cause

`intoxicatinglips/arc2-adapter-rule-sparse` v1 later terminated with
`KernelWorkerStatus.ERROR`. The log fails at notebook `In [10]`, line 58:

`SyntaxError: positional argument follows keyword argument`.

The generated dev setup had `env = dict(ARC_GLOBAL_ADAPTER_FILE=adapter_file,
os.environ, ...)`. The builder now emits
`env = dict(os.environ, ..., ARC_GLOBAL_ADAPTER_FILE=adapter_file, ...)` and
compiles the generated setup cell before writing the notebook.

Failure receipt:
`research/ARC2_ADAPTER_RULE_SPARSE_FAILURE_20261102.json`.

### Anchored remote dev result

The corrected anchored kernel reached `KernelWorkerStatus.COMPLETE`:

- real GPU tasks: `31f7f899`, `8f3a5a89`, `6e453dd6`;
- exact outputs: only `8f3a5a89_0`;
- baseline and final task units: `1.0 -> 1.0`;
- changed outputs, attempt-1 changes, gains, and losses: all zero;
- `adapter_anchor_in_primary=false` on every task;
- Astra promoted one output; exact rules promoted zero.

The package integration is valid, but the adapter branch was not exercised by
the three fresh tasks. This result neither confirms nor refutes the panel-level
adapter gains. The arm is therefore a fallback rather than a leading finalist.

Receipt:
`research/ARC2_ADAPTER_ANCHORED_DEV_RESULT_20261102.json`.

The failed remote version is immutable. No retry or scoring submission was
issued; fixed local candidates are not remote-tested.

## Evidence

- selector comparison:
  `research/ARC2_ADAPTER_SELECTOR_COMPARISON_20261102.json`;
- three-panel summary:
  `research/ARC2_ADAPTER_SELECTOR_THREE_PANEL_20261102.json`;
- real A/C selector replay:
  `research/ARC2_ADAPTER_ANCHORED_ACTUAL_8F_20261102.json`;
- second real A/C replay:
  `research/ARC2_ADAPTER_ANCHORED_ACTUAL_31F_20261102.json`;
- anchored full panel:
  `research/ARC2_ADAPTER_TAIL_PUBLIC16_FULL_20261102.json`;
- corrected implementation:
  `src/arc2_anchored_consensus_selector.py`;
- corrected builder:
  `src/build_arc2_adapter_rule_sparse_anchored_candidate.py`.
