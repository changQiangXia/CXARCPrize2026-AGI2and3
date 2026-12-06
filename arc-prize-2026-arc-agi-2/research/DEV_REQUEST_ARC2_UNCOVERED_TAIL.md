# ARC2 uncovered-tail dev and conditional scoring

Recorded:

- UTC: `2026-10-30T17:00:27Z`
- UTC+8: `2026-10-31T01:00:27+08:00`

## User authorization

The user explicitly authorized:

1. one dev push/run for this exact candidate;
2. waiting approximately one hour before the first status check;
3. checking every ten minutes after that;
4. if dev completes successfully, submitting that exact kernel version to
   competition scoring without another approval prompt.

## Candidate

- directory: `kaggle_kernels/candidate_arc2_koushik_v1_uncovered_tail`;
- kernel: `intoxicatinglips/arc2-koushik-v1-uncovered-tail`;
- notebook SHA-256:
  `365e152b0d42c6279a9a45fea667967b430f0cefcb413b050707a6bed09006bd`;
- control: `intoxicatinglips/arc2-koushik-v1-astra-expert`;
- control SHA-256:
  `1fa14a27bfe1aa4dcf930cb925b2da4fee8c68a7297317e9b1de81a8f970d7a6`.

## Single treatment

After the primary pass and Astra finalization, identify outputs with no primary
candidate. Run one independent TTT+DFS tail pass only for tasks containing those
outputs.

- tail suffix: `.p3`;
- maximum tail tasks: `12`;
- minimum remaining global time: `1800s`;
- seeds: train `31`, LoRA `211`, eval `47`, score `31047`;
- selection: tail top-2 only for outputs absent from the primary pass;
- no occupied attempt is changed;
- failure leaves the primary submission intact.

## Preflight

- candidate validator: all checks pass;
- ARC2 full suite: `43 passed`;
- notebook contains no submission call or credentials;
- model load-only smoke: pass;
- local serial tail run: in progress separately and not required for the remote
  push decision.

## Push receipt

- pushed at UTC: `2026-10-30T17:00:51Z`;
- pushed at UTC+8: `2026-10-31T01:00:51+08:00`;
- kernel version: `1`;
- first status check not before UTC:
  `2026-10-30T18:00:51Z` / UTC+8 `2026-10-31T02:00:51+08:00`;
- subsequent status cadence: ten minutes;
- no scoring submission before a successful dev terminal status.

## Version 1 failure and retry preparation

Recorded:

- UTC: `2026-10-30T17:08:50Z`
- UTC+8: `2026-10-31T01:08:50+08:00`

Version `1` terminated with `KernelWorkerStatus.ERROR`; no competition scoring
submission was made and no scoring slot was consumed.

The root failure was a hard-coded model mount:

`/kaggle/input/qwen3_4b_grids15_sft139/transformers/bfloat16/1`

Unsloth could not find `config.json` at that path. The finalizer then raised a
secondary `FileNotFoundError` for `/kaggle/inference_outputs`, because the
failed worker had produced no candidate directory.

The prior local load-only smoke replaced the model path with the local model,
so it did not exercise Kaggle mount resolution. The fixed candidate now:

- checks known model mount layouts and then performs a recursive `config.json`
  lookup under `/kaggle/input`;
- runs the visible-dev tail on `291dc1e1`, an output known to have no primary
  candidate, so the treatment is actually exercised;
- makes visible-dev tail failures loud;
- keeps production scoring reruns fail-open.

Preflight after the fix:

- ARC2 full suite: `46 passed`;
- candidate validator: all checks pass;
- new notebook SHA-256:
  `e04e8a69442831f143cd2775e45d90f0bd47b798583e40cffc944121ede978d0`;
- no new dev push has been made;
- retry approval was granted by the user on UTC
  `2026-10-30T17:09:00Z` for this exact notebook hash.

## Version 2 retry receipt

- pushed at UTC: `2026-10-30T17:09:05Z`;
- pushed at UTC+8: `2026-10-31T01:09:05+08:00`;
- kernel version: `2`;
- purpose: visible dev only;
- treatment exercised on: `291dc1e1`;
- first status check not before UTC `2026-10-30T18:09:05Z`;
- subsequent cadence: ten minutes;
- competition scoring authorization: after version `2` reaches a successful
  dev terminal status and produces complete outputs, submit version `2`
  directly without another approval prompt.

## Local treatment result

Recorded UTC `2026-10-30T17:29:00Z` / UTC+8
`2026-10-31T01:29:00+08:00`.

The full serial TTT+DFS tail run completed all six previously uncovered public
tasks. Only `446ef5d2_1` and `5dbc8537_0` generated any decoded candidates;
the remaining six outputs stayed uncovered. No generated candidate pool
contained the truth at any rank. Top-two exact matches were `0/8` and the
task-unit delta was `0`.

The GPU run itself completed normally. Its first post-run audit call hit a
local helper bug after all candidate files had been written; the fixed audit
was rerun from those files without repeating inference.

Artifact:
`research/ARC2_UNCOVERED_TAIL_LOCAL_RUN_20261031.json`.

Experiment ledger decision: `H_UNCOVERED_TAIL = kill`. Remote version `2`
remains subject to the user's explicit conditional scoring authorization.
