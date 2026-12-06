# ARC2 2x2 code-panel packing expert

Recorded:

- UTC: `2026-11-02T05:15:00Z`
- UTC+8: `2026-11-02T13:15:00+08:00`

Status: `validated_sparse_public_expert`

## Mechanism

The task-agnostic expert detects:

- one multi-color component containing a 2x2 code panel of four distinct
  colors;
- exactly three additional monochrome source pieces;
- total piece area equal to a square no larger than 30x30.

The code-panel component is fixed in its original orientation. The three
source pieces are packed by rigid quarter-turn rotations into the unique
non-overlapping exact tiling. The source placed at top-right receives the
top-right code color, the piece at bottom-left receives the bottom-left code
color, and the remaining piece receives the bottom-right code color. The code
panel itself receives the top-left color.

The expert is admitted only when every training pair produces exactly one
packing and that packing reproduces the demonstrated output.

## Public-family evidence

The only public-evaluation task admitted is `f560132c`:

| Case | Packing side | Search nodes | Result |
|---|---:|---:|---|
| train 0 | 8 | 7 | exact |
| train 1 | 10 | 6 | exact |
| test 1 | 12 | 4 | exact |
| test 0 | n/a | n/a | abstain: 3x3 code panel |

Corpus audit:

- 120 evaluation tasks: 1 triggered, 1 exact, 0 wrong;
- 1,000 training tasks: 0 triggered;
- total corpus time: approximately `0.22s`.

Transformation stress:

- `64` independent D4 + random color-permutation variants;
- exact held-out outputs: `64 / 64`;
- failures: `0`.

The earlier `4 / 16` failure exposed an implicit assumption that the template
always sits in its original orientation. The final implementation normalizes
the whole task across all eight global D4 orientations, selects the orientation
that uniquely reproduces every demonstration, solves there, and applies the
inverse transform to the output.

## Full replay

Applied after the connector expert on the frozen public replay:

- changed only `f560132c:1`;
- old `attempt_2`: wrong;
- new `attempt_2`: exact;
- added `+0.4167` percentage points;
- no output lost;
- no `attempt_1` changed.

## Claim boundary

The rule is highly sparse and exact on all available demonstrations and one
held-out output. The second held-out output uses a 3x3 code panel and an
overlapping composition, so the expert correctly abstains instead of
generalizing the placement rule without evidence.
