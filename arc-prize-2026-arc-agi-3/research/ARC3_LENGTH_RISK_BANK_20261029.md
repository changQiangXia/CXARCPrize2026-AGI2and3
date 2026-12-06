# ARC3 length/context risk sample bank

Recorded at `2026-10-29 09:15 Asia/Shanghai`.

## Scope

The bank is built from the startup-hardened ten-game control run:

- 830 recorded responses;
- 10 game clusters;
- output cap `12,288` tokens;
- high-context stratum at `98,304` prompt tokens;
- near-limit stratum at `10,240` completion tokens.

No model generation or Kaggle request occurred while building the bank.

## Exposure

| Stratum | Count |
|---|---:|
| `output_limit` | 7 |
| `near_output_limit` | 4 |
| `high_context` | 166 |
| `post_context_trim` | 28 |
| `routine` | 629 |

Risk strata overlap, so these counts do not sum to 830.

The seven output-limit responses consumed `86,016` completion tokens. All
`7/7` immediate retries recovered with a tool call. Affected games are `ar25`,
`lp85`, `r11l`, `re86`, and `tu93`; `re86` contributes three events.

## Matched controls

Each positive is paired with up to two non-length responses from the same game.
Controls prefer:

1. the same request index within the turn;
2. the nearest analysis step;
3. the nearest prompt-token count;
4. the nearest completion-token count.

There are 14 positive-control links and 12 unique matched controls. The first
control for each positive is its immediate next response when that response
completed with a tool call; the second is the nearest normal same-game control.
The full bank therefore contains 19 unique cases: 7 positives and 12 controls.

## Use

This bank is for:

- verifying that output-limit failures enter the shortened retry path;
- verifying that dead reasoning is replaced by a short context stub;
- measuring false retry activation on matched normal tool-call responses;
- checking that the retry prompt and context cleanup do not inflate completion
  tokens or tool-call rates.

It is not a hidden-score estimator and cannot establish complete-game uplift.

Raw artifact:

`research/ARC3_LENGTH_RISK_BANK_20261029.json`
