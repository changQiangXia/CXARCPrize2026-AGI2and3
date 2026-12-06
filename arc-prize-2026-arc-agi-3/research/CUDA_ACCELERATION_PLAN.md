# ARC-AGI-3 CUDA Acceleration Plan

Recorded:

- UTC: `2026-10-22T17:42:37Z`
- UTC+8: `2026-10-23T01:42:37+08:00`

## Decision

CUDA-level acceleration is technically possible, but a custom CUDA/Triton
kernel is not the first action. Existing logs show that the production serving
stack already uses CUDA graphs, FlashInfer attention, FlashInfer linear
attention/Mamba, FP8 KV cache, W4A16 quantized weights, and speculative
decoding. The first task is to identify an actually unfused GPU hotspot.

This work is paused for GPU experiments because the ARC2 local A+B evaluation
still owns the GPU. No CUDA compilation, profiler run, serving startup, or GPU
benchmark may start until that job has terminated and the device is idle.

## Evidence from v8

The offline profiler is:

```bash
python3 -m src.arc3_lab profile-serving \
  --serve-log remote_outputs/candidate_duck_dprime_v8/serve.log \
  --benchmark remote_outputs/candidate_duck_dprime_v8/benchmark.json \
  --request-log-dir remote_outputs/candidate_duck_dprime_v8 \
  --graph-bs 1,2,4,7,8,9,10 \
  --output-json research/serving_profile_v8.json \
  --output-markdown research/serving_profile_v8.md
```

It does not import torch and does not touch the GPU.

| Observation | v8 value |
|---|---:|
| Parsed model requests | 442 |
| Cache hit rate by input token | 92.63% |
| Initial prefill share of request forward time | 2.09% |
| Post-prefill share of request forward time | 97.91% |
| Queue share of request forward time | 0.68% |
| Decode samples with CUDA graph | 819 / 819 |
| Median decode throughput | 770.34 token/s |
| Median throughput at batch 10 | 792.52 token/s |
| Median speculative accept length | 2.63 token/step |
| Agent actions | 834 |
| Actions containing generated tokens | 205 |
| Zero-token actions | 629 |
| Model-call share of action wallclock | 99.50% |
| Responses with usage records | 429 |
| Prompt tokens | 22,686,758 |
| Completion tokens | 789,824 |
| Reasoning share of completion | 88.07% |
| Image share of prompt | 14.20% |
| Length-terminated responses | 3 |

An independent v7 log has the same structure: 93.61% cache-hit rate, 1.78%
initial-prefill share, 100% decode CUDA-graph samples, and 99.49% model-call
share. This is consistent enough to rule out a one-run accounting accident.

### What this rules out as a first target

- Grid rendering, image resize, and multimodal preprocessing: relevant to
  token cost and therefore actions, but initial prefill is only about 2% of
  request forward time after cache reuse.
- Prefill-only CUDA graphs: the runtime explicitly reports that prefill graph
  capture is disabled for this multimodal model, and prefill is not the
  dominant measured cost.
- Adding graph shapes `3`, `5`, and `6`: v8 observed them in only 3, 4, and 4
  periodic decode samples respectively. They are already routed through
  padded captured shapes. This is a low-risk micro-optimization, not the main
  opportunity.
- Queue scheduling: its median is 1.59 ms and its aggregate share is 0.68%.

The request-usage records show a second constraint: 88.07% of completion
tokens are reasoning tokens. A faster decoder helps proportionally, but it
cannot compensate for an unbounded reasoning stream. Conversely, changing
output/reasoning length is not a CUDA experiment and must not be attributed to
the kernel work.

Image tokens are 14.20% of prompt tokens at `MULTIMODAL_UPSCALE=10`. Testing
`4` and `8` is a separate configuration experiment because it may reduce both
prefill and decode attention context; it is not evidence for a custom kernel.

### Actual decode hot-path targets

These are hypotheses until Nsight/torch profiler evidence confirms their GPU
time. The model configuration is summarized in
`research/SERVING_MODEL_ARCHITECTURE_20261023.md`: 36 of 48 decoder layers are
linear attention, 12 are full attention, and every layer selects 10 of 512
routed experts. The targets are listed in expected impact order:

1. Mamba/linear-attention replay and short-convolution/state fusion for both
   ordinary decode and speculative verification.
2. Routed-expert W4A16 GEMM and expert scheduling at the observed small
   token-expert shapes.
3. Sampling over the 248,320-token vocabulary, if full logits are still
   materialized.
4. Accepted-token gather and KV/Mamba state advance after speculative
   verification.
5. Compressed QSA indexer selection where the optimized backend still falls
   back to looped/float work.
6. Fused Q/K normalization plus RoPE, when the exact full-attention path
   supports it.

Items 1, 5, and 6 may already be available behind existing runtime kernels. They
must be tested before writing new kernels because a maintained FlashInfer or
SGLang kernel is lower risk and easier to preserve across model revisions.

## Resource gate

Run the following before every GPU experiment:

```bash
python3 -m src.arc3_lab gpu-gate --max-used-mib 512
ps -eo pid,etime,pcpu,pmem,rss,stat,cmd | rg 'arc-prize-2026-arc-agi-2|sglang.*serve'
nvidia-smi --query-compute-apps=pid,process_name,used_memory \
  --format=csv,noheader
nvidia-smi --query-gpu=timestamp,utilization.gpu,memory.used,memory.total \
  --format=csv,noheader
```

Rules:

- Any active ARC2 training, TTT, or inference process blocks the experiment.
- Any non-owned compute process on the GPU blocks the experiment.
- Do not reduce `MEMFRAC`, force a second server, or use MPS to make a
  benchmark fit alongside ARC2.
- Never terminate another job to free memory.
- Training, TTT, full serving, and profiling remain serial.
- A GPU benchmark requires explicit confirmation that ARC2 is terminal and
  that the experiment itself is local; it does not authorize a Kaggle run.
- `gpu-gate` exits nonzero unless memory is below the idle threshold, no
  compute application is present, and no live process references ARC2.

### Hardware parity constraint

- Local GPU: `RTX 4080 SUPER`, compute capability `8.9`, 32 GiB.
- Candidate GPU: `NVIDIA RTX PRO 6000`, configured as Kaggle
  `NvidiaRtxPro6000`; the pinned serving bundle contains an SM120 path.
- The exact production model/serving stack does not fit the local 32 GiB
  device.

A generic Triton kernel can be developed and checked for numerical parity
locally on SM89, but local speed is not a valid proxy for SM120. The final
operator benchmark must run on the candidate GPU. Because online compute is
reserved for minimal dev validation, that final run needs separate user
approval after all local correctness work is complete.

## Experiment ladder

### P0: operator inventory and parity fixture

Collect from the exact pinned runtime:

- model revision and SHA-256;
- SGLang/Pennyroyal wheel SHA-256;
- active server arguments;
- GPU name, driver, CUDA, and PyTorch versions;
- three fixed request fixtures covering batch 1, batch 9/10, and a
  speculative verify step;
- input IDs, attention/KV metadata, random seed, generated token IDs, and
  top-k logits where available.

No optimization is acceptable without a fixture that can distinguish changed
model semantics from harmless launch overhead.

### P1: profile before optimizing

Use Nsight Systems and, where practical, a narrow torch profiler capture.
Record at least:

- decode wallclock and kernel time;
- GEMM, MoE, attention, linear-attention/Mamba, sampling, and CPU launch time;
- CUDA-graph replay versus uncaptured launches;
- synchronization gaps;
- allocator activity and peak VRAM.

Profile one steady-state batch-10 decode interval after warmup. Do not profile
only cold startup or synthetic random-token generation.

The guarded benchmark runner is:

```bash
python3 -m src.arc3_lab operator-bench \
  --repo /path/to/pinned/sglang \
  --python /path/to/pinned/venv/bin/python \
  --case gdn_replayssm_decode_b10 \
  --output-dir research/operator_runs/dry-run
```

This is a dry run by default. Adding `--execute` first performs the same
GPU/ARC2 gate and only then starts subprocesses; if the gate fails, no
benchmark command is launched.

`--case` may be repeated to select multiple cases. The runner parses the
ReplaySSM benchmark's `packed_ms`, `replay_ms`, `speedup`, and state-traffic
ratio into `benchmark_manifest.json`.

Use the pinned runtime checkout
`jpezzulli/sglang-rtxpro6000@d00d88efc8d6281b12be4f4073126aec95038c55`;
different source revisions change the kernel set and invalidate comparisons.

Minimum microbenchmark matrix:

| Case | Exact ARC3 shape |
|---|---|
| Causal convolution update | `B=10`, width `10,240`, kernel `4`, BF16 |
| GDN recurrent decode | `B=10`, `H=16`, `HV=48`, `K=V=128` |
| GDN speculative verify | `B=10`, up to 4 draft positions, same head shape |
| QSA index preparation | decode, 4 index heads, head dim 128, budget 2048, ratio 4 |
| Routed MoE | at most 100 assignments before dedup, 10 of 512 experts |
| LM-head sampling | up to 40 verify rows, vocabulary 248,320 |

Upstream generic benchmarks often use batch `1/16/64/256` or widths `2048/4096/8192`;
those shapes are useful sanity checks but cannot establish a gain for this
workload by themselves.

### P2: existing fused kernels

Test one runtime switch at a time against the exact control server:

| Variant | First check |
|---|---|
| Linear replay SSM | speculative acceptance and generated-token parity |
| Scattered short convolution | Mamba kernel time and exact-state parity |
| Fused QK norm + RoPE | token/logit parity and full-attention kernel reduction |

The current server arguments report all three features disabled:

- `enable_fused_qk_norm_rope=False`
- `enable_linear_replayssm=False`
- `enable_scattered_sconv=False`

They are clues, not automatic wins. Some may be unsupported by this exact
architecture or may require graph recapture.

ReplaySSM is the clearest example of why these are not button flips:

- ordinary ReplaySSM requires the Triton linear-attention backend and a
  `no_buffer` Mamba radix cache, while the candidate uses FlashInfer plus
  `extra_buffer`;
- speculative ReplaySSM is mutually exclusive with the candidate's
  `gdn-mtp-cache-mode=none`;
- the exact-fold path prefers FP32 SSM state, while the candidate uses BF16.

Enabling it therefore creates a coupled cache/protocol experiment. The first
comparison should be a controlled small-profile server, not a full 25-game run.

### P3: kernel-level pass design

Only start a custom kernel after the profile proves a safe, contiguous group
that consumes at least 10% of steady-state decode GPU time and has a plausible
fusion benefit. Candidate passes, in order:

1. `short-convolution + activation + recurrent state update` in the Mamba
   path, including graph-safe in-place scratch buffers.
2. Routed-expert grouped GEMM/scheduling for the measured token-expert shapes.
3. Fused sampling/reduction for the 248k vocabulary if profiling proves that
   logits are materialized.
4. Speculative verification epilogue: gather/select accepted tokens and
   advance KV/Mamba state without a host synchronization.
5. `RMSNorm(Q,K) + RoPE + cache write` for the 12 full-attention layers.
6. Compressed QSA indexer selection only if the runtime trace confirms a
   non-vectorized fallback.
7. Grid/image preprocessing fusion only if a separate trace shows it survives
   after request caching; it is not currently a priority.

The first implementation should be Triton if it reaches the required launch
shape and parity. Move to a `.cu` extension only when Triton cannot express
the required synchronization or is materially slower.

### P4: end-to-end qualification

A kernel is not accepted on synthetic throughput alone. Compare exact control
and treatment with the same fixed request stream and then the locked
`stable_screen`:

```bash
python3 -m src.arc3_lab compare-serving \
  --control research/serving_profile_control.json \
  --treatment research/serving_profile_treatment.json \
  --output-json research/serving_comparison.json
```

The v7 versus v8 audit demonstrates the trap this gate prevents: workloads are
incompatible, raw median decode throughput appears 57.1% higher in v8, while
request milliseconds per output token are 10.7% worse and model-call median
tokens/s are 6.1% worse. Neither direction is a causal speed claim. The
machine-readable report is
`research/serving_comparison_v7_v8.json`.

| Metric | Acceptance |
|---|---|
| Fixed-request token parity | exact for every fixture |
| Top-1/logit parity | within a pre-registered numerical tolerance |
| Decode kernel time | at least 10% lower in the targeted hotspot |
| End-to-end model-call time | at least 3% lower, target 5% |
| Completed levels / RHAE | no regression |
| Peak VRAM | no increase that reduces request capacity |
| Server startup | no material regression |

Kill immediately on semantic drift, nondeterministic token output, a
VRAM-capacity loss, or no end-to-end improvement despite a faster isolated
kernel.

## Expected gain

The current data does not justify a numerical promise. A custom kernel that
only improves prefill can improve end-to-end time by at most roughly 2% on the
observed workload. A 10% improvement in the decode hot path is more valuable,
but the realized end-to-end gain depends on the profiled share of decode time.
A 25% reduction in pure decode compute would be meaningful only if profiling
shows that decode compute, rather than batching, synchronization, or output
length, accounts for most post-prefill time.

The highest expected-value sequence is therefore:

1. Nsight profile;
2. enable and validate existing fused kernels where supported;
3. improve batching/decode configuration if the profile shows launch or
   padding overhead;
4. implement a custom kernel only for a measured hotspot.

## Current status

- Offline profiler implemented and tested.
- v8 and v7 logs analyzed.
- No CUDA code compiled.
- No GPU benchmark or serving process started.
- No ARC2 or Kaggle job interrupted.
- GPU-dependent experiments: blocked by the live ARC2 evaluation.
