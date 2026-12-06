# ARC3 Trim-Time Effect Digest Enhancement

Recorded: `2026-10-26T09:44:00Z`

## Enhancement

Revision 3 adds a bounded automatic action-effect digest to the cache-safe
playbook system prompt. It is rebuilt only when the playbook prompt is actually
rendered or force-rendered at a context trim.

For the current level, the digest shows the most recent valid transitions:

```text
- T000123 DOWN -> gameplay_change
- T000124 MOUSE(4,7) -> noop
```

Default bounds:

- at most `8` events;
- at most `320` characters;
- at most `1220` total playbook characters;
- only events with a real action, effect, evidence ID, and current level;
- no events are removed from the lossless evidence store.

## Why

The playbook previously preserved model-authored facts but had no automatic
recent-transition summary at the point where history was evicted. This could
force the model to rediscover a control effect, no-op, HUD-only transition, or
completed-level transition after a trim.

The digest is advisory memory only. It does not constrain or reorder actions.

## Safety properties

- ordinary fact updates still do not refresh the cached system prefix;
- the digest appears only in a rendered playbook block;
- the entire prompt remains bounded;
- old-level effects are excluded after moving to a new level;
- malformed events and `unknown` effects are ignored;
- rendering failure cannot abort the action path;
- the mechanism can be disabled with
  `ARC3_EPISODIC_EFFECT_DIGEST=0`.

## Telemetry

Evidence-loop metrics now record:

- `playbook_effect_digest_renders`;
- `playbook_effect_digest_events`;
- `playbook_effect_digest_chars`.

Stage-0 requires these fields in every per-game evidence metrics file. A zero
render count is treated as inert rather than assumed effective.

## Kill criteria

- the digest crowds out the plan or verified facts;
- prompt fallback or malformed-playbook counters rise;
- the digest is rendered but retrieval/action effect does not improve;
- a stable control game loses a level;
- no completed-level directional gain after matched passes.

## Artifacts

Treatment:

- bytes: `648842`;
- SHA-256:
  `834c59fb9e6fd11070070a5b47356efda540b2087c25dc10f254f3e635dbb3b5`.

Control:

- bytes: `648358`;
- SHA-256:
  `dd1bcebfa6f7ae83c25326a3a07b8c940305163551ca7b5abea96ad64dad7851`.

No-op guard branch:

- bytes: `648620`;
- SHA-256:
  `6d8725cb278049207a8e292e9b0735db73cbd400af31657023628308d66228c9`.

## Claim boundary

This is a locally tested bounded-memory enhancement. No remote run or
hidden-score evidence exists.
