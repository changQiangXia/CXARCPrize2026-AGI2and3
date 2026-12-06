# H29: Form-D1 Scheduler Simulation

Recorded:

- UTC: `2026-10-25T06:33:00Z`
- UTC+8: `2026-10-25T14:33:00+08:00`

## Motivation

The cached `weitaoguo/affectify-arc-dfranzen-form-d1` public notebook reported
one public score observation around `32.61`. Its scheduler uses the linear-depth
Form formula:

```text
exp(0.2 * (level - 1))
* norm(total_levels)
* 2^(-actions / 100)
* clip((30000 / pace)^0.25, 0.25, 4)
* 2^(-(tokens / 124000)^2)
* (1 + remaining-level bonus / 8)
```

This differs from the already-tested D-prime formula.

## Pre-registration

- H1: matched fresh-first Form-D1 improves projected current-level completions
  over matched fresh-first base priority at the 9-hour horizon by at least
  `+1.0`, without reducing game admission or P50 coverage.
- Primary metric: projected current-level completions at `32,400s`.
- Secondary checks: `7,200s`, `21,600s`, started games, minimum active time,
  and handovers.
- Kill: less than `+1.0` at `32,400s`, any admission regression, or direction
  reversal at both shorter horizons.
- Cost ceiling: 12 minutes of local CPU.

## Boundary

This is an E3 replay/rate simulation using 15 measured profiles replicated to
110 games and public Kaplan-Meier completion curves. It is not hidden RHAE and
cannot authorize a candidate change by itself.

## Result

The local implementation matches the cached public notebook's Form formula to
`1e-12`.

Matched fresh-first simulation:

| Horizon | Base projected levels | Form-D1 | Delta | Started |
|---:|---:|---:|---:|---:|
| 7,200s | `85.2963` | `85.2963` | `0.0000` | `96/110` |
| 21,600s | `106.1380` | `105.2294` | `-2.9086` | `110/110` |
| 32,400s | `107.1192` | `107.2018` | `+0.0826` | `110/110` |

Form-D1 does not improve the 6-hour horizon and its 9-hour gain is only
`0.083` projected levels, far below the pre-registered `+1.0` MDE.

Decision: reject. The public `form-d1` score observation is not supported by a
matched scheduler proxy. Do not replace the current priority scheduler.

Artifacts:

- `research/ARC3_FORM_SCHEDULER_AUDIT.json`
- `research/ARC3_FORM_SCHEDULER_AUDIT.md`
- `research/ARC3_SCHEDULER_TRACKER.json`
