# H66: Pure Summary/Current Rescue

Registered at `2026-10-29 05:26 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_pure_summary_current/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current`
- Policy base:
  `intoxicatinglips/arc3-memory-v3-startup-hardened`
- Notebook SHA-256:
  `e8f0ec74774fda40750ee5d64d2804712fda9444f0bf97ac9c3270c86fa95763`
- Notebook bytes: `628,660`

H66 is the minimal post-zero rescue package.

Starting from startup-hardened memory-v3, it adds exactly four cells:

1. H57 pure length-truncation retry patch;
2. H63 structured summary prompt patch;
3. H64 deterministic CURRENT normalizer patch;
4. one pure summary environment activation cell.

All adaptive context, dynamic drain, dynamic image scale, adaptive module, and
adaptive circuit-breaker cells are removed rather than merely disabled.

## Preserved

- startup preflight and scorecard admission hardening;
- solved-level memory;
- original memory-v3 game policy;
- scheduler and model;
- embedded harness patch;
- `MULTIMODAL_UPSCALE=10`.

The pure activation enables:

- summary interval `8192`;
- summary turn context;
- summary-aware drain boundary;
- summary replacement;
- summary thinking off;
- 12,288-token summary generation cap;
- dead-reasoning stub;
- seven-field handoff prompt.

## Validation

All original startup-hardened cells are preserved byte-for-byte except the
title. H66 has 31 cells versus 27 in the policy base, with extras at indexes
`[7, 8, 9, 24]`.

Validation confirms:

- no `arc3_adaptive_context_budget.py`;
- no `arc3_composite_circuit_breaker.py`;
- no adaptive capture or activation cell;
- the three summary/CURRENT patch cells are unique;
- solved memory, harness patch, and gameplay policy spans are exact;
- notebook, metadata, and manifest hashes match;
- no remote authorization.

The shared rescue deployment audit also confirms all five H66-H70 candidates
have exact:

- competition source `arc-prize-2026-arc-agi-3`;
- Pennyroyal and TAAF source datasets;
- Flash-Next target and drafter model sources;
- RTX PRO 6000, GPU-on, TPU-off, internet-off, private, pinned-BYOD profile;
- no submit command, external download command, or secret pattern.

The same audit checks gateway wait `3600s`, game-list retry `5`, start-RESET
retry `4`, keepalive `540s`, and server startup `3300s`.

Deployment artifact:
`research/ARC3_RESCUE_DEPLOYMENT_AUDIT.json`

A temporary patched-harness fake-agent test executed the real rolling-summary
method after applying all three source patches. Both summary policies preserved
the generated facts, repaired `CURRENT` to `step 142` and
`status=SAME_LEVEL`, and retained the handoff prompt. Replacement reduced
history to two control messages; conservative compaction appended the summary
pair to four messages.

Runtime artifact:
`research/ARC3_PURE_SUMMARY_RUNTIME_CHECK.json`

Prompt transfer was also repeated on 40 startup-hardened checkpoints: H63
beat H62 by `10.99pp` fact recall and `37.50pp` field coverage. CURRENT repair
then added `2.17pp` fact recall while removing all detected missing/status
contradiction cases.

## Pre-registered evaluation

Pair startup-hardened memory-v3 against H66 on the exact ten-game panel, one
pass each.

Primary gates:

- both arms complete ten games;
- no lost full win;
- summary acceptance and CURRENT consistency;
- no summary-driven action starvation;
- paired score and completed levels;
- no systemic startup failure.

## Kill rule

Reject H66 if any summary causes starvation, loses an incumbent win, suppresses
completed levels, or if the package shows a startup/scorecard failure.

## Status

Builder, 37 fail-closed validation checks, and the patched fake-agent runtime
test pass. No remote dev or score exists.
