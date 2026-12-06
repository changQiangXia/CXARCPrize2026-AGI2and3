# ARC2 simple-program portfolio audit

Recorded:

- UTC: `2026-10-31T15:00:30Z`
- UTC+8: `2026-10-31T23:00:30+08:00`
- Decision: `reject_simple_program_hybrid`

## Portfolio

The strict, task-ID-blind portfolio contains:

- identity, D4 rotations/flips, and transpose;
- non-background crop;
- largest/smallest connected-component crop;
- global colour mapping;
- constant-output prediction;
- four gravity directions;
- connected-component size-rank recolouring.

A rule is accepted only when it reproduces every demonstration exactly.
Multiple valid rules must agree on every test output; otherwise the expert
abstains.

## Split coverage

| Split | Tasks | Applicable | Exact | Misses |
|---|---:|---:|---:|---:|
| public training | 1,000 | 18 | 18 | 0 |
| public evaluation | 120 | 0 | 0 | 0 |
| provided local test | 240 | 7 | 7 | 0 |

Important provenance boundary: all 240 local test IDs and test inputs also
occur in the public training split. This split is therefore a local schema
sample, not evidence about the private rerun distribution.

## Incremental TTT check

The first panel covered four local-test tasks where the DSL had coverage:

- `0d3d703e`;
- `1cf80156`;
- `1f85a75f`;
- `3c9b0459`.

The exact Qwen control with one serial worker solved all four:

- control: `4/4`;
- simple program: `4/4`;
- incremental gain: `0`.

The second panel covered the two gravity tasks:

- `1e0a9b12`;
- `3906de3d`.

Again:

- control: `2/2`;
- simple program: `2/2`;
- incremental gain: `0`.

Across six selected tasks, all DSL predictions were exact and attempt 1 was
preserved, but Qwen already solved every one. The symbolic portfolio has no
incremental value on the cases it covers.

## Decision

Do not integrate this portfolio into the candidate and do not request dev.
The result is useful negative evidence:

1. exact demonstration reproduction and positive coverage are necessary but
   not sufficient;
2. improvements must target outputs the Qwen baseline actually misses;
3. easy symbolic rules are already covered by the trained model;
4. future symbolic work needs genuinely harder task classes or a selector
   that repairs baseline failures.

## Evidence

- coverage:
  `research/ARC2_SIMPLE_PROGRAM_COVERAGE_20261031.json`;
- four-task TTT panel:
  `research/ARC2_SIMPLE_PROGRAM_TEST_PANEL_20261031.json`;
- gravity TTT panel:
  `research/ARC2_SIMPLE_PROGRAM_GRAVITY_PANEL_20261031.json`;
- implementation:
  `src/arc2_simple_program_expert.py`;
- tests:
  `tests/test_arc2_simple_program_expert.py`.
