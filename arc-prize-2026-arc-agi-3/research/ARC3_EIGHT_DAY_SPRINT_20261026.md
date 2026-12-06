# ARC3 Eight-Day Sprint Plan

Recorded:

- UTC: `2026-10-26T04:29:24Z`
- UTC+8: `2026-10-26T12:29:24+08:00`
- Remaining window at alignment: approximately eight days
- Calendar labels below are relative (`D0`-`D7`); the platform deadline remains
  authoritative.
- Current scoring reference `57641741` completed at `27.83`; the score was
  reported by the user, not polled by the agent.

## 1. Fixed operating agreements

1. The finalist that occupies the day's single scoring slot must pass gate A.
2. The agent must not poll the active submission, push a remote kernel, or
   submit to scoring without explicit user approval.
3. Completed levels are the primary capability endpoint; RHAE is the final
   score determinant and must not be improved by sacrificing level coverage.
4. Memory closure and winner-path replay are both workstreams. They are tested
   as separate single-variable mechanisms first and combined only after each
   independently survives its safety gate.
5. Soft versus hard action-prediction constraints are selected by matched
   experiment, not by intuition. The working hypothesis is soft constraints
   for single-action choices and a hard stop at the first mismatch for
   multi-action plans.
6. Cross-game skill-library ideas may be mined deeply, but broad public-game
   overfitting is not acceptable. Every promoted rule needs a game-disjoint or
   matched-control justification.
7. The runtime boundary remains ten active model streams. Do not reintroduce a
   fixed token/action cut, a coarse no-progress threshold, or a global hard
   stop.
8. Four matched passes are a screening result only. Eight matched passes are
   the minimum for a serious finalist.
9. Do not train a foundation model from scratch. Traditional auxiliary
   models, adapters, and limited fine-tuning remain allowed when deployable
   and matched-control justified.
10. If training is launched, execute one training job at a time on the local
    server.

## 2. Strict finalist gate A

Gate A is evaluated per game and in aggregate against the same-pass control:

- completed-level `Wins > Losses`;
- RHAE `Wins > Losses`;
- net completed levels `> 0`;
- paired mean RHAE does not decrease;
- no stable always-solved control game loses a level;
- no game loses two levels;
- no crashed, failed, error, or missing-game run;
- profile, circuit-breaker, memory, replay, and adoption telemetry are
  complete;
- the mechanism is demonstrably active rather than inert;
- gains are not concentrated in one game or one pass;
- game-cluster paired bootstrap interval and hard-tail cohort remain visible.

A near-noise or mixed result means "add passes", not "relax gate A".

## 3. Eight-day schedule

| Day | Local work | Remote work | Exit condition |
|---|---|---|---|
| D0 | Finish cache-safe evidence playbook injection, transition notices, trim refresh, metrics, tests, and a new treatment/control pair. | None. Predecessor scoring ref `57641741` completed at `27.83`. | Local candidate is reproducible and static checks pass. |
| D1 | Deep-audit winner-path replay: rules, deterministic replay, animation/camera/RESET/GAME_OVER handling, failure isolation, and action/RHAE accounting. | None without approval. | Replay grammar and kill criteria are explicit; replay remains separate from memory. |
| D2 | Freeze the candidate names, module hashes, telemetry schemas, panel, and experiment ledger. Run the full local suite and fail-closed static validation. | Prepare a one-pass Stage-0 request only. | No code churn after this point except safety fixes. |
| D3 | Incorporate the observed `27.83` predecessor result and choose the one Stage-0 treatment. | If explicitly approved, run one matched Stage-0 pass on `dev_default_10`. | No crash, no telemetry gap, no coverage regression; otherwise kill. |
| D4 | Analyze Stage-0 per-game effects and remove inert or harmful paths. | If approved, run four matched passes for coarse screening. | Gate-A direction must be visible; no coarse screen is called a finalist. |
| D5 | Continue local loss attribution and hard-tail analysis while remote runs are pending. | If approved, start the eight-pass matched confirmation. | No new method is introduced during confirmation. |
| D6 | Finish eight-pass analysis, per-game wins/ties/losses, and paired bootstrap. | Complete the eight-pass confirmation if authorized. | Only candidates passing gate A remain. |
| D7 | Freeze one finalist and retain the exact best control as hedge. Produce final artifact and claim boundary. | The user decides the single scoring slot. No agent submission. | Finalist/control choice is documented before scoring. |

If the actual deadline arrives earlier, the buffer day is removed first; the
eight-pass confirmation and gate-A selection are removed last.

### D0 completion snapshot

- cache-safe playbook injection, transition notices, trim-only commits, and
  lifecycle metrics implemented;
- server loading is monitored in the background and no longer blocks the
  benchmark from issuing its warmup action;
- active evidence deltas make new facts available in the next user prompt
  without changing the cached system prefix;
- public AGI Boys v83 migration audited in full;
- matched `agi_cache` / `agi_control` notebooks generated;
- static validation pass;
- base and isolated Kaggle suites pass `478/478`;
- no remote push or scoring submission occurred.

### D1 replay progress

- all `10/10` recorded public game streams replayed exactly;
- all `1,439/1,439` action transitions matched settled board, state, and
  completed-level count;
- `49` successful level segments are available for a future replay branch;
- replay is not integrated because the official scorecard contract for a
  second-run maximum is not yet explicit.

## 4. Experiment branch order

| Branch | Change | Promotion condition |
|---|---|---|
| A | Exact safe-v3 control | Reference arm; must remain reproducible. |
| B | Cache-safe evidence playbook over control | Stable prompt prefix, active retrieval/fact adoption, no level regression, and improved gate-A direction. |
| C | Winner-path replay over control | Rules-compliant second-run max, deterministic replay, isolated failure, and improved gate-A direction. |
| D | B + C | Only after B and C independently pass their safety and matched-control gates. |

Branch D is not a discovery experiment. It is a final composition step, so it
must be compared against both B and C as well as the exact control.

## 5. Cache-safe memory branch

The memory branch must implement:

```text
observe -> append-only evidence -> retrieve -> cite
        -> validate -> reinforce/retract/demote -> trim-only prompt commit
```

Required properties:

- ordinary playbook updates do not rewrite the system-prompt prefix;
- a context trim forces the latest playbook block to commit;
- a level transition demotes prior level-local facts to assumptions;
- RESET applies the same demotion boundary without deleting evidence;
- refuted facts remain refuted;
- `PLAYBOOK PLAN` is bounded and auditable;
- the next user prompt receives one transition notice, not an unbounded replay
  of old facts;
- adoption metrics distinguish updates, reinforcement, rejection, demotion,
  transition notice, and forced refresh.

## 6. Winner-path replay branch

Before replay code is promoted, establish:

- the competition rule explicitly permits the intended two-run maximum-score
  behavior;
- replay starts from the same game/reset boundary;
- action segments come from a recorded successful scorecard;
- animation, camera movement, RESET, GAME_OVER, and level transition do not
  desynchronize the replay;
- any replay failure returns control to the original run without corrupting
  state or telemetry;
- replay actions count in local RHAE/action accounting;
- replay is disabled if determinism cannot be demonstrated on a held-out set.

No replay result is accepted from aggregate score alone; transition-level
parity is required.

## 7. Stop and escalation rules

Stop and report rather than improvise if:

- the user's scoring result is unavailable and a remote push would be needed;
- replay legality or determinism is ambiguous;
- the candidate needs a scheduler boundary different from ten active streams;
- a run has missing telemetry or a crash;
- the only apparent gain comes from lowering the acceptance gate;
- the experiment would consume the day's scoring slot.

## 8. Related records

- `research/ARC3_NEXT_CANDIDATE_CONSENSUS_20261026.md`
- `research/ARC3_PUBLIC_SCAN_20261026.md`
- `research/ARC3_SAFE_V3_NEXT_IMPROVEMENT_POOL_20261026.md`
- `research/ARC3_EVIDENCE_LOOP_CANDIDATE_20261026.md`
- `research/ARC3_EVIDENCE_LOOP_REPLAY_AUDIT.json`
- `research/ARC3_AGI_BOYS_NOTEBOOK_AUDIT_20261026.md`
- `research/ARC3_AGI_BOYS_NOTEBOOK_AUDIT.json`
- `research/ARC3_EIGHT_DAY_IMPROVEMENT_EXECUTION_20261026.md`
- `research/ARC3_WINNER_REPLAY_AUDIT.json`

## 9. Public Frontier Update

The `The AGI Boys | I AM BETTER` v83 harness is already directly migrated into
the current candidate base. The public runtime profile and all 16 changed files
are retained. v83 scored `35.35`; v86 has identical annotated cell sources but
scored `0.00` after its 12-minute startup wait expired before SGLang was ready.

For this reason, the next cache-safe pair keeps the public v83 harness as the
shared control and treats server readiness as an execution invariant rather
than as a model improvement:

- `candidate_duck_agi_boys_cache_safe`;
- `arc3_agi_boys_public_control`.

See `research/ARC3_AGI_BOYS_CACHE_SAFE_CANDIDATE_20261026.md`.
