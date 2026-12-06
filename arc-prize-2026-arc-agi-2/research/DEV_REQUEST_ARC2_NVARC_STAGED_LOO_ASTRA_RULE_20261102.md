# Dev request: ARC2 NVARC staged LOO Astra/rule

Recorded:

- UTC: `2026-11-02T01:22:00Z`
- UTC+8: `2026-11-02T09:22:00+08:00`

Status: `retired_after_confirm8_regression`

This request is superseded by
`DEV_REQUEST_ARC2_NVARC_ASTRA_RULE_NONLOO_20261102.md`. Do not use the staged
request without a new, larger non-regression confirmation.

## Candidate

Kernel:

`intoxicatinglips/arc2-nvarc-staged-loo-astra-rule`

Path:

`kaggle_kernels/candidate_arc2_nvarc_staged_loo_astra_rule/`

Notebook:

- bytes: `257,355`;
- SHA-256:
  `7627302a8a95172222a849f0d1a6fcb0503c3ee31b1732f9cad239e36df19f1c`;
- metadata SHA-256:
  `43a5618a29b0c4acb6781f1b66ef951732eaca33fc012f8c25ccbb2d959e5b30`;
- manifest SHA-256:
  `8d07aa3d8c671238b3426c4888a67c49ff7a5ab19ab318aff99b006224c60c10`.

The private/offline candidate is below the size limit and has no credentials
or task-ID dispatch.

## Local gates already passed

- source-bound staged four-task panel: control `25`, candidate `75`, zero
  selected losses;
- A-only and tail-enabled variants both `75`;
- full 120-task frozen CPU overlay replay: rank-fusion base `26.9444`,
  Astra/V23 `29.4444`, exact-rule union `29.4444`;
- Astra/V23 promotions: `3`; attempt-1 changes: `0`;
- rule-union promotions on public evaluation: `0`;
- full regression: `227 passed`;
- static validator: all checks pass.

## Requested dev

Request one `NvidiaL4` dev run of the exact candidate above, with no kernel
push from the agent until approved. The expected focused outputs are:

- `31f7f899_0`;
- `800d221b_0`;
- `eee78d87_0`.

After the run, inspect the downloaded receipt/status and terminal output. Do
not submit scoring without separate approval.

No remote action has been performed.
