# ARC2 geometric DSL screen

Recorded:

- UTC: `2026-11-01T06:28:00Z`
- UTC+8: `2026-11-01T14:28:00+08:00`

Status: `reject_shallow_dsl_for_24_panel`

## Scope

Used the public Leg C AST/sandbox runtime without the code model. For each of
the 24 D4 confirmation tasks, generated `1,276` deterministic programs:

- identity, D4 geometry, crop-to-content;
- gravity in four directions;
- tile/upscale variants;
- single color replacement and swap;
- geometry composed with single color rewrites.

Only demonstration pairs and test inputs were available to the sandbox.
Evaluation labels were used after all programs were frozen.

## Result

- tasks: `24`;
- programs: `30,624`;
- verified programs: `0`;
- CPU wall time: `26.61s`;
- exact outputs: `0`.

This is a negative screen for shallow geometry/colour programs on the current
confirmation panel. It does not reject the public 7B code-model Leg C path,
which can synthesize deeper compositional programs.

## Object-level extension

The same sandbox was extended with 58 object-aware programs per task:

- largest/smallest object extraction;
- object repaint and erase;
- object grid extraction;
- bounded object moves.

On the 24-task confirmation panel, one task (`1f85a75f_0`) had two verified
programs that produced the exact control-solved grid. On the full 120-task
public-evaluation set, all 120 tasks and all 6,960 object programs completed
with **0 verified tasks and 0 verified programs**. The object-only layer
therefore adds no public coverage and is not integrated.

An expanded 376-program/per-task object-plus-geometry pass on the 24-task
panel found four verified programs, all for the same already-solved
`1f85a75f_0`; no new output was recovered.

## Artifacts

- extracted public source:
  `/root/arc2_artifacts/induction/arc_induction_v2.py`;
- sandbox runtime:
  `/root/arc2_artifacts/induction/geometry_search/_dsl_runtime.py`;
- plan:
  `research/experiments/plans/arc2_geometric_dsl_screen.json`.

No Kaggle API action, kernel push, dev run, dataset upload, or submitted
scoring was performed.
