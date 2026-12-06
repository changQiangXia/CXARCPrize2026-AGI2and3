# ARC3 P3 perception-hint audit

Recorded at `2026-10-29 09:43 Asia/Shanghai`.

## Public source

Downloaded the CC0 source bundle:

`gedouluhui/taaf-p3-bundle`

The original additions are:

1. deterministic connected-component click hints;
2. scoring/pacing prompt lines;
3. an ACTION7 label fix.

Local copy:

`research/public_arc3/gedouluhui_p3_bundle/`

No kernel was pushed or executed.

## Hint mechanism

For games exposing MOUSE, P3 computes same-color 4-connected components and
shows the medoid of up to eight largest components. It excludes:

- large background components;
- components over 800 pixels;
- thin border strips that look like HUD/timer regions.

The public write-up reports a favorable bundled hidden result (`1.12 -> 1.43`),
but the hint and prompt were not isolated on the hidden set.

## Local candidate-recall audit

Applied the deterministic hint logic to the same 182 public successful-route
click checkpoints used by the existing click-tolerance audit.

| Candidate set | Exact | Within 1 | Within 2 |
|---|---:|---:|---:|
| P3 top-8 component medoids | `5/182 = 2.75%` | `14/182 = 7.69%` | `27/182 = 14.84%` |
| all non-border component centers | `17.58%` | `34.62%` | `52.20%` |
| expanded component/background/border pool | `26.92%` | `53.30%` | `91.21%` |

The hints appeared on all 182 states and averaged 7.99 candidates, so the low
recall is not a missing-hint artifact. It is caused by selecting only large
components and discarding interior background/border regions.

## Decision

Do not add P3's top-8 component hint to H71:

- it is duplicative of existing `current_frame.segmentation`;
- it adds per-turn prompt text for every MOUSE game;
- its exact/within-2 route-click recall is materially below existing local
  candidate pools;
- the public hidden result does not isolate hint contribution from the scoring
  prompt.

The scoring/pacing prompt component remains retained in H71 because it has a
separate public hidden-run comparison. The ACTION7 naming change remains
unresolved and is not stacked into H71.

## Artifacts

- `research/ARC3_P3_PERCEPTION_HINT_AUDIT.json`
- `src/audit_arc3_p3_perception_hints.py`
- `research/public_arc3/gedouluhui_p3_bundle/`

Claim boundary: public success-route click targets are not the hidden agent's
target distribution. This audit rejects the hint as a high-recall deterministic
candidate generator; it does not prove the hint is harmful to LLM reasoning.
