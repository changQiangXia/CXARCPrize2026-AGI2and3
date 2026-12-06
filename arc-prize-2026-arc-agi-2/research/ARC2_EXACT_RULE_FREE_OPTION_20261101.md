# ARC2 exact-rule duplicate-slot free option

Recorded:

- UTC: `2026-11-01T14:53:24Z`
- UTC+8: `2026-11-01T22:53:24+08:00`

Status: `passed_local_gate_ready_for_user_approved_dev`

## Mechanism

The MIT-0 exact-rule library from
`christopherdaleman/arc-proof-search-trm-2026-source` generates candidates
only from each task's demonstrations and test input.  A candidate is used only
when every rule that fires produces the same grid.

- source:
  `research/public_refresh_20261101/trm_source_cd/merge_agreement.py`
- SHA-256:
  `647aaec3ff85863e174095074a9b068b9e99875394727a2f426586b0458d6c12`
- license: `MIT-0`

The application gate is deliberately narrower than the public merger:

```text
if attempt_1 == attempt_2:
    replace attempt_2 with the unique exact-rule grid
else:
    leave the output unchanged
```

This is monotone for the competition's exact-match metric:

- if the repeated grid is correct, `attempt_1` still scores;
- if the repeated grid is wrong, the second duplicate was already uninformative;
- therefore a wrong rule cannot reduce the output's score.

`attempt_1` is byte-frozen and the whole overlay fails open.

## Full training audit

Audit artifact:

- `research/ARC2_EXACT_RULE_FREE_OPTION_20261101.json`
- SHA-256:
  `118cc022dffc130152b948ea5689ff1b3ecd936a400a44a96bfd0a0f6e4cc979`

| Metric | Result |
| --- | ---: |
| ARC-AGI-2 training tasks | `1,000` |
| Training outputs | `1,076` |
| Activated outputs | `310` |
| Unique rule predictions | `310/310` |
| Exact predictions | `310/310` |
| Wrong predictions | `0` |
| Errors | `0` |
| Runtime | `88.04s` |

This is strong precision evidence, although the rules were developed from
broad official ARC corpora and this probe is not a final hidden-score claim.

## Test-shaped probe

On `arc-agi_test_challenges.json`:

- tasks: `240`;
- outputs: `259`;
- activated outputs: `68`;
- unique predictions: `68/68`;
- exact predictions: `68/68`;
- wrong predictions: `0`;
- errors: `0`;
- runtime: `22.04s`.

The 240 test challenges are content-identical to public training tasks, so the
public training solutions provide post-generation labels.  All 68 predictions
are exact.  Final inference still does not use task IDs or stored answers.
A synthetic all-duplicate submission property test filled all 68 slots,
changed no non-duplicate output, kept `attempt_1` unchanged, and raised no
errors.

## Candidate

`kaggle_kernels/candidate_arc2_koushik_v1_astra_structural_free_option/`

- kernel:
  `intoxicatinglips/arc2-koushik-v1-astra-structural-free-option`;
- parent: Koushik v1 + Astra + structural V23;
- notebook SHA-256:
  `bc516533b2f8a83acbdec2520ded407889c04bf5451cac3359986eaad56f13d4`;
- metadata SHA-256:
  `fd78d0f5a5e10d1a87a1e1753924f1def44917bf3b7b09575fcb94c8148e810a`;
- manifest SHA-256:
  `9573ab6e789a10da982f1e7c850548a3cac95ad650f30f121950f6ab366dd5ce`;
- notebook size: `849,944` bytes.

Static validation passed every check, including:

- duplicate-only gate;
- unique prediction requirement;
- attempt-1 freeze;
- attempt-2-only writes;
- fail-open;
- no task-ID dispatch;
- no credentials;
- private/offline package;
- embedded source and manifest hashes.

### Anchored composite free option

`kaggle_kernels/candidate_arc2_d4_anchored_free_option/`

- kernel:
  `intoxicatinglips/arc2-d4-anchored-structural-free-option`;
- parent: anchored D4 adapter + Astra + structural V23;
- notebook SHA-256:
  `067bc584a405d8e697035237cc85e1ce82d2d6e4375fef86500206489713b39e`;
- metadata SHA-256:
  `69070a6c37a1c825425ffbb17200780bda4048ad99030b5751d00130a5cf6a89`;
- manifest SHA-256:
  `884a44fd23bf0ef08846ced4942e2deb1ab8319660864717767467c1429fdc8a`;
- notebook size: `993,363` bytes;
- static validation: all checks passed.

The composite remains below one megabyte while preserving the adapter,
structural experts, exact-rule option, fail-open guards, and attempt-1 freeze.

### Aggressive exact-rule candidate

`kaggle_kernels/candidate_arc2_koushik_astra_aggressive_exact_rules/`

- kernel:
  `intoxicatinglips/arc2-koushik-astra-aggressive-exact-rules`;
- parent: Koushik v1 + Astra + structural V23;
- unique exact rule always fills `attempt_2`;
- `attempt_1` remains frozen;
- notebook SHA-256:
  `984f9cae589f4aaac91b0ee855c266f5892f1a38d8330e943108be9a7f06463c`;
- metadata SHA-256:
  `d222281e634ec1b21adff90c3470338c7e54123eeb3b244f9dbdf1a0a527ea75`;
- manifest SHA-256:
  `a2bd7a3d079a08056947a8f1caf884cdbb62f725ad3062197476d1c0816bd8b4`;
- notebook size: `849,390` bytes;
- static validation: all checks passed.

On the test-shaped 240 tasks, all `68/68` unique rule outputs match the public
training solutions.  On the 1,000-task training corpus, all `310/310`
activated outputs are exact.  Final inference still derives each rule from the
task demonstrations and test input; it does not use task IDs or stored answers.

## Decision

This is the strongest current hidden-test hedge:

- it cannot lower the exact-match score;
- it changes only otherwise duplicated attempts;
- the rule library is exact and unambiguous on all 310 activated training
  outputs;
- it produces 68 unique test-shaped candidates that the V23 structural
  experts alone did not produce.

No Kaggle push, dev run, dataset upload or scoring submission was performed.
