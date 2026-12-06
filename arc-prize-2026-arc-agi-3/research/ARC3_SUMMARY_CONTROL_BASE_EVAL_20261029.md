# ARC3 summary prompt evaluation on startup-hardened base

Recorded at `2026-10-29 05:51 Asia/Shanghai`.

## Scope

The prior summary-prompt development panel came from adaptive-floor requests.
H66/H68 now use startup-hardened memory-v3, so this repeat evaluates the same
prompt contracts on the correct policy base.

- source: `arc3_memory_v3_startup_hardened_v1`;
- 40 checkpoints across ten games;
- local `Qwen/Qwen3-1.7B`;
- greedy decoding, 384-token cap;
- no training or remote action.

## Results

| Prompt | Fact recall | Field coverage | Mean chars | Budget pass |
|---|---:|---:|---:|---:|
| generic | 22.10% | 50.36% | 1143.4 | 22.5% |
| H62 compact | 35.12% | 49.29% | 710.8 | 90.0% |
| H63 handoff | **46.11%** | **86.79%** | **587.1** | **97.5%** |

H63 versus H62:

- fact recall `+10.99pp`, game-cluster 95% interval
  `[+6.33pp, +15.49pp]`;
- field coverage `+37.50pp`, interval
  `[+33.21pp, +42.14pp]`;
- summary length ratio `0.826`.

H63 versus generic:

- fact recall `+24.01pp`;
- field coverage `+36.43pp`;
- length ratio `0.513`.

## CURRENT repair transfer

After the deterministic CURRENT repair:

- fact recall rises another `2.17pp`;
- field coverage is unchanged;
- mean length grows `16.8` characters;
- all four missing level/step contracts are removed;
- both pre-repair status contradictions are removed.

The repair also exposed and fixed a real wording edge case:
`Progress: successful` was not matched by the prior `success` pattern.

## Raw artifacts

- cases:
  `research/ARC3_SUMMARY_CONTROL_BASE_CASES_20261029.json`
- prompt results:
  `research/ARC3_SUMMARY_PROMPT_CONTROL_BASE_EVAL_20261029.json`
- CURRENT simulation:
  `research/ARC3_SUMMARY_CURRENT_NORMALIZER_SIMULATION_20261029.json`

## Claim boundary

This confirms prompt transfer on the intended ten-game policy base. It does not
establish full-game score improvement.
