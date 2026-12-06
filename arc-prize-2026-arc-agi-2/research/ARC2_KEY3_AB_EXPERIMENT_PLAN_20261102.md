# ARC2 key-three Evgen A/B experiment

Recorded:

- UTC: `2026-11-02T13:38:00Z`
- UTC+8: `2026-11-02T21:38:00+08:00`

Status: `complete_mixed_transfer_semantic_only`

## Fixed panel

The panel was fixed before the first GPU pass:

- `3dc255db`: tests the 10-vote synthetic pixel repair;
- `4c7dc4dd`: tests the secondary dual-metric runner-up hedge;
- `b5ca7ac4`: tests the horizontal framed-object expert and its interaction
  with the model pool.

These tasks are not selected by private-row truth at inference. Public labels
are used only after candidate generation for the audit.

## Runtime

- one RTX 4080 SUPER worker;
- Pass A then Pass B, never concurrently;
- each pass capped at 45 minutes;
- identical Evgen V21 model math to the prior two-task smoke;
- independent A/B seeds:
  - A `42 / 1 / 2`;
  - B `137 / 17 / 29`.

## Intermediate A evidence

Pass A completed all three tasks:

| Output | Candidate files | Truth rank KGMon | Truth rank aug-NLL | Truth rank probmul |
| --- | ---: | ---: | ---: | ---: |
| `3dc255db_0` | `8` | `4` | `4` | `4` |
| `4c7dc4dd_0` | `11` | absent | absent | absent |
| `4c7dc4dd_1` | `8` | absent | absent | absent |
| `b5ca7ac4_0` | `12` | `2` | `1` | `1` |

This confirms the panel is informative:

- `b5ca` has a real model candidate and is also solved by demonstration
  semantics;
- `3dc` needs an independent B pool or a high-quorum repair;
- both `4c` outputs are absent from A and require B candidate generation.

## Intermediate B evidence — updated 21:54 +08:00

Pass B completed `3dc255db`:

- 7 candidate files;
- truth absent from KGMon, augmentation-NLL, and probmul rankings;
- combined A+B high-quorum synthesis changed pixels but its result was not
  distinct from the incumbent attempts and was not exact;
- the conservative guard therefore abstained.

This is direct negative transfer evidence for the `3dc` gain observed on the
Woguoat/NVARC pool. The mechanism remains zero-loss on the actual Evgen panel,
but `3dc255db_0` must no longer be counted as likely reproduced by the new
candidate. The other two tasks remain in progress.

## Final result

Completed:

- Pass A `679.83 s`, 29 candidate files;
- Pass B `604.97 s`, 28 candidate files;
- total `1,284.80 s` (`21.41 min`);
- three tasks / four outputs, all terminal;
- attempt-1 changes `0`;
- malformed grids and traceback `0`.

Scores:

| Arm | Units | Solved outputs |
| --- | ---: | --- |
| structural A+B | `0/3` | none |
| + aggressive guard | `0/3` | none |
| + horizontal semantics | `1/3` | `b5ca7ac4_0` |
| final aggressive composite | `1/3` | `b5ca7ac4_0` |

Mechanism verdicts:

- `b5ca` semantics: **promote**. Pass A contains the exact truth, but pooled
  structural selection loses it; semantics restores it.
- `3dc` high-quorum pixel: **reject as primary**. Truth is absent from both
  passes and synthesis is not exact.
- `4c` secondary/dual-metric hedge: **shadow only**. It does not trigger on the
  actual pool.

This run changed the finalist decision to the safe structural-semantic package:

`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`.

## Acceptance

The replay must show:

- both A and B pools present;
- all task outputs terminal;
- attempt-1 changes `0`;
- no changed-wrong output;
- no malformed grid or traceback;
- all new changes are explained by the intended guard or semantic mechanism.

A pass that does not reproduce a local Woguoat gain is not a failure by itself;
it directly measures transfer to the actual Evgen schedule.

## Authorization

Local GPU only. No Kaggle kernel, dataset, dev, or scoring action is authorized.
