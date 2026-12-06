# ARC3 Online Failure Reverse Audit

Recorded:

- UTC: `2026-10-28T17:00:00Z`
- UTC+8: `2026-10-29T01:00:00+08:00`
- Competition: `arc-prize-2026-arc-agi-3`
- Best online baseline: submission `57567132`, memory-v3, public `30.23`
- Scope: all scored submissions other than the `30.23` baseline
- Remote actions: read-only submission-history snapshot; no polling or submit

## Submission inventory

| Ref | Candidate | Score | Status |
|---|---|---:|---|
| `57514138` | v9 D-prime | 25.78 | COMPLETE |
| `57641741` | safe-v3 | 27.83 | COMPLETE |
| `57676764` | v13 cache-safe evidence loop | 0.00 | COMPLETE |
| `57709835` | v14 startup-hardened cache-safe evidence loop | 19.63 | COMPLETE |
| `57746633` | adaptive-floor v1 | **23.40** | COMPLETE, corrected on 2026-10-30 |
| `57567132` | memory-v3 | **30.23** | COMPLETE |

No hidden-run logs are exposed for any competition rerun. Causal attribution is
therefore bounded by submitted source, dev logs, public score, and local matched
evidence.

## 1. D-prime `25.78`

### What changed

- exact Franzen v1 harness patch;
- public D-prime priority replacement;
- unstarted games no longer unconditionally enter the fresh-first band;
- restored fresh-first is replaced by the D-prime value formula.

### Strongest low-score explanation

The main structural risk is hidden-game starvation. With only ten active model
streams and 110 hidden games, a fresh game priced too low can receive little or
no exploration. Dev did not represent that pressure:

- v9's recoverable log was a one-game `g50t` dev, not the hidden rerun;
- local scheduler simulation found no stable D-prime advantage over FIFO;
- the `25.78` score is below the observed public D-prime samples, while one-run
  noise remains material.

Secondary contributors:

- stochastic hidden run;
- scheduler handover at context trims;
- missing hidden per-game allocation telemetry.

### Current candidate

No D-prime marker or replacement is present. The current candidate retains the
Franzen ten-stream priority scheduler and fresh-band behavior. This failure mode
is **not reintroduced**.

## 2. Safe-v3 `27.83`

### What changed

Relative to memory-v3, the safe profile activated:

- rule-only solved memory (`max_actions=0`, `reasoning_chars=0`);
- posterior-gated success-UCB top3 control prior;
- one staged level-1 retry;
- runtime repeat/phase guard;
- calibrated optional-tool risk control.

### What the matched Stage-0 showed

- V3 mean RHAE `49.808`;
- safe mean RHAE `54.721`;
- V3 levels `47`, safe levels `51`;
- paired wins/ties/losses `3/3/4`;
- bootstrap 95% CI `[-7.545, +19.582]`.

The apparent aggregate gain was:

- not supported by the win/loss structure;
- concentrated in gains on `ar25`, `tr87`, and `tu93`, offset by losses on
  `r11l` and `re86`;
- statistically compatible with zero.

Actual activation in the saved run:

- top3 action prior: active four times;
- staged retry: zero triggers;
- phase-failure blocks: zero;
- tool-risk blocks: zero;
- runtime repeat-guard blocks: zero.

Therefore, the only clearly active policy change was the top3 control prior.
The staged retry, phase guard, and tool-risk control had no demonstrated
behavioral benefit in this panel.

### Strongest low-score explanation

The score is only `0.61` repeated-family standard deviations below `30.23`, so a
single run cannot prove safe-v3 caused a regression. The more important lesson
is methodological: a ten-game dev aggregate, a zero-crossing CI, and a 3/3/4
win/loss record were insufficient to promote a multi-mechanism public stack.

### Current candidate

This failure mode is **partially reintroduced**:

- the default `adaptive` profile still activates top3 prior;
- it activates staged retry, runtime guard, phase guard, and tool-risk control;
- it additionally activates no-op guard and adaptive context;
- full action/reasoning memory is retained, so it is not identical to safe-v3,
  but it is another multi-layer unvalidated stack.

The current candidate has better instrumentation and a fail-open circuit
breaker, but those do not establish hidden-score non-inferiority.

## 3. v13 `0.00`

### What happened

v13 dev passed because dev used:

- a server-ready gate;
- offline bundled games;
- ten public games.

The scoring path lacked the required live-rerun protections:

- gateway wait only 600 seconds;
- one game-list fetch;
- no retry around the first game start RESET;
- no startup keep-alive while the model was loading.

One failed shared-scorecard start can produce a blanket zero for all games.

### Current candidate

The current candidate includes:

- startup preflight;
- 3,600-second gateway wait;
- five game-list retries;
- four start-RESET retries;
- full-game warmup RESET and retry;
- 540-second health-aware keep-alive RESET;
- scoring startup telemetry.

This failure mode is **substantially mitigated**. It still requires an actual
RTX scoring-rerun smoke because local tests cannot prove worker admission or
current mount latency.

## 4. v14 `19.63`

### What changed

v14 was based on the AGI Boys cache-safe evidence profile. The actual profile
log shows:

- `ARC3_SOLVED_LEVEL_MEMORY=0`;
- `ARC3_EPISODIC_MEMORY=1`;
- `ARC3_EVIDENCE_LOOP=1`;
- active factual/effect digests and active evidence deltas;
- top3 prior off;
- hypothesis/retry off;
- runtime guard off;
- no-op guard off.

So v14 was **not** memory-v3 plus startup hardening. It removed solved-level
memory and activated the evidence-playbook stack.

### Dev behavior

- 10 games;
- five full-game wins;
- 61 completed levels;
- dev mean `72.26`;
- evidence retrieval turns: zero;
- no-op-guard activations: zero;
- startup succeeded.

The evidence loop was therefore not positively exercised, while the dev mean
was measured on a highly favorable ten-game public panel.

### Strongest low-score explanation

Ranked:

1. ten-game public overfitting and hidden-set mismatch;
2. AGI Boys/evidence-profile behavior not transferring;
3. evidence instrumentation active without demonstrated retrieval benefit;
4. scoring-only scheduling and hidden-game pressure;
5. run variance;
6. about 41 minutes of model startup consumed from the nine-hour run.

The startup fix succeeded; it did not make the policy competitive.

### Current candidate

The current candidate avoids the main v14 trap:

- solved-level memory is on;
- episodic evidence and evidence-loop retrieval are off;
- AGI Boys cache-safe profile is not the active policy;
- the base is memory-v3-compatible.

However, the current default `adaptive` repeats two v14 lessons:

- it still adds a large stack of mechanisms before any hidden evidence;
- it still relies on a ten-game dev panel for early integration.

Those are process risks even though the specific evidence-loop mechanism is
gone.

## Current Candidate Reverse Checklist

| Failure lesson | Current status | Risk |
|---|---|---|
| D-prime fresh-first removal | D-prime absent; base scheduler retained | Low |
| Startup/gateway zero | KA/GW/preflight present | Low locally, unverified online |
| Evidence loop with no retrieval adoption | Episodic/evidence loop off | Low |
| Solved memory accidentally disabled | Memory on in v3/floor/adaptive | Low |
| Ten-game dev overfit | Integration-only language retained, but no full 25-game model run | High |
| Multi-mechanism safe stack | Default adaptive recombines safe layers | High |
| Inert mechanisms promoted | retry/phase/tool-risk earlier had zero triggers | High if active by default |
| Hidden scheduler starvation | Ten-stream base scheduler retained | Low-medium |
| Prompt/context compaction hidden loss | Dynamic budget/image scale is new and unvalidated | High |
| Context/image controller stability | Bounded, hysteretic, capped, cached telemetry | Mitigated locally |
| Runtime crash without fallback | fail-open install plus method breaker | Mitigated |

## 5. Adaptive floor `23.40`

Adaptive-floor v1 had:

- matched dev mean `77.80`;
- 63 completed levels;
- six full wins;
- no local adaptive installation failure or breaker trigger.

It nevertheless returned `23.40` online. Hidden logs and hidden per-game scores
are unavailable, so the 6.83-point gap to the best observed `30.23` cannot be
assigned to context budgeting, image scaling, drain, scheduler interaction, or
run variance individually. The operational conclusion is still unambiguous:
adaptive-floor v1 is online-rejected and its descendants must not be promoted
unchanged.

H65 is the first rescue branch. It disables adaptive context, dynamic drain, and
dynamic image scaling while retaining the summary stack and startup hardening.

## Risks Introduced by the Adaptive Candidate

### 1. Context budget is behaviorally active, not passive

Using 573 recorded memory-v3 requests as a counterfactual input:

- 511/573 turns would select a budget below the static `118,272` ceiling;
- 92/573 turns would select an image scale below 10x;
- minimum selected budget is `65,536`.

The replay cannot predict the new trajectory after changing context, but it
shows the controller is not a harmless telemetry layer. It will materially
change many requests.

### 2. Dynamic image reduction is unvalidated

Historical payloads were generated at 10x. The replay can decide that a smaller
scale would have been chosen, but cannot prove that level completion survives.
This is a direct hidden-transfer risk.

### 3. Throughput signal cannot be fully replayed

Historical request logs do not contain per-request timestamps. The offline
counterfactual therefore cannot reliably reconstruct the real tokens/second
ratio used by production.

### 4. Safe-profile mechanisms remain bundled

The default adaptive profile does not isolate:

- top3 prior;
- staged retry;
- runtime guard;
- phase guard;
- tool-risk control;
- no-op guard;
- dynamic context.

This repeats the attribution problem observed in safe-v3.

### 5. No-op guard has almost no local exposure evidence

The earlier exact-state replay found only one exact repeated no-op among the
recorded memory-v3 traces, while the default adaptive profile now enables the
guard. Public replication is useful, but on our own traces the expected
activation is too small to justify treating it as a proven improvement in the
bundled profile.

### 6. V3 control is semantic, not byte-identical

The current v3 control embeds the posterior-patched memory module, not the
original memory-v3 module file.

Known differences:

- original memory module: 14,045 bytes,
  SHA-256 `836d93c5f14fdfbbf24590068a0c4e1c40ae83e3f9b00d7869d64d006ccf9ba7`;
- current adaptive-v3 module: 23,105 bytes,
  SHA-256 `80d62b9ed5f69ab592b885b83d774d7f6d3e481b7515dfac4fd6d959df8bfc6b`.

With action-prior off, synthetic checks show the observable common outputs
match:

- rendered memory block identical;
- common trimmed fields identical;
- successful-level action list identical.

But the current module still computes action-effect pairs while recording a
level, adding work and an extra failure surface. The v3 control should be called
semantic-equivalent, not byte-exact, until the posterior module bypasses all
action-prior/effect work when `ARC3_SLM_ACTION_PRIOR=0`.

## Decision

1. Do not use the default `adaptive` profile as the next scoring finalist.
2. Remove adaptive context/image/drain from all descendants of `57746633`.
3. Use H65 against exact startup-hardened memory-v3 as the next rescue pair.
4. Before another scoring push, make the v3/floor path byte-equivalent to original
   memory-v3 when action prior is off, or use a builder that embeds the original
   memory module unchanged.
5. Promote optional public mechanisms one at a time:
   - no-op guard only;
   - top3 prior only;
   - staged retry only;
   - phase/runtime guard only.
6. Treat staged retry, phase guard, and tool-risk control as unproven because
   the safe-v3 run recorded zero behavioral triggers.
7. Keep evidence-loop and v14 cache-safe profile disabled.
8. Keep KA/GW startup hardening.
9. Do not select by ten-game dev mean.

## Claim Boundary

The low scores cannot all be assigned to one code defect. Available hidden
logs do not expose per-game allocation or score. This audit identifies whether
the current candidate reuses known failure mechanisms; it does not prove the
current candidate will score above `30.23`.
