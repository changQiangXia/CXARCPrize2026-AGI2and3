# H13: Visual Upscale 4

Registered at `2026-10-23T18:30:07Z`.

## Hypothesis

The completed memory-only dev used 10x visual upscaling. Request usage shows:

- prompt tokens: `37,990,006`;
- image tokens: `5,118,000`;
- image share: `13.47%`.

A 4x treatment should materially reduce image tokens. VISTA reports 4x/8x
near-8x quality with about 75% fewer image tokens. The local open-weight model
may respond differently, so this is a measured token/throughput hypothesis, not
a score claim.

## Candidate

- Directory: `kaggle_kernels/candidate_duck_memory_up4/`
- Notebook SHA-256:
  `ad7afed3b9ed328640eee77e240d83dfff20d56baec73e8ed91bba89c033b84b`
- Control: `ARC3_MULTIMODAL_UPSCALE=10`
- Treatment: `ARC3_MULTIMODAL_UPSCALE=4`
- Readiness: `research/ARC3_UP4_CANDIDATE_READINESS.json`

The candidate changes no scheduler, memory, prompt, guard, model, or serving
logic. Only the visual upscale is configurable.

## Pre-Registered Evaluation

- Panel: `stable_screen`;
- passes: `4`;
- paired seeds: `0,1,2,3`;
- same model, serving profile, game panel, token budget, and wall-clock budget
  for both arms.

Promotion gate:

- at least `+1.0` mean RHAE or `+2` completed levels;
- image/prompt token ratio falls substantially;
- tokens/action falls or actions/game rises;
- no zero-first-action, timeout, or artifact regressions;
- hard-tail does not regress.

Kill rule:

- visual misreads reduce completion;
- lower upscale does not reduce image tokens;
- token savings do not exceed measured run variance;
- reliability regresses.

## Status

Static readiness is complete. No remote dev or competition submission has been
started, and no score uplift is claimed.
