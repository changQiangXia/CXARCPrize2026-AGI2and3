# ARC-AGI-3 D-Prime Dev Run v3

## Scope

- Kernel: `intoxicatinglips/arc3-duck-d-prime-candidate`
- Version: 3
- Mode: non-submission development run
- Game: `ft09-0d8bbf25`
- Game budget: 5 minutes
- Model-weight training: none

## Serving

- Remote GPU: NVIDIA RTX PRO 6000 Blackwell Server Edition, 97,887 MiB.
- Host CUDA driver selected:
  `/usr/local/nvidia/lib64/libcuda.so.580.178.04`.
- The candidate's CUDA 13 serving environment became ready after 2,479 seconds.
- The original 12-minute startup timeout was the reason the earlier v2 run
  produced no model actions.
- SGLang reported 38 model checkpoint shards during startup.

## Game result

| Metric | Value |
|---|---:|
| State | `gave_up` at 5-minute budget |
| Levels completed | 4/6 |
| RHAE | 47.62 |
| Actions | 52 |
| Generated tokens | 36,541 |
| Wall clock | 300.1 seconds |

Actions by level:

| Level | Agent actions | Human baseline | Status |
|---:|---:|---:|---|
| 1 | 5 | 43 | completed |
| 2 | 8 | 12 | completed |
| 3 | 14 | 23 | completed |
| 4 | 24 | 28 | completed |
| 5 | 1 | 65 | not completed |
| 6 | 0 | 37 | not attempted |

## Trace diagnosis

- The event log contains 52 action events.
- 49 action events changed the board; 2 produced an unchanged board.
- The model completed four levels.
- The no-op batch guard fired and skipped remaining actions, as intended.
- The 47.62 score equals the completion ceiling for levels 1-4; action efficiency
  was already at or above the human baseline on every completed level.

Consequence: on this demo, further action-count optimization has no score
headroom. The useful post-processing target is preserving more time and model
capacity for levels 5-6, plus better scheduling across games.

## Status

- No competition submission was created.
- The diagnostic HTML, benchmark JSON, event stream, requests, prompts, and
  replay movie are stored under
  `remote_outputs/candidate_duck_dprime_v3/`.
