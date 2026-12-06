# H41: Latest Evidence Rendering

Registered and completed: `2026-10-26`

## Hypothesis

When a fact exceeds its rendered evidence cap, the newest revalidation evidence
is more useful than the oldest IDs selected by lexical order.

## Treatment

- verified fact: latest three numeric evidence IDs;
- active delta: latest two numeric evidence IDs;
- omitted IDs summarized as `+N`;
- stored evidence remains unchanged.

## Verification

- `T000001..T000005` renders latest IDs `T000003,T000004,T000005`;
- older IDs do not appear in the rendered tuple;
- stored evidence remains a five-ID set;
- base and Kaggle Python suites pass `500/500`.

## Decision

Keep as revision-6 rendering behavior. No remote or score claim exists.
