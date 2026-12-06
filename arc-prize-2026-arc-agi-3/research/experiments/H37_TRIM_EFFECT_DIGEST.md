# H37: Trim-Time Effect Digest

Registered and completed: `2026-10-26`

## Hypothesis

At context trim, a bounded automatic digest of recent exact action effects
preserves useful mechanics that model-authored facts may omit.

## Treatment

For the current level, include the latest valid events as:

```text
<evidence ID> <action> -> <effect>
```

Limits are eight events, 320 digest characters, and 1220 total playbook
characters. The digest is generated only when the playbook view is rendered and
does not constrain actions.

## Controls

- `ARC3_EPISODIC_EFFECT_DIGEST=0` restores the prior behavior exactly;
- prompt size and fact caps remain explicit;
- old-level effects are excluded;
- unknown/malformed effects are skipped;
- Stage-0 requires digest telemetry fields on every per-game metrics file.

## Verification

- digest appears only after render;
- cached render repeats are byte-identical;
- disabling removes the digest and leaves render count at zero;
- current-level filtering excludes old-level effects;
- digest is bounded by prompt limit;
- base and Kaggle Python suites pass `499/499`.

## Decision

Keep locally in revision 3. No remote adoption or score claim exists.
