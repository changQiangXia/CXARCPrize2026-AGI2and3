# ARC2 structural V23 full-public audit

Recorded:

- UTC: `2026-11-01T14:45:46Z`
- UTC+8: `2026-11-01T22:45:46+08:00`

Status: `passed_ready_for_user_approved_dev`

## Source

The public kernel
`evgendvorkin/arc-2-2026-6-6-local-boyko-nvarc` was refreshed after its
2026-11-01 update.  The source changed from the cached 4/4 version to the
new 6/6 local V23 final.

- notebook SHA-256:
  `e6ec0fb064aff753b6e40ac205061e43d2ccfd5c73eeb55f90daada1bbff6c37`
- metadata SHA-256:
  `a697bf9fa6e5a07ceac8b770b268bd5c8b743612ee7b107428f70090b97e18f2`

The relevant new mechanism is a pure-CPU pair of verified structural experts:

- aligned diagonal markers with perpendicular diagonal rays;
- directional channel filling with obstacle-shadow preservation.

The original implementation was audited and ported without task IDs:

- `src/arc2_structural_v23_experts.py`
- SHA-256:
  `c74e5b8cb88cfe026f2550bde3ba31a6878ff0d458b57e19249e4bc16911ace3`

## Verification protocol

For each public-evaluation task:

1. fit only on that task's demonstrations;
2. require a model to reproduce every demonstration exactly;
3. remove each demonstration in turn and require the remaining fit to produce
   exactly one output equal to the held-out demonstration;
4. apply the full fit to the test input only if the leave-one-out check passes;
5. require one unique test output;
6. never modify `attempt_1`;
7. open labels only after candidate generation is frozen.

This is a rule-induction and verification mechanism, not a selector threshold.

## Result

Audit artifact:

- `research/ARC2_STRUCTURAL_V23_FULL_PUBLIC_AUDIT_20261101.json`
- SHA-256:
  `058e42d0c981228691ad93fff0b8e7efbd4e48be10d0696a925bb29e2178b437`

| Metric | Control | Treatment |
| --- | ---: | ---: |
| Task-normalized public score | `27.7778` | `29.4444` |
| Solved outputs | `45/172` | `47/172` |

Delta: `+1.6667` task-normalized points.

Activations:

| Output | Expert | Result |
| --- | --- | --- |
| `b9e38dc0_0` | directional channel | exact, truth absent from control |
| `db695cfb_0` | diagonal geometry | exact, truth absent from control |

- changed outputs: `2`;
- exact gains: `2`;
- output losses: `0`;
- `attempt_1` changes: `0`;
- malformed grids: `0`;
- CPU runtime for all 120 tasks: about `2.64s`.

An additional safety probe over the complete 1,000-task / 1,076-output
ARC-AGI-2 training corpus produced `0` activations, `0` false positives and
`0` errors in about `0.56s`.  It therefore adds no evidence of breadth, but
also shows that the two evaluation activations are not produced by a loose
rule that routinely fires on unrelated tasks.

## Candidates

### Safe finalist

`kaggle_kernels/candidate_arc2_koushik_v1_astra_structural_v23/`

- kernel:
  `intoxicatinglips/arc2-koushik-v1-astra-structural-v23`;
- base: exact Koushik v1 + Astra lineage (`33.89` observed public LB);
- D4 Astra remains first;
- structural V23 experts run after D4;
- notebook SHA-256:
  `32ea679156e63fc29f222522d68dee2e8e31a19837005f565f8263a4e45da77c`;
- metadata SHA-256:
  `87a72f1e1181ed991659eb00602be15b465fa57783b385397d107935df616fed`;
- manifest SHA-256:
  `4b595cc44ce42cf627bb8418a3e5a5aab71f159d6b58514a367c7e110fa9a236`.

### Composite finalist

`kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra_structural_v23/`

- kernel:
  `intoxicatinglips/arc2-d4-adapter-anchored-astra-structural-v23`;
- base: anchored D4 adapter candidate;
- order: anchored adapter selection, D4 Astra, structural V23;
- notebook SHA-256:
  `aae8f2c366d0cf5076c4903bec20cf20814005665e669bfaae68d32f73ff6504`;
- metadata SHA-256:
  `990b2251dda417aff21a5a76ff31c8641d2893221bed4f4e82a209829295f77b`;
- manifest SHA-256:
  `f46b7868b44739067abe90d845157eed065d7fb45afeb505148febcbd536e471`.

The adapter segment keeps its earlier separate held-out evidence.  The
structural overlay was measured on the frozen neural control and is
orthogonal to the adapter selector.

## Safety

Both candidates:

- freeze `attempt_1`;
- modify only `attempt_2`;
- fail open to the pre-expert submission;
- contain no task-ID dispatch;
- contain no credentials;
- disable internet and remain private.

## Decision

The structural-v23 mechanism passes the full public-evaluation gate and is
eligible for a user-approved matched dev run.

No kernel push, remote dev run, dataset upload, or scoring submission was
performed as part of this audit.
