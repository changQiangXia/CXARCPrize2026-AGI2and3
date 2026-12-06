# ARC3 BYOD Matched Dev Result

Recorded: `2026-10-26T17:30:00Z`

## Runtime

Both arms completed successfully:

- control: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook` version 11;
- treatment: `intoxicatinglips/arc3-agi-boys-cache-safe-noop-guard` version 5;
- exact GPU in both preflights:
  `NVIDIA RTX PRO 6000 Blackwell Server Edition, 97887 MiB`;
- target shards: 38;
- draft shards: 2;
- CUDA serving stack: Torch `2.13.0+cu130`;
- all ten panel games produced valid records;
- no competition scoring submission was made.

The BYOD image change fixed worker admission. Both model servers reached
`ready`; the control took about 1590 seconds and the treatment about
705 seconds.

## Observed panel result

| Arm | Levels | Local RHAE proxy | Actions | Generated tokens |
| --- | ---: | ---: | ---: | ---: |
| control | 37 | 325.100 | 1,072 | 687,660 |
| treatment | 57 | 650.501 | 1,822 | 1,148,582 |

Treatment added levels on eight games, tied on two, and lost on none.
The paired local delta is:

- `+20` completed levels;
- mean RHAE delta `+32.5400`;
- game-bootstrap 95% interval `[17.5708, 47.0671]`.

## Why this is not evidence for the guard

The full request-log audit found **zero `known_noop` refusals in all ten
games**. The enabling switch was present, but the guard never fired. Therefore
the observed score difference cannot be attributed to the no-op guard.

There is also a large runtime confound:

- control mean first real action: about `1577s`;
- treatment mean first real action: about `705s`.

The treatment had materially more of its fixed wall-clock budget available for
playing. The level gain is therefore a valid run observation, but not a causal
guard estimate.

## Evidence-loop bug

Both logs repeatedly reported:

```text
EvidenceLoopConfig object has no attribute max_verified_facts
```

The trim-refresh path passed the evidence-loop config to a renderer requiring
`EpisodicConfig`. This was fixed by storing `EpisodicConfig` on the episodic
controller and passing that object to `force_render`.

The v11/v5 evidence telemetry consequently showed:

- 27 context trims;
- zero helper call sites and retrieval turns;
- zero fact-usage entries;
- zero playbook updates;
- state-effect hints rendered seven times.

Strict Stage-0 therefore passes all structural checks except
`evidence_retrieval_non_inert`.

## Decision

- Do not submit scoring from this result.
- Do not promote the no-op guard on the observed score delta because it was
  inert.
- Keep the runtime-image and driver fixes.
- Rebuild the local pair with the trim-refresh config fix.
- A future matched dev run needs explicit approval and should reduce the
  cold-start asymmetry before using score deltas for causal decisions.
