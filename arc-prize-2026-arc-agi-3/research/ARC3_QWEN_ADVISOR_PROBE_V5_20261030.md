# ARC3 Qwen advisor GPU probe v5

Timestamp: 2026-10-30T03:55Z

## Result

The private GPU probe completed successfully on the ARC-AGI-3 BYOD image.

- Kernel: `intoxicatinglips/arc3-qwen-advisor-model-probe`
- Version: `5`
- Runtime: Python 3.12, PyTorch `2.10.0+cu128`, Transformers `5.0.0`
- Runtime dependency: `bitsandbytes 0.48.0`
- Model: merged Qwen3-1.7B action advisor
- Quantization: NF4 4-bit with BF16 compute
- Load and generation: success
- Probe output: `remote_outputs/arc3_qwen_advisor_model_probe_v5/model_probe.json`

## Root cause found

The dependency dataset is mounted at the legacy path:

`/kaggle/input/arc3-qwen-advisor-deps-v1/bitsandbytes_bundle`

It is not mounted at:

`/kaggle/input/datasets/intoxicatinglips/arc3-qwen-advisor-deps-v1`

Probe v3 only checked the latter path, so `bitsandbytes` was absent from
`sys.path`. Transformers then reported the generic error that 4-bit loading
requires `bitsandbytes>=0.46.1`, even though the correct vendored package was
attached to the kernel.

## Fix and evidence

The probe now checks both documented mount layouts and auto-discovers the
dependency root under `/kaggle/input`. On v5 it found the legacy path, imported
the vendored package directly, and loaded the model in approximately 62 seconds.

The H87 candidate already contains both model and dependency root fallbacks.
Its remote dev must still pass the activation gate (`loaded=true`, positive
triggers/inferences/injections, zero advisor errors, all ten games present);
the standalone probe only proves that the model/runtime path works.

## Full-dev follow-up

The first full-dev attempt with a GPU advisor (kernel v6) failed before
inference with CUDA OOM. The baseline SGLang server occupied 93.15 of 95 GiB,
leaving no room for a second GPU model.

Kernel v7 moved the advisor to a four-thread CPU/BF16 lane and kept the
baseline server at `MEMFRAC=0.96`. The advisor then became fully active:
27 inferences, 23 injected prompts, and zero errors. Its matched offline dev
finished with mean RHAE 77.18 and 61 levels, versus 65.14 and 57 for H84.

However, per-game review rejected v7 as a scoring candidate. Only sb26 and
tu93 actually received advisor prompts. sb26 remained complete at 8/8, while
tu93 regressed from 8 to 5 levels. The apparent gains in other games cannot be
causally attributed to the advisor in a single stochastic pass.

Kernel v8 therefore keeps the CPU isolation but adds a selective gate:

- require first-token action margin >= 0.50;
- veto actions previously observed as no-op or game-over;
- cap the advisor at 6 calls per game and 2 per level;
- cache only accepted advice.

The next dev must pass both activation and per-game nonregression checks before
any scoring run.

Kernel v8 completed, but the selective gate was too strict in practice. It
loaded the model, made 6 inferences, rejected 5 on margin and 1 on evidence,
and injected zero advice. The remote dev mean RHAE was 61.46 with 3 complete
wins. This is not a valid treatment evaluation because the treatment never
became active, so v8 must not be submitted for scoring.

At this point the loose v7 policy is behaviorally active but fails the
nonregression gate, while the strict v8 policy passes safety but fails
activation. Neither is a scoring-ready Qwen advisor candidate without another
approved dev run.
