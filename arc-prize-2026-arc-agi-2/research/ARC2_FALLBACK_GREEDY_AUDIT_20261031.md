# ARC2 unused-slot greedy fallback audit

Recorded:

- zero-shot completed: `2026-10-30T16:12:02Z`
- TTT completed: `2026-10-30T16:40:46Z`
- UTC+8: `2026-10-31T00:40:46+08:00`

## Decision

Close the deterministic greedy fallback branch. It is mathematically safe when
restricted to vacant attempt slots, but neither zero-shot nor TTT decoding
produced the truth for any of the eight public outputs that lacked a KGMon
candidate.

The ARC2 preferred candidate remains
`candidate_arc2_koushik_v1_astra_expert`. No candidate was rebuilt or promoted.

No Kaggle kernel, dev run, dataset upload, retry, or competition submission was
performed.

## Why this was worth testing

The full local pool covers 164/172 evaluation outputs. The remaining eight
outputs currently fall back to placeholders. Exact-match pass@2 is monotone in
unused slots: placing a new candidate in a vacant attempt cannot damage an
already occupied attempt. A successful filler would therefore be a
zero-regression improvement.

The fixed zero-candidate outputs were:

- `13e47133_0`, `13e47133_1`
- `271d71e2_0`
- `291dc1e1_0`
- `446ef5d2_0`
- `5dbc8537_0`, `5dbc8537_1`
- `6e4f6532_0`

## Zero-shot arm

The exact local Qwen3-4B checkpoint decoded eight D4/color views per output with
deterministic greedy generation. Candidates were grouped by exact-grid support
and ranked by KGMon.

| Task | Runtime | Outputs | Exact |
|---|---:|---:|---:|
| `13e47133` | 375.7s | 2 | 0 |
| `271d71e2` | 112.1s | 1 | 0 |
| `291dc1e1` | 137.6s | 1 | 0 |
| `446ef5d2` | 175.1s | 2 | 0 |
| `5dbc8537` | 86.3s | 2 | 0 |
| `6e4f6532` | 235.4s | 2 | 0 |

Total elapsed: `1,124.6s`.

All generated grids were valid. There were 2-8 unique candidates per output,
but the truth was absent not only from top two but from the complete generated
candidate set.

## TTT arm

The same decoder was repeated after an exact per-task LoRA TTT update. The base
LoRA state was restored before every task, so task adaptations could not leak
into later tasks.

| Task | TTT runtime | Total task runtime | Outputs | Exact |
|---|---:|---:|---:|---:|
| `13e47133` | 96.7s | 412.0s | 2 | 0 |
| `271d71e2` | 62.1s | 212.5s | 1 | 0 |
| `291dc1e1` | 61.9s | 100.1s | 1 | 0 |
| `446ef5d2` | 47.2s | 232.5s | 2 | 0 |
| `5dbc8537` | 55.1s | 152.4s | 2 | 0 |
| `6e4f6532` | 106.0s | 352.0s | 2 | 0 |

Total elapsed: `1,464.2s`.

TTT still produced zero exact matches. The truth was absent from every complete
candidate pool, so selector tuning could not recover these outputs.

## Interpretation

The eight outputs are not "almost selected" failures. The current model search
does not generate their truth even under deterministic fallback decoding with
task adaptation. More re-ranking, more views, or another greedy seed is not a
high-value use of compute.

Any further effort on these outputs needs a genuinely different generator or
verifier, such as:

- a different model family;
- executable/program-synthesis candidates checked against all demonstrations;
- a conservative structural repair with an independent validation mechanism.

It should not be a larger sweep of the same token decoder.

## Verification

- greedy/fallback unit tests: `3 passed`;
- complete ARC2 suite: `41 passed`;
- GPU returned to idle after the run;
- no occupied attempt was modified by this experiment;
- no remote action was authorized.

## Artifacts

- implementation: `src/audit_arc2_greedy_fallback.py`;
- tests: `tests/test_arc2_greedy_fallback.py`;
- zero-shot report:
  `research/ARC2_FALLBACK_GREEDY_ZEROSHOT_AUDIT_20261030.json`;
- TTT report:
  `research/ARC2_FALLBACK_GREEDY_TTT_AUDIT_20261031.json`;
- experiment ledger: `research/experiments/arc2_plan.json`.
