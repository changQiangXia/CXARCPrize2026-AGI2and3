# ARC3 Cache-Safe Noop Guard Candidate

This is a single-variable branch over
`candidate_duck_agi_boys_cache_safe`:

```text
ARC3_NOOP_REPEAT_GUARD: 0 -> 1
```

Everything else, including the exact public AGI Boys v83 harness, cache-safe
episodic evidence loop, model, scheduler, ten-stream boundary, and image
settings, remains unchanged.

The guard records `(level, full-frame state hash, action signature)` only after
an action changes nothing outside the HUD border. Whole-frame identity is the
public-safe default; HUD changes therefore make otherwise similar states
distinct. It clears the store when the level changes, retains valid no-op
records across death/RESET, and permits one immediate reissue of the blocked
action as an explicit override. The guard applies from level 2. Death-repeat
and per-snippet repeat-state guards remain disabled.

No kernel push or scoring submission has been made.
