# ARC3 Playbook Load Recovery

Recorded: `2026-10-26T11:00:00Z`

## Problem

The previous `load_playbook()` accepted malformed persisted data too
optimistically:

- invalid JSON raised instead of failing open;
- a non-object root raised;
- malformed facts could make `active_facts()` or rendering raise;
- invalid `created_level` values were interpreted directly;
- `next_id` could lag behind existing fact IDs.

A single bad memory file could therefore affect the real action path.

## Enhancement

Revision 9 adds recoverable, fail-open loading:

- corrupt JSON or a non-object root is backed up and replaced by an empty safe
  playbook;
- malformed fact entries are dropped;
- duplicate fact IDs are dropped;
- scope/status are validated;
- evidence IDs are normalized and deduplicated;
- a verified fact without evidence is downgraded to assumed;
- invalid numeric fields use bounded defaults;
- `next_id` is forced above the highest recovered fact ID;
- a sanitized or corrupt source is copied to a timestamped `.bak` before the
  recovered payload is persisted.

Backups are additive; no prior file is deleted.

## Telemetry

Evidence-loop metrics now record:

- `playbook_load_recoveries`;
- `playbook_load_dropped_facts`;
- `playbook_load_downgraded_facts`.

Stage-0 requires the schema on every per-game evidence metrics file.

## Validation

- malformed JSON yields an empty playbook plus a `.corrupt.*.bak`;
- mixed valid/invalid facts retain only the safe subset;
- invalid IDs, duplicate IDs, and invalid scopes are dropped;
- a verified fact without evidence becomes assumed;
- invalid `created_level` becomes `0` and is not active in the current level;
- `next_id` advances to `3` after recovering `PB0002`;
- base and Kaggle Python suites pass `502/502`.

## Kill criteria

- malformed JSON can still abort playbook construction;
- a malformed fact reaches the renderer;
- a verified fact without evidence remains verified;
- `next_id` collides with a recovered fact;
- recovery modifies the evidence store rather than only playbook state.

## Artifacts

Treatment:

- bytes: `651778`;
- SHA-256:
  `7e87168844b80eec5609551c38937b4d4cbad1da6c499e6bb012f08fa9c7d82b`.

Control:

- bytes: `651294`;
- SHA-256:
  `876058f9eb3b0c9f84a6b427611839958222728d7b4730259d5c12b8d73eb9a6`.

No-op guard candidate:

- bytes: `651556`;
- SHA-256:
  `d45bd321a4f4be927f7d08103c72ccbefb2ca9e872c3c6b3339d4703e238cd73`.

## Claim boundary

This is a deterministic fail-open recovery fix with local tests only. It has no
remote or hidden-score evidence.
