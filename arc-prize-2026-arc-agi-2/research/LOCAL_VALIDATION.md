# ARC-AGI-2 Local NVARC Validation

> **Policy status:** this validation exercised per-task LoRA TTT from an
> existing pretrained checkpoint. That is an allowed fine-tuning route under
> the clarified policy; training must remain serial and submission requires
> explicit approval.

## Environment

- GPU: NVIDIA RTX 4080 SUPER, 32 GiB
- PyTorch: `2.8.0+cu128`
- torchvision: `0.23.0+cu128`
- FlashAttention: `2.8.2`
- Unsloth: `2025.9.7`
- Transformers: `4.55.4`
- Worker count: `1` (strictly serial)
- Model: local `qwen3_4b_grids15_sft139`

## Model integrity

- Download size: `5,813,574,154` bytes.
- MD5 matches Kaggle's validator:
  `b8d2ddd862266927d6ae60bad7f22df2`.
- Tar structure contains 10 model files.
- Both safetensors shards expose all 399 indexed tensors with no missing or
  unexpected keys.
- All generated SHA-256 checksums verify.
- `tokenizer.json` round-trips the digit/newline vocabulary.

## Runtime characteristics

- Base model load: BF16, approximately 6,946 MiB GPU memory.
- Per-task training peak telemetry: approximately 13.0-13.4 GiB.
- Per-task inference peak telemetry: approximately 11.2-17.1 GiB.
- All tasks stay within the local 32 GiB GPU.

## Extended local panel

| Task | Outputs hit | Oracle available locally | Public seed 0/1 oracle |
|---|---:|---|---|
| `e8686506` | 1/1 | Yes | Seed 0/1: yes |
| `7b5033c1` | 0/1 | No | Seed 0/1: no |
| `28a6681f` | 0/1 | No | Seed 0/1: no |
| `0934a4d8` | 0/1 | No | Seed 0/1: no |
| `aa4ec2a5` | 1/1 | Yes | Seed 0/1: yes |
| `36a08778` | 2/2 | Yes | Seed 0: 1/2; seed 1: 2/2 |
| `981571dc` | 1/1 | Yes | Seed 0/1: yes |
| `a6f40cea` | 1/1 | Yes | Seed 0: no; seed 1: pooled yes |
| `b5ca7ac4` | 0/1 with A+B | Yes in B, rank 3 | Seed 0: rank 3; seed 1: yes |

The first seven rows used the original pooled selector. The two added tasks
were run specifically to test pass-aware selection.

Across the current nine tasks, five tasks are fully solved:
`e8686506`, `aa4ec2a5`, `36a08778`, `981571dc`, and `a6f40cea`.

Selection comparison over the same ten test outputs:

| Policy | Score |
|---|---:|
| First pass A only | 4.5 task units |
| Naive A+B pooled kgmon | 4.0 task units |
| Median-gated pooled re-ranking | 4.0 task units |
| Median-gated strongest-pass top-2 | 5.0 task units |
| Rank-fusion gate at q=0.4 | 5.0 task units |

The original pooled selector regressed when `a6f40cea` was added: the correct
grid was already in pass A's top two, but two wrong grids reproduced by both
passes received more combined support and displaced it. The strongest-pass
selector preserves each pass's calibrated top two and avoids that failure.

The final selector applies rank fusion only to the lowest-confidence 40% of
outputs. On the public two-seed archive it scores `30.56%` with no output loss;
on this matched local panel it keeps the same `5.0` task units. Raw scores from
different TTT passes are never compared.

`b5ca7ac4` remains unsolved with A+B because the correct B-pass grid ranks
third. An additional independent C pass moved the truth to rank two and a
strongest-pass replay recovered it. This confirms generator variance, but a
third pass is not enabled by default because its hidden-runtime value is not
yet established.

The local and public results are recorded in
[SELECTION_AUDIT.md](SELECTION_AUDIT.md).

## Submission completeness and threshold diagnostics

The local candidate now rejects malformed or empty candidate lists and fills
only genuinely missing output slots with an explicit deterministic,
shape-aware fallback. The manifest records every fallback key; a fallback-only
hidden-set smoke produces 240 task IDs and 259 output slots matching
`sample_submission.json`.

Rank-fusion quantile sensitivity is recorded in
[`RANK_FUSION_SENSITIVITY.json`](RANK_FUSION_SENSITIVITY.json): fixed
`q=0.40-0.70` is a no-loss plateau at `30.56%`, while nested threshold
selection is `28.89%`. The fixed gate remains the candidate default, with the
selection-optimism caveat retained.

## Commands and artifacts

- Local source generator: `src/prepare_nvarc_local.py`
- Local one-task runner:
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/run_single.py`
- Candidate selection:
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/select_submission.py`
- Offline selection audit: `src/audit_nvarc_candidates.py`
- Selection report: `research/SELECTION_AUDIT.md`
- Telemetry:
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/telemetry.jsonl`
- Full-run telemetry:
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/telemetry.jsonl`
  (entries after the full-run start marker)
- Full-run output:
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/full_eval_passA/`
- Submission:
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/submission.json`

No Kaggle submission has been made.
