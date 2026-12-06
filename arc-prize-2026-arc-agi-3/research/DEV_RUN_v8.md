# ARC-AGI-3 v8 Scheduler Dev Run

Started:

- UTC: `2026-10-22T03:49:44Z`
- UTC+8: `2026-10-22T11:49:44+08:00`

User approval:

`arc3交dev`

Interpretation:

- one private non-competition-rerun development push/run;
- no competition submission;
- no repeated polling loop.

## Kernel

- ID: `intoxicatinglips/arc3-duck-d-prime-candidate`
- Pushed version: `8`
- Notebook SHA-256:
  `1f76d715d2ed4724d79cece683425b384352dca3e0cf317a1c3dc4fc6de48abe`
- Metadata SHA-256:
  `a92a15a850a80a042901f5b7fb3eb5a0db3cf4bde6b73e9da0a670446866a093`
- First status check after 300 seconds:
  `KernelWorkerStatus.RUNNING` at `2026-10-22T03:54:24Z`.

## Frozen configuration

- 15 public games.
- Outer concurrency: 15.
- Internal active-stream gate: 10.
- Per-game runtime: 1200 seconds.
- One pass.
- No-op/fatal/stale harness guards unchanged.
- Stagnation batch limiter: disabled.
- Stagnation re-grounding: disabled.
- Stagnation priority decay: disabled.
- Gate concurrency diagnostics: enabled only for this non-submission run.
- Internet disabled.
- RTX PRO 6000.

## Preflight

- `36/36` tests passed.
- Static readiness passed every check.
- Embedded harness and stagnation patches apply after Jupyter `%%writefile`
  semantics.
- Local D-prime formula matches the candidate notebook exactly.
- No credentials found in the candidate package.

## Pending verification

- [x] Wait for terminal kernel status without frequent polling.
- [x] Kernel terminal status: `KernelWorkerStatus.COMPLETE`.
- [x] Download outputs once (`242 MB`, 15-game artifact set).
- [x] Confirm at least one context trim and one gate handover.
- [x] Confirm guard flags remain disabled in the effective configuration.
- [x] Validate benchmark, event, request, diagnostics, and status artifacts.
- [x] Record current-family RHAE as descriptive evidence only.
- [x] Confirm no competition submission was created.

## Result

Outputs were downloaded to:

`remote_outputs/candidate_duck_dprime_v8/`

Aggregate:

- Duration: 20m 44s.
- Games: 15.
- Mean RHAE: `8.342`.
- Median RHAE: `3.001`.
- Completed levels: `20`.
- Actions: `834`.
- Response completion tokens: `789,824`.
- Context trim observed: yes.
- Reported gate handovers: `25`.
- Reported gate blocked events: `11`.
- Tail fade observed: yes.
- Guard configuration: stagnation batch/re-ground/priority decay disabled.

The improved `1200s` run raises short-dev mean RHAE from v7's `7.008` to
`8.342`, but this is not a score-comparison result.

### Coverage issue

`g50t-5849a774` produced zero actions and no first-action event. Its request
log shows three analysis/tool calls followed by request timeouts at the
600/1200-second slice boundary. This violates the predeclared acceptance
criterion that every game must produce at least one environment action.

`re86` produced 1 action and `tr87` produced 4 actions, also at the late
boundary. Therefore v8 is accepted as scheduler/integration evidence but not
as a clean all-game execution pass.

Submission decision:

- no competition submission was made;
- submission is held until the user explicitly accepts this boundary behavior
  or the candidate is changed and locally/preflight audited again.
