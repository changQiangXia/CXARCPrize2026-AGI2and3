# ARC3 Hypothesis-Probe Dev Request

Recorded:

- UTC: `2026-10-24T19:20:22Z`
- UTC+8: `2026-10-25T03:20:22+08:00`

Status: the private candidate passes local tests and static readiness. Remote
dev has not been pushed and no competition submission exists.

## Purpose

Validate the exact production runtime path for the trigger-only hypothesis
probe:

1. solved-level memory and hypothesis probe install together;
2. the 10-game fixed dev branch still loads the production model and GPU stack;
3. all concurrent games write separate metric files;
4. context-drain triggers execute;
5. no-progress triggers execute at the 50-action threshold;
6. persistent-cycle observations are deduplicated by action number, and a
   same-period four-observation cycle can trigger after eight actions;
7. the one-action checkpoint rejects larger batches without spending an
   environment action;
8. at least one checkpoint record is captured and injected at a later
   same-level checkpoint;
9. deterministic state evidence is injected at checkpoint turns and stays
   within the 1600-character cap;
10. the action-effect compiler emits observed controls, click outcomes, or
    ranked discrimination candidates in the exact production runtime, and any
    inverse-direction inference remains explicitly labeled as a hypothesis;
11. when control probes are available they are labeled primary and object-center
    click probes are withheld; click-only states still receive click probes;
12. a stable last control is offered first when there is no cycle, HUD-only
    change, or no-op; risky states retain the alternate-probe ordering;
13. click states exclude large-span border HUD components, retain compact edge
    objects, and enumerate all remaining components; a spatially stable
    same-shape click run can produce one
    `repeat click target` hypothesis;
14. checkpoint exposure is capped at two controls or one click probe;
15. the primary-probe list is the only ranking and includes each reason once;
16. a checkpoint action's visible result is recorded and injected at the next
    same-level checkpoint;
17. border-only/cycle checkpoints can block one identical repeat and allow an
    explicit second-call override;
18. every game still receives environment actions and produces complete
    artifacts;
19. no competition submission is created.

This is an integration run. Its dev RHAE is not an online-score estimate.

## Candidate

- Kernel:
  `intoxicatinglips/arc3-franzen-memory-hypothesis-probe-candidate`
- Directory:
  `kaggle_kernels/candidate_duck_memory_hypothesis_probe/`
- Notebook SHA-256:
  `8af63da75920b878da991fc69deb49e752f0812ff088343f81279212f7d918ab`
- Probe module SHA-256:
  `c618df312fe2a4de5da50cf562ab74a27a4941566c8fe6495bba54c25d5e51e2`
- State-evidence module SHA-256:
  `33a45ac0c29fbd9ba972aedb23f5029ab6a8e19f43bdae90bb01319e34423084`
- Readiness:
  `research/ARC3_HYPOTHESIS_PROBE_CANDIDATE_READINESS.json`
- Experiment:
  `research/experiments/H14_HYPOTHESIS_PROBE.md`

Runtime:

- private;
- internet disabled;
- RTX PRO 6000;
- treatment switch `ARC3_HYPOTHESIS_PROBE=1`;
- first no-progress threshold `50` actions;
- repeat after `180` actions, at most two probes per level;
- persistent-cycle trigger enabled: at least `8` actions, four confirmations
  of the same period, and at most two probes per level in total;
- action-effect compiler enabled over the last `32` transitions, capped at
  `420` characters;
- control-first modality gating enabled;
- state-conditioned stable-control continuation enabled;
- HUD-filtered all-component click selection with compact edge objects enabled;
- spatial-repeat click continuation radius `16` enabled;
- repeat-click-first in mixed modality only when state is safe and `INTERACT`
  is unavailable;
- at most `2` control probes or `1` click probe exposed per checkpoint;
- previous-probe outcome feedback enabled;
- context-drain trigger enabled;
- new-level trigger disabled;
- exact non-RERUN 10-game dev branch from the frozen base;
- one pass;
- existing per-game dev budget and concurrency from the memory v3 run;
- no competition submission.

## Required Artifacts

- `/kaggle/working/hypothesis_probe_install_status.json`;
- `/kaggle/working/hypothesis_probe_metrics/*.json`, one file per active game
  session;
- the existing solved-level-memory status artifact;
- ten `*_events.jsonl` files;
- ten `*_requests.jsonl` files;
- `benchmark.json`;
- exactly one parsed kernel log;
- normal terminal `KernelWorkerStatus.COMPLETE`.

## Pass Criteria

1. Kernel reaches `COMPLETE`.
2. Probe installation reports `installed=true` and `enabled=true`.
3. Every one of the 10 games has at least one environment action.
4. At least one context-drain trigger executes.
5. At least one no-progress trigger executes.
6. Cycle observations do not increment more than once for one action number.
   A real cycle trigger is desirable but is not forced in this short run; the
   local deterministic fixture covers its control path.
7. At least one checkpoint hypothesis record is captured.
8. At least one later checkpoint receives the compact carryover.
9. State evidence is injected at every nonterminal checkpoint.
10. State-evidence failures are no more than 10% of injections and rendered
   evidence stays within 1600 characters.
11. At least one checkpoint includes a nonempty action-effect table; failures
    of this operator are below 10% of evidence injections.
12. At least one safe control checkpoint labels its last stable control
    `continue stable effect`; at least one cycle/HUD/no-op checkpoint excludes
    that continuation and retains an alternate probe.
13. Click telemetry satisfies `selected <= exposed` and
    `effective + noop <= selected`; any exposed click continuation reports its
    selected action and visible result.
14. A safe repeated click target or unique same-color/shape successor is placed
    before control fallback only when `INTERACT` is unavailable; when
    `INTERACT` is present, control-first modality is retained.
15. At least one prior probe outcome is recorded and visible in a later
    same-level checkpoint.
16. Repeat-guard overrides never exceed repeat-guard blocks.
17. Every trigger is followed by at least one allowed action unless the game
    reaches a terminal state first.
18. Blocked batch calls are no more than 25% of triggers in this integration
    run. The matched score experiment retains the stricter 5% gate.
19. No terminal traceback, CUDA/OOM error, zero-action game, or artifact error.
20. No competition submission is created.

The recorded memory-v3 dev trace would have produced one batch-aware 50-action
no-progress checkpoint in a level that eventually completed during that short
slice. Passing this dev proves activation and action-contract behavior; it does
not prove that the checkpoint improves incomplete-level completion.

Audit command:

```bash
python3 -m src.validate_arc3_hypothesis_probe_dev_output \
  remote_outputs/candidate_duck_memory_hypothesis_probe_dev_v1 \
  --maximum-blocked-fraction 0.25 \
  --output research/ARC3_HYPOTHESIS_PROBE_DEV_V1_AUDIT.json
```

## Stop / Kill Conditions

- either installer fails;
- no probe trigger executes;
- any game receives zero environment actions;
- rejected batches dominate or make completion regress;
- the runtime reaches a terminal error;
- any artifact is missing or malformed;
- any competition submission command appears.

Do not tune thresholds or change prompt wording during this run. If a trigger
path does not execute, inspect the metrics and create a separate versioned
candidate or targeted dev configuration.

## Approval

Exact approval phrase:

`批准 ARC3 hypothesis-probe dev，不提交`
