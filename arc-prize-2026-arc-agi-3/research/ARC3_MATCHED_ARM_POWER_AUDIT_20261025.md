# ARC-AGI-3 Matched-Arm Sample-Size Audit

Created: `2026-10-25T09:14:58.658909+00:00`

The null uses two disjoint same-code pass subsets from the public Qwen3.6 Tufa benchmark. The power curve shifts treatment scores by a uniform amount. This calibrates sample size and gate behavior; it is not a simulation of fork/retry and not a hidden-score estimate.

## Gate

At least +1.0 paired mean final-score delta and a positive game-cluster 2.5% bootstrap lower bound.

## Results

| Panel | Passes/arm | Null delta SD | Null gate FP | Level FP | OR FP | Power at +0.5 | Power at +1 | Power at +2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `stable_screen` | 1 | 1.320 | 6.7% | 4.3% | 8.2% | 20.6% | 36.5% | 60.1% |
| `public_full` | 1 | 0.596 | 2.5% | 2.6% | 4.3% | 17.4% | 44.9% | 87.5% |
| `stable_screen` | 2 | 0.920 | 4.1% | 4.1% | 6.4% | 19.6% | 41.9% | 72.0% |
| `public_full` | 2 | 0.420 | 0.5% | 2.9% | 3.2% | 11.5% | 47.6% | 96.2% |
| `stable_screen` | 4 | 0.674 | 2.4% | 4.6% | 5.8% | 19.4% | 48.1% | 83.6% |
| `public_full` | 4 | 0.299 | 0.0% | 3.2% | 3.2% | 5.0% | 51.1% | 99.8% |
| `stable_screen` | 8 | 0.466 | 0.9% | 5.1% | 5.6% | 14.2% | 50.4% | 93.6% |
| `public_full` | 8 | 0.214 | 0.0% | 3.6% | 3.6% | 0.8% | 50.0% | 100.0% |

## Interpretation

- Four-pass `stable_screen` same-code false-positive rate: `2.4%`.
- Four-pass `stable_screen` power at true `+1`: `48.1%`.
- Four-pass `stable_screen` power at true `+2`: `83.6%`.
- Four-pass `stable_screen` completed-level gate same-code false positive: `4.6%`.
- Treating score and completed levels as equal OR entries raises the same-code false-positive rate to `5.8%`.
- Requiring an observed `+1` point estimate creates a conservative gate exactly at the acceptance margin.
- The plan therefore calls `+1` a promotion margin rather than an 80%-power minimum detectable effect.
- No remote threshold or condition may change after seeing a near miss. Confirmation, if needed, must be separately pre-registered.
- The score gate is mandatory. Completed levels are supporting and safety evidence, not an alternate promotion route.

## Decision

Four passes on the nine-game stable screen control same-code false positives at 2.4%, but a true uniform +1 effect clears the full gate only 48.1% of the time. A +2 effect clears it 83.6% of the time. The +1 threshold is therefore a promotion margin, not an 80%-power MDE. A near miss may justify a separately pre-registered confirmation, but must not trigger post-hoc threshold reduction or automatic Stage-2 entry. The completed-level gate has a 4.6% same-code false-positive rate, and using score and levels as equal OR entries would raise it to 5.8%. Completed levels therefore remain supporting and safety evidence, not an alternate score gate.
