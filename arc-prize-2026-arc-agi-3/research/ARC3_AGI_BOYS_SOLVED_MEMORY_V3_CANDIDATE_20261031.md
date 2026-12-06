# ARC3 AGI Boys Solved Memory v3 candidate

Recorded:

- UTC: `2026-10-31T07:10:00Z`
- UTC+8: `2026-10-31T15:10:00+08:00`
- Status: locally validated;
  `held_public_memory_family_within_noise`; dev not requested

## Candidate

- kernel: `intoxicatinglips/arc3-agi-boys-solved-memory-v3`
- directory: `kaggle_kernels/arc3_agi_boys_solved_memory_v3/`
- notebook SHA-256:
  `4e21b26d58fd1fa34e13e34d50e22a8a601c3ad03153128b922459c92bd94a27`
- notebook bytes: `673191`
- exact control:
  `intoxicatinglips/arc3-agi-boys-public-control`
- control notebook SHA-256:
  `2253c747fd68786077f400b1b889df9cc9917e16712686ced9e1494a22371140`
- public lineage: AGI Boys v83, historical public score `35.35`

## Exact delta

Only two notebook cells differ:

| Cell | Control | Treatment |
|---:|---|---|
| `0` | public-control identity | candidate identity |
| `30` | default profile `agi_control` | default profile `v3` |

All other 43 cells are source-identical.

The `v3` profile enables:

- solved-level memory;

and disables:

- solved-memory action prior;
- episodic memory;
- evidence loop/playbook;
- hypothesis probe;
- prediction gate;
- runtime postprocess;
- phase failure guard;
- tool-risk control;
- epistemic controller;
- goal predicate verifier;
- scheduler, concurrency, model, prompt, vision, and guard changes.

The complete AGI Boys v83 harness patch, public runtime settings, Qwen3.8
Flash Next target/draft models, 10-stream scheduler, image settings, action
guards, and persistent-function runtime remain unchanged.

## Evidence

Public-family evidence:

- exact AGI Boys v83 source: `35.35`;
- the public idea ledger reports four solved-level-memory submissions at
  `31.46`, `35.79` best, and `33.94`;
- these are noisy public observations of related families, not measurements
  of this exact combined candidate.

Earlier local solved-memory evidence:

- memory-v3 on the Duck/Franzen lineage scored `30.23` online;
- the memory attribution treatments did not show a stable positive mean;
- solved-level memory therefore has credible public support but unresolved
  hidden transfer.

This candidate is deliberately a clean single treatment on the strongest
public source. It is not another prompt/tool stack.

The public survey reports that none of the open memory-family scores exceeded
the unchanged baseline by more than the baseline's own run variance. Therefore
the candidate is held rather than treated as a dev finalist.

## Local validation

- candidate deterministic builder: pass;
- 45/45 cells accounted for;
- only cells `[0, 30]` changed;
- solved-memory module byte-exact with control;
- memory installer present once;
- `v3` enables memory and leaves action prior/evidence loop off;
- metadata private, offline, RTX, and pinned BYOD image;
- notebook below the 1 MB upload limit;
- no competition-submit call;
- nbformat valid;
- focused solved-memory and candidate tests: `15 passed`;
- full isolated regression at latest audit:
  `785 passed, 6 subtests passed`;
- validator: all checks pass.

Artifacts:

- `kaggle_kernels/arc3_agi_boys_solved_memory_v3/candidate_manifest.json`
- `research/ARC3_AGI_BOYS_SOLVED_MEMORY_V3_VALIDATION.json`

## Approval boundary

No push, dev, or scoring has been requested or performed.

The user gate remains active: this candidate is held until explicitly selected
for a matched dev after local work has been exhausted. If a dev is eventually
requested, the exact control should be
`arc3_agi_boys_public_control`, both on the same panel, with non-regression on
levels/full wins as the primary gate.
