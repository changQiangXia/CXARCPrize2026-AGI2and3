# Qwen3.8-Flash-Next Serving Architecture Notes

Recorded:

- UTC: `2026-10-22T17:50:00Z`
- UTC+8: `2026-10-23T01:50:00+08:00`

Source:

- `https://huggingface.co/Intel/Qwen3.8-Flash-Next-W4A16-AutoRound`
- `config.json`, fetched through the AutoDL academic acceleration proxy.
- Reference implementation:
  `huggingface/transformers@5c65f7c651a646bca8a6f85ae3cfa866ee6a606f`,
  `src/transformers/models/qwen4_exp/modeling_qwen4_exp.py`.
- No model weights were downloaded.

## Relevant configuration

| Field | Value |
|---|---:|
| Decoder layers | 48 |
| Full-attention layers | 12, every fourth layer |
| Linear-attention layers | 36 |
| Hidden size | 2560 |
| Full-attention heads | 24 |
| KV heads | 2 |
| Full head dimension | 256 |
| Linear key heads | 16 |
| Linear value heads | 48 |
| Linear key/value head dimension | 128 |
| Linear convolution kernel | 4 |
| Routed experts per layer | 512 |
| Routed experts per token | 10 |
| Routed expert intermediate size | 640 |
| Shared expert intermediate size | 640 |
| Vocabulary | 248,320 |
| Vision depth | 27 |
| Vision hidden size | 1152 |
| Vision patch size | 16 |
| Sparse indexer budget | 2048 |
| Indexer compression ratio | 4 |
| MTP depth | 1 full-attention layer |

Model scale:

- 176B total parameters;
- approximately 6B active parameters per token;
- approximately 51B parameters in the n-gram embedding table.

The 51B n-gram embedding is why the candidate uses
`--ple-offload-embedding`; its host-to-device prefetch path is part of the
decode pipeline and must not be mistaken for ordinary dense model weights.

The live server additionally uses a 139,264-token context, FP8 KV cache,
FlashInfer full and linear attention, speculative decoding with three draft
steps, and a `page_size` of 64.

Derived benchmark shapes:

- linear-attention convolution/QKV width:
  `2 * 16 * 128 + 48 * 128 = 10,240`;
- one linear-attention recurrent state per slot and layer:
  `48 * 128 * 128 = 786,432` values;
- a BF16 state is 1.5 MiB per slot/layer, while an FP32 state is 3 MiB;
- a batch-10 target verify covers at most 40 request-token rows;
- routed MoE sees at most 100 token-expert assignments per layer before
  deduplication/reuse.

These exact shapes should replace the generic shapes in upstream
microbenchmarks, many of which default to widths such as 4,096 or batch sizes
such as 64 that do not match ARC3 serving.

## Quantization boundary

The AutoRound checkpoint is W4A16, but its ignore patterns explicitly retain
large portions of the model at BF16/A16, including:

- `linear_attn`
- `self_attn`
- `shared_expert`
- `hyper_connection`
- `indexer`
- `ple`
- `mtp`
- `visual`

The decode path is therefore not an all-INT4 model. A profiler must separate
the INT4 routed-expert GEMMs from BF16 linear-attention, attention, shared
expert, vision, and MTP work.

## Kernel implications

### 1. Linear attention is the highest-frequency candidate

Thirty-six of 48 decoder layers use the linear-attention/Mamba family. The
per-token path contains:

- key/value/state projections;
- a length-4 causal short convolution;
- SiLU/gating;
- recurrent state update;
- output projection.

Existing FlashInfer linear-attention and `linear_replayssm` paths must be
profiled first. A custom kernel is justified only if Nsight shows the current
causal convolution/state epilogue repeatedly paying separate launch and
memory traffic.

The reference Transformers code already calls fused Hub/FLA kernels:

- `causal_conv1d_update` or `causal_conv1d_fn` for the length-4 convolution;
- `fused_recurrent_gated_delta_rule` for the single-token recurrent update,
  with a PyTorch fallback.

That makes a naive replacement unattractive. The likely custom opportunity is
the speculative multi-token path and the omitted state-update epilogue, not the
basic single-token convolution.

ReplaySSM is also not a simple flag flip in this candidate:

- ordinary ReplaySSM requires the Triton decode backend and
  `mamba-radix-cache-strategy=no_buffer`;
- the candidate uses FlashInfer and `extra_buffer`;
- speculative ReplaySSM is mutually exclusive with the candidate's
  `gdn-mtp-cache-mode=none`;
- the exact-fold path prefers FP32 SSM state, while the candidate uses BF16.

Comparing those variants changes multiple cache/protocol variables and must be
treated as a separate, guarded experiment rather than a kernel micro-optimization.

### 2. Sparse MoE is the largest compute and weight-traffic candidate

Every layer has 512 routed experts, selects 10 per token, and also evaluates a
shared expert. At batch 10 and four speculative positions, router assignments
can reach hundreds of token-expert pairs. The relevant question is whether the
existing grouped GEMM is efficient at the observed small, irregular shapes.

A custom grouped W4A16 GEMM is high risk and should come only after profile
evidence. It is not a reasonable first kernel.

### 3. Speculative verification must fuse state/epilogue operations

The server uses three draft steps and observes a median accept length of 2.63.
The target verifies several candidate tokens per request. Attention and Mamba
state must then advance only for accepted tokens. Host-side gathers, repeated
small launches, or intermediate materialization here can erase speculative
decoding's gain.

The first candidate is a graph-safe gather/select/state-advance epilogue, not
an entire custom attention implementation.

### 4. Sampling over a 248k vocabulary matters

Each decoded token produces logits over 248,320 entries. FlashInfer sampling is
already enabled. The profiler should check whether full logits are materialized
or whether sampling and top-k are fused. A custom sampler is justified only if
profiling shows logit traffic or repeated reductions dominating.

### 5. Full-attention QK norm/RoPE is lower frequency

Only 12 decoder layers use full attention. The sparse indexer has a 2048-token
budget and compression ratio 4. Fusing QK normalization and RoPE may still
help, but its ceiling is lower than a 36-layer linear-attention optimization.
It should be tested through an existing runtime switch before writing a new
kernel.

The reference indexer implementation contains explicit per-batch/per-query
loops and float key-block products. Pennyroyal's compressed QSA backend appears
to replace part of that path, but this must be confirmed in Nsight. If the
optimized backend is incomplete, QSA indexing is a more promising custom
kernel target than a standalone RMSNorm/RoPE kernel.

The pinned runtime's `_use_fused_prep` accepts BF16/FP16 on CUDA with head
dims 64/128/256, even rotary dimensions, and an FP32 RoPE cache. The candidate
configuration satisfies those static conditions. For decode/verify batches
below 1,024 tokens, the indexer is also overlapped on an alternate CUDA stream
with QKV projection and norm/RoPE. The expected state is therefore
“already fused and overlapped”; Nsight must prove a fallback before this
becomes a custom-kernel target.

### 6. Vision preprocessing is not a decode-kernel target

The vision tower is substantial, but v8 shows a 92.6% serving-log prompt cache
hit rate and only a 2.09% initial-prefill share. Image tokens are 14.20% of
prompt tokens, so reducing `MULTIMODAL_UPSCALE` remains a separate
configuration experiment. It is not evidence for a custom vision CUDA kernel.

### 7. The pinned fork already contains specialized kernels

The pinned Pennyroyal fork includes:

- AOT and Triton causal-convolution kernels;
- fused QSA index preparation and compressed-key kernels;
- replay/decode and speculative-fold Triton kernels;
- fused Mamba state-index/scatter helpers.

The existence of a benchmark or flag does not prove it is enabled. It does mean
that a custom implementation must beat a maintained, tested kernel rather than
a naive PyTorch fallback.

## Prioritized profile queries

Nsight Systems should answer, in this order:

1. What fraction of steady-state GPU time is linear attention, routed MoE,
   full attention, sampling, and MTP?
2. How much of linear attention is short-convolution, state update, and output
   projection?
3. How many kernels and how much synchronization occur per speculative verify
   step?
4. Is the W4A16 routed-expert GEMM efficient for the observed token-expert
   shape distribution?
5. Is the 248k-vocabulary sampling path fused, and how much memory traffic does
   it generate?

No custom kernel should be chosen before these answers are measured on the
RTX PRO 6000 target.
