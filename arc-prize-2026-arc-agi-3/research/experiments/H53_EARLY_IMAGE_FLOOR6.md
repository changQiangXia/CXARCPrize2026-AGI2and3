# H53: Early-Level Image Floor 6

Registered at `2026-10-29 03:10 Asia/Shanghai` after the adaptive-floor v1
matched dev run.

## Observation

Only three games used image scale below 6 before level 4:

| Game | Dev result | Early records at image 4 |
| --- | --- | ---: |
| `r11l-495a7899` | regression | 19 |
| `sc25-635fd71a` | regression | 30 |
| `re86-8af5384d` | improvement | 7 |

No observed full win used image scale 4 before level 4. For the full-win
cohort, the first image-4 transition occurred at level 4 or later, or not at
all.

## Hypothesis

Levels 1-3 introduce mechanics and therefore benefit disproportionately from
visual detail. Keeping image scale at 6 or above through level 3, while
retaining the original floor 4 from level 4 onward, will protect early learning
and leave the observed late-game token savings intact.

## Candidate

- Directory: `kaggle_kernels/arc3_adaptive_floor_early6/`
- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-early6`
- Notebook SHA-256:
  `fcb241507551506d5b3fafac92f9d795af504a52eb06fd7844a494b625fe62ca`
- Control: adaptive-floor v1
- Control notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`
- Early levels: 1-3
- Early image floor: 6
- Late image floor: unchanged at 4
- Validator: `src/validate_arc3_adaptive_floor_early6_candidate.py`

## Pre-Registered Evaluation

- Panel: the same ten-game dev panel as adaptive-floor v1;
- one matched pass for direction;
- primary metric: paired mean official score;
- MDE: `+1.0` points;
- hard gates:
  - total completed levels do not decrease;
  - no existing full win becomes a non-win;
  - no fatal runtime regression;
  - `r11l` and `sc25` regain progress without losing the `re86` gain.

## Kill Rule

Reject if any existing win is lost, if the `re86` gain disappears without a
compensating gain in the two regression games, or if higher early image cost
causes timeout/action starvation.

## Risk

Fixed control-trace replay exposed two additional games (`ar25` and `sb26`)
that would have spent part of levels 1-3 below six under the replay's
controller state. This does not match the active trajectory, but it means this
candidate is less risk-isolated than H52. It should not be preferred solely
because of the attractive post-hoc split.

## Status

Static validation and wrapper tests passed. No kernel push, remote dev, or
competition score exists for this candidate.
