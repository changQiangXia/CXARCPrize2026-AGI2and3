# ARC Prize 2026 ARC-AGI-3 Research Brief

Research snapshot: 2026-10-22 UTC. Recent-kernel follow-up:
`research/PUBLIC_RECENT_RESEARCH_20261023.md`.

Current discussion synthesis and decision snapshot:
`research/DISCUSSION_SYNTHESIS.md`.

## Scope

The public competition kernel listing was queried once with 50 results. Four
representative high-scoring or high-evidence public candidates were downloaded
and inspected, together with the official agent framework, public discussions,
and the shared Milestone-2 solution comparison.

## Project model policy

The project does not build a foundation model from scratch. Both competitions
may start from an existing pretrained checkpoint and use feasible fine-tuning,
including SFT, LoRA/QLoRA, adapters, or per-task TTT. Training is serial and
currently local; Kaggle online compute remains reserved for dev validation.

Online ARC-AGI-3 compute is treated as a scarce release check, not as the
development environment. Harness changes, public-game replay, trajectory
analysis, schedulers, post-processing, and as much candidate logic as possible
must be validated locally before a minimal online run.

The intended split is:

- local: deterministic tests, event-level scheduler simulation, public-game
  replay, action/token accounting, post-processing, and packaging checks;
- online: only exact remote model loading, serving-stack compatibility,
  continuous-batching behavior, and final end-to-end artifact generation.

An online result should become reusable calibration evidence for the local
simulator, not the start of repeated online parameter search.

The best public evaluation sources found so far are documented in
`research/PUBLIC_EVALUATION_RESEARCH.md`: Tufa's complete 25 x 20 Duck example,
the official public environments and score implementation, the official
342-replay human corpus, current-family one-pass benchmark artifacts, and two
small CC0 datasets for offline logs and SFT pilot work. They improve local
replay and fine-tuning coverage, but do not turn the public games into a
hidden-leaderboard proxy.

## High-scoring public candidates

| Candidate | Reported result | Votes | Main mechanism | Assessment |
|---|---:|---:|---|---|
| `dfranzen/arc-agi-3-milestone-2-solution` v1 | **34.30** (v2 27.27, v3 33.68) | 986 | Duck harness, Qwen3.8-Flash-Next, dynamic 10-stream scheduling, context trimming | Highest current public base observation; exact source must be the control |
| `shiiin9/affectify-arc-31-54-in-a-single-sub` | 31.54 LB on one submission | 73 | Franzen Duck/Qwen3.8 pipeline with D-prime slot priority | Highest open public single-run headline; improvement is not statistically established |
| `tantan0327/arc3-franzen-dprime` v1 | 33.55 | - | Cleaner D-prime implementation on the same harness | Shows the D-prime family can score high; not a stable estimate |
| `weitaoguo/affectify-arc-dfranzen-form-d1` v1 | 32.61 | 32 | Same D-prime priority cell as our candidate | Matched-family evidence; our 25.78 is a low run |
| `jingshuifu/arc3-m2-solution` v1 | 33.22 | - | Base Franzen code; only demo config differs | Same-code/copy variance |
| `dennis6886/arc3-d-prime-public-base` v2 | 32.59 | 34 | Recent exact D-prime control, same priority-cell hash as our candidate | Strongest recent evidence that 25.78 is not a deterministic D-prime failure |
| `sujanmajhisuzan/arc-agi-3-m2-top-submission` v9 | 31.93 | - | Solved-level memory, tactical watchdog, level-1 priority floor | Borrowable hypothesis; one-run evidence only |
| `lalalia9/arc3-franzen-v19` v1 | 31.46 | 16 | Solved-level memory only | Most direct memory-only hypothesis; exact same code later scored 26.70 |
| `yukailiu/arc-agi-3-champion-solution` v25 | 30.80 | 44 | Same D-prime priority-cell hash; server and input configuration differ | Useful runtime-hardening lineage, not a proven server-parameter gain |
| `prvsiyan/arc-agi-3-stock-taaf-action7-shadow` v17 | 30.65 | 9 | Input hashes/fallbacks, request timing, watchdog, Action7 shadow | Reproducibility template; score gain unattributed |
| `bang1850/arc-prize-2026-sovereign-agent` v4 | 29.08 | 62 | Mostly the shared base with custom launcher/demo changes | Title implies a larger change than the executable difference supports |
| `skarin/arc-agi-3-27-80-lb-100-trajectory-audit` | 27.80, then 21.01 on rerun of the same version | 55 | Franzen reproduction plus 100-trajectory diagnostic | Strong evidence of large run-to-run variance |

Public-score variation for copied Franzen-family notebooks was reported as:

- Mean: 25.77
- Standard deviation: 3.93
- Median: 26.19

A separate immutable-version rerun moved from 27.80 to 21.01. Therefore, the
D-prime notebook's single 31.54 result is less than one reported standard
deviation above the family mean and must not be treated as a proven gain.

The 2026-10-23 public archive scan additionally found the base `dfranzen` v1
at **34.30**, the exact D-prime form-D1 copy at **32.61**, and a cleaner
D-prime implementation at **33.55**. The same kernel families also contain
low-scoring versions, so neither the D-prime headline nor our `25.78` can be
attributed to one code mutation without a controlled full run.

The recent follow-up found the exact candidate D-prime priority cell at
**32.59** (`dennis6886` v2, 2026-10-19) and **30.80** (`yukailiu` v25).
The harness patch hash is shared across all 14 relevant archived notebooks.
Consequently, baseline identity and run variance are established concerns;
hidden-game starvation remains possible but unproven.

## Discussion findings

- All three Milestone-2 winning public descriptions built on Tufa Labs' Duck
  harness and served Qwen3.8-Flash-Next.
- The leading solutions use an RTX PRO 6000-class 96 GiB GPU, ten or more active
  game streams, context pruning, and priority scheduling.
- Tufa's Milestone-1 solution used a Python REPL, visual input, segmentation,
  persistent notes, and context eviction. It excluded UNDO initially because
  models wasted large action batches.
- More tokens alone do not solve hard games. Partial trajectories showed six
  weak public games receiving about 3.12 million generated tokens with zero
  full wins.
- Search is allowed when applied to the observed environment. It must not access
  hidden game source or obtain actions without counting them.
- The availability of human baseline-action metadata during competition play was
  raised publicly, but no authoritative host clarification was found. The
  candidate must not depend on that metadata.
- Top teams deliberately withheld Milestone-2 solutions to avoid thousands of
  near-identical copies. Public code should be attributed and used for ideas or
  legitimate forks, not redistributed as private data.
- Notebook-page scores have shown stale or misattributed values. Treat submission
  records as authoritative, not a notebook's displayed best score.

## Selected candidate

Primary candidate:

- `kaggle_kernels/candidate_duck_dprime/`
- Source: `shiiin9/affectify-arc-31-54-in-a-single-sub`
- Private package created locally.

Fallback candidate:

- `research/kernels/dfranzen-m2/`
- Use the better-audited Franzen baseline if the D-prime scheduler cannot be
  validated or its source changes fail safely.

The D-prime candidate is selected because it retains the base Duck/Qwen system
and changes only the priority scheduler, providing a clean mechanism for the
observed public result. Its uncertainty is documented rather than hidden.

## Hardware and verification status

- The model/runtime requires an RTX PRO 6000-class 96 GiB accelerator.
- The local vGPU has 32 GiB and cannot run this candidate.
- Notebook JSON and schema validated.
- Metadata points to an existing notebook and the correct competition.
- Kernel is private, internet-disabled, and configured for
  `NvidiaRtxPro6000`.
- No credentials were found in the candidate package.
- Private Kaggle kernel v1 `intoxicatinglips/arc3-duck-d-prime-candidate`
  was pushed for a non-submission development run.
- The development run uses one public demo game and performs inference only.
- No competition submission was made.
- The current remote candidate is inference-only. Any fine-tuning is a separate
  local, serial experiment.

## Local versus remote execution plan

The selected high-scoring candidate has an observed peak of approximately
94.5 GiB VRAM and 125.5 GiB host RAM. The local server has 32 GiB VRAM and
62 GiB RAM, so it exceeds both limits before allowing for runtime margin.

Options evaluated:

| Route | Local feasibility | Expected competitiveness | Decision |
|---|---|---|---|
| Run the selected Duck/Qwen3.8 candidate unchanged | No; exceeds both VRAM and RAM | Highest available public baseline | Use Kaggle RTX PRO 6000 |
| Replace the model with a 4B/8B local model | Feasible in 4-bit or BF16 with serial execution | Much lower and would be a different agent | Develop only as a low-cost diagnostic branch |
| Use a generic BFS/heuristic on public environments | Feasible | Limited; does not transfer safely to hidden environments without a generic planner | Useful for local perception/planning tests only |
| Offload the 96 GiB serving stack to host memory | Not feasible with only 62 GiB RAM | Severe latency and likely timeout | Reject |

Recommended split:

1. Keep the local server for data, packaging, static checks, public-game
   analysis, and lightweight agent experiments.
2. Use a private Kaggle notebook with `NvidiaRtxPro6000` for the selected
   high-scoring candidate.
3. Run without submitting first and require explicit approval before the
   competition submission.

The local machine should not be used to estimate the score of a heavily
downscaled model against the selected 96 GiB candidate.

## Non-submission development run

Private kernel v1 was pushed as
`intoxicatinglips/arc3-duck-d-prime-candidate` and ran in non-competition mode.
It stopped with `KernelWorkerStatus.ERROR` in the serving cell before the
benchmark started:

- The harness patch applied cleanly.
- The offline Pennyroyal wheelhouse and SGLang imported.
- `torch.cuda.is_available()` returned `False`.
- No competition submission was created and no model training was performed.

The downloaded log is stored under
`remote_outputs/candidate_duck_dprime_v1/`. A future dev version should add an
early GPU/machine-shape diagnostic before installing the large serving stack;
it should not be blindly retried.

Follow-up diagnostics:

- A minimal private RTX diagnostic kernel confirmed a 97,887 MiB RTX PRO 6000
  Blackwell GPU and a working system `torch 2.11.0+cu128`.
- v2 patched the serving venv to replace the bundled `libcuda` stub with
  `/usr/local/nvidia/lib64/libcuda.so.580.178.04` and isolated
  `sitecustomize`. Model serving then started successfully.
- v2 was terminated by its 12-minute server-start deadline while loading 25/38
  checkpoint shards in about 25 minutes. The benchmark therefore only executed
  the one RESET warm-up action and scored zero.
- v3 raises the dev server-start deadline to 55 minutes. It remains inference
  only: no model-weight training and no competition submission.

v3 completed successfully:

- Model server became ready after 2479 seconds.
- The five-minute `ft09` demo completed 4/6 levels.
- Demo RHAE: `47.62`.
- Actions: 52; generated tokens: 36,541.
- The run exercised the actual model, tool calls, no-op batch stop, environment
  transitions, and benchmark artifact generation.
- No competition submission was made.

## Local post-processing prototype

`src/adaptive_postprocess.py` adds a CPU-only policy layer that does not
duplicate D-prime's existing no-op, fatal-transition, stale-state, and batching
guards. It contributes:

- known no-op substitution with an alternative action;
- state-cycle detection;
- single-step recovery after stagnation;
- adaptive priority reduction for games that stop making level progress.

Five unit tests pass in `tests/test_adaptive_postprocess.py`. The policy has not
yet been integrated into the remote harness because it needs paired replay
evidence against the untouched baseline.

## Required gate before any submission

1. Obtain explicit user approval.
2. Recheck the account's live submission quota with one API call.
3. Confirm the private candidate's model, dataset, and wheelhouse attachments.
4. Push/run the private version only if separately approved.
5. Inspect server startup, harness patch verification, and terminal runtime logs.
6. Confirm the automated submission artifact was generated for all games.
7. Submit at most once and record the reference, status, and score.

## Risk

The main risk is high trajectory variance from sampling, continuous batching,
game scheduling, and time allocation. A single high score is not sufficient to
promote D-prime over the well-audited baseline. The remote runtime and queue
must also be checked immediately before any sensitive action.
