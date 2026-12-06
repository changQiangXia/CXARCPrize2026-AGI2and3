# ARC3 Short-Prefix Control Prior Audit

Recorded:

- UTC: `2026-10-25T08:36:48Z`
- UTC+8: `2026-10-25T16:36:48+08:00`

## Question

Should the cross-level top3 control prior rank actions from short level
prefixes instead of all actions across solved levels?

The hypothesis was that early level actions are more transferable than the long
tail, which may mostly encode within-level routes.

## Method

Source: 25 verified public routes and the existing cross-level transition rows.

For each control-leading transition:

- `all_history`: frequency over every prior control action;
- `prefix5`: frequency over the first five controls of each prior level;
- `prefix10`: frequency over the first ten controls of each prior level;
- recency breaks frequency ties;
- retain three candidates.

Evaluated on route-first action match and immediate gameplay-change coverage.

## Results

| Policy | Rows | Top1 | Top3 | Any effective in top3 |
|---|---:|---:|---:|---:|
| all-history | `94` | `40.4%` | `80.9%` | `98.9%` |
| prefix5 | `94` | `42.6%` | `80.9%` | `95.7%` |
| prefix10 | `94` | `43.6%` | `80.9%` | `96.8%` |

Prefix10 versus all-history:

- top1 point delta: `+3.73` points;
- per-game top1 W/T/L: `5/10/2`;
- game-cluster bootstrap 95% CI: `[-1.67, +9.31]` points;
- top3 recall delta: `0.00`;
- effective-top3 rate delta: `-2.13` points.

## Decision

`keep_all_history_top3`.

The short-prefix prior changes candidate ordering but does not improve the
candidate set's recall. Its top1 improvement is uncertain and comes with a
small reduction in immediate-effect coverage. It is not integrated into the
candidate and does not justify another standalone candidate.

## Claim boundary

This is a public-route cross-level proxy. It is not complete-game RHAE or
hidden-score evidence.

## Artifacts

- `src/audit_arc3_opening_action_transfer.py`
- `tests/test_audit_arc3_opening_action_transfer.py`
- `research/ARC3_OPENING_ACTION_TRANSFER.json`
