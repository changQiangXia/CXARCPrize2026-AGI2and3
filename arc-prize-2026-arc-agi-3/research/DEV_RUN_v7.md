# ARC-AGI-3 v7 Multi-game Baseline

Analyzed:

- UTC: `2026-10-21T19:38:52Z`
- UTC+8: `2026-10-22T03:38:52+08:00`

Status: completed non-submission dev run; technical chain passed, but the
D-prime scheduler hypothesis was not actually exercised as intended.

## Purpose

Establish a contention-aware development baseline before changing the D-prime
scheduler. The v4-v6 stagnation interventions were intended to be disabled.

## Configuration

- 15 public games
- 1 pass per game
- Concurrency: 10
- Per-game runtime: 10 minutes
- Priority gate: 10 active streams
- Model/serving: Qwen3.8-Flash-Next, SGLang/Pennyroyal, RTX PRO 6000
- Non-submission, internet disabled

Panel:

`ft09, tr87, cn04, sp80, g50t, ka59, ls20, tn36, vc33, lp85, re86, sk48,`
`tu93, wa30, lf52`.

## Aggregate result

- Benchmark wall-clock: 20m 16s
- Mean RHAE: `7.008`
- Median RHAE: `4.198`
- Completed levels: `19`
- Full-game wins: `0`
- Games with positive score: `10/15`
- Actions: `795`
- Action-attributed generated tokens: `589,959`
- Full response completion tokens from request logs: `630,794`
- Completion tokens omitted by action-level accounting: `40,835` (`6.5%`)
- Same-15 public four-pass mean: `43.932`

The public baseline uses a much longer allocation contract. The `7.01` versus
`43.93` comparison therefore describes the short-dev regime and is not a
candidate-quality estimate.

## Per-game result

| Game | RHAE | Levels | Actions | Full completion tokens | public 4-pass mean |
|---|---:|---:|---:|---:|---:|
| `ft09` | 47.62 | 4/6 | 73 | 49,535 | 86.90 |
| `ls20` | 10.42 | 2/7 | 73 | 50,830 | 26.88 |
| `vc33` | 8.49 | 2/7 | 51 | 39,996 | 80.36 |
| `lp85` | 8.33 | 2/8 | 24 | 44,304 | 100.00 |
| `tr87` | 8.27 | 2/6 | 144 | 48,291 | 92.31 |
| `re86` | 7.63 | 2/8 | 101 | 48,963 | 62.91 |
| `cn04` | 4.76 | 1/6 | 32 | 38,612 | 26.19 |
| `tu93` | 4.20 | 2/9 | 51 | 41,465 | 83.74 |
| `ka59` | 3.57 | 1/7 | 21 | 39,027 | 18.79 |
| `lf52` | 1.82 | 1/10 | 34 | 37,111 | 1.82 |
| `g50t` | 0.00 | 0/7 | 29 | 51,688 | 9.25 |
| `sk48` | 0.00 | 0/8 | 29 | 33,333 | 0.00 |
| `sp80` | 0.00 | 0/6 | 42 | 30,144 | 13.10 |
| `tn36` | 0.00 | 0/7 | 62 | 37,042 | 53.52 |
| `wa30` | 0.00 | 0/9 | 29 | 40,453 | 3.22 |

Short-run versus public long-budget game-rank Spearman correlation is `0.738`.
This is descriptive only and cannot validate scheduling.

## Scheduler result

The outer solver semaphore and the internal priority gate were both set to 10.
Because the panel has 15 games:

- 10 sessions entered first and ran for about 10 minutes;
- the remaining 5 waited on the outer semaphore and started at about 10 minutes;
- each game still received about 10 minutes of active runtime;
- the five delayed games were `ft09`, `re86`, `ls20`, `g50t`, and `tr87`.

The delayed group scored `14.79` mean versus `3.12` for the first group, but
this is not causal scheduler evidence: the groups contain different games, and
the second group ran with only five active streams.

More importantly, the D-prime scheduler's main handover point is context trim.
The maximum observed prompt in every game was only `57,756` to `94,684` tokens,
below the approximately `118k` effective context budget. No context trim or
priority handover occurred. Therefore v7 did **not** test the D-prime
cross-game reallocation logic.

## Configuration discrepancy

The candidate notebook's `setup_env` has duplicate keys. The final effective
values are:

- `ARC3_STAGNATION_BATCH_LIMIT=1`
- `ARC3_STAGNATION_REGROUND=1`

This contradicts the run plan's statement that both were disabled. No
stagnation guard message appears in the transcripts, and per-level spend did
not reach the configured action/token thresholds, so there is no observed
behavioral trigger. The run is still not a clean configuration baseline.

## Boundary timeouts

- The log contains 11 unique analyzer timeout messages, concentrated at the
  global ~600s and ~1200s slice boundaries.
- 12 of 15 per-game request logs contain one more request than response.
- These are preemption/stop-boundary failures, not evidence of a dead endpoint.
- A small end-of-slice request margin is needed to avoid launching work that
  will immediately be cancelled.

## Interpretation

Established:

- the full 15-game non-submission chain completes and writes all 15 benchmark,
  event, transcript, prompt, request-log, diagnostic, and movie artifacts;
- the short 10-minute budget is insufficient for the long-budget public result;
- `ft09` reaches 4/6 levels and `ls20` 2/7 under this budget;
- `g50t` used 10 minutes and 51,688 completion tokens for zero levels;
- action-level benchmark token accounting undercounts full model generation.

Not established:

- whether D-prime improves scheduling;
- which first-wave admission order is better;
- whether the observed first-wave/second-wave score difference is causal;
- hidden-set performance.

## Next experiment requirement

If a scheduler validation run is later approved, it must:

1. set the outer solver concurrency above the number of waiting games, e.g. 15,
   while keeping `ARC3_MAX_ACTIVE_STREAMS=10`;
2. use a clean guard configuration with duplicate keys removed;
3. use at least a 1200-second per-game slice so the measured first context
   trims, projected between roughly 548 and 997 seconds, can occur;
4. reserve an end-of-slice margin for graceful request cancellation;
5. record all admission, trim, handover, completion, and stop events;
6. compare the same game set and allocation against an untouched scheduler.

This should not be launched without explicit user approval.
