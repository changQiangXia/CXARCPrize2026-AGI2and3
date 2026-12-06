# ARC Prize 2026 ARC-AGI-2 Research Brief

Research snapshot: 2026-10-21 UTC.

Current execution boundaries and baseline decision:
`research/EXECUTION_DECISIONS.md`.

Current discussion synthesis and readiness snapshot:
`research/DISCUSSION_SYNTHESIS.md`.

## Scope

The public competition kernel listing was queried once with 50 results. The API
did not return numeric scores in the list response, so candidate ranking combines
the title's reported score, public votes, source inspection, and offline scores
from the released NVARC candidate harness.

## Project model policy

The project does not train a foundation model from random initialization.
Starting from an existing pretrained checkpoint and applying SFT, LoRA/QLoRA,
adapters, per-task TTT, or other feasible fine-tuning is allowed. The NVARC
candidates in this brief follow that pattern and remain valid research
candidates. Training must be serial, and submission still requires explicit
approval.

## High-scoring public candidates

| Candidate | Reported result | Votes | Observed evidence | Assessment |
|---|---:|---:|---|---|
| `mayankraaz/arc-agi-2-triple-pass-nvarc-sota-35-9-lb` | 35.9% LB | 43 | NVARC+ fork with dynamic pacing, tail reruns, confidence-based extra decoding, stable seeds, and LoRA merge | Highest reported result; recent and only one headline observation |
| `mikelou1/arc-agi2-lb33-89-minimal-perfpatch` | 33.89% LB | 181 | NVARC Qwen3-4B pipeline with per-task TTT, 16 augmented views, DFS, and augmented-NLL reranking | Best-supported public baseline; same lineage has substantial rerun variance |
| `junaid512/arc-agi-31-11` | 31.11% LB | 147 | Reimplementation of the same NVARC pipeline with clearer code and submission handling | Useful independent implementation/fallback |

The public NVARC measurement harness reports the following for the 33.89
notebook lineage:

| Run | Top-2 score | Oracle coverage |
|---|---:|---:|
| Seed 0 | 28.47% | 36.25% |
| Seed 1 | 26.53% | 31.67% |

The harness numbers reproduce the public title's `35.9%` result as a favorable
single draw rather than a stable expected score.

## Discussion findings

- Static partitioning of tasks across four GPU workers can waste hours because
  some workers receive harder tasks and finish much earlier. Dynamic work
  allocation is a material engineering requirement.
- Local evaluation to leaderboard transfer is often weak. Public reports include
  a large TOPAS local-to-LB drop and a TRM drop from about 22% local to 10.83%
  LB.
- The NVARC scorer can miss answers already present in the candidate pool. The
  2025 NVARC lineage reported pass@2 of about 30.5% versus pass@10 of about 40%,
  then 27% public and 24% private LB.
- Four-L4 usage consumes quota at twice the normal rate. At peak, teams were
  effectively limited to one submission every two days by queue and quota.
- A successful notebook run can still fail or time out after consuming a daily
  submission. Save and inspect the version before submitting; accelerators are
  not always preserved when editing metadata.

## Selected candidate

Primary candidate:

- `kaggle_kernels/candidate_nvarc_adaptive/`
- Source: `mayankraaz/arc-agi-2-triple-pass-nvarc-sota-35-9-lb`
- Private package created locally.
- Keep the original public source attached as attribution in the README.

Fallback candidate:

- `research/kernels/mikelou1-lb3389/`

Both use fine-tuning from a pretrained checkpoint rather than training from
scratch. They are candidates for further validation, not automatically approved
submission versions.

## Verification status

- Notebook JSON and schema validated.
- Metadata points to an existing notebook and the correct competition.
- Kernel is private, internet-disabled, and configured for `NvidiaL4`.
- No credentials were found in the candidate package.
- No Kaggle kernel was pushed or run.
- No competition submission was made.

Local GPU setup:

- `torch 2.8.0+cu128` and `torchvision 0.23.0+cu128` installed in the `kaggle`
  Conda environment.
- `flash-attn 2.8.2`, Unsloth `2025.9.7`, Unsloth Zoo `2025.9.9`, and
  Transformers `4.55.4` are installed.
- CUDA tensor and FlashAttention forward-pass checks succeeded on the local
  RTX 4080 SUPER.
- The NVARC Qwen3-4B model was downloaded into `models/` with resumable aria2
  transfers. The model is an existing public checkpoint that can be fine-tuned.

Local validation completed:

- The `5,813,574,154`-byte model archive matches Kaggle's MD5 and all extracted
  files pass SHA-256 verification.
- A serial panel now covers nine tasks and fully solves five.
- Two additional selection-retest tasks showed that naive A+B pooling can lose
  an answer already present in pass A, while a confidence-gated strongest-pass
  selector raises the matched local score from 4.5 to 5.0 task units.
- Public two-seed replay gives the same strongest-pass policy 30.14% versus
  28.47% for seed 0, with no lost outputs; the paired bootstrap interval touches
  zero, so this remains promising rather than confirmed.
- `b5ca7ac4` still fails with A+B because the truth ranks third in pass B. A
  third C pass moved it to rank two and recovered it, but a default third pass
  is not enabled without hidden-budget evidence.
- See `research/LOCAL_VALIDATION.md` for the task ledger and runtime details.
- See `research/SELECTION_AUDIT.md` for the selection comparisons and the
  reproducible offline audit.

These TTT measurements document the public lineage and selector behavior. They
support further serial, budgeted fine-tuning experiments, but do not by
themselves authorize a submission.

## Required gate before any submission

1. Obtain explicit user approval.
2. Confirm that the candidate starts from a documented pretrained checkpoint
   and that its fine-tuning lineage is recorded.
3. Recheck the account's live submission quota with one API call.
4. Confirm the private candidate metadata and required attached model/kernel
   sources.
5. Confirm the final inference weights are exported and fixed, with no parallel
   training running at the same time.
6. Inspect the terminal kernel log and `submission.json` locally before the
   competition submit call.
7. Submit at most once and record the submission reference and final status.

## Risk

The headline `35.9%` is not a stable expectation. The largest known source of
variation is candidate generation/selection on a 240-task hidden set. The local
machine has 16 vCPU, 62 GiB RAM, and a 32 GiB vGPU; it cannot substitute for the
four-L4 Kaggle runtime. Fine-tuning is allowed, but must be serial, budgeted,
and validated locally under the current consensus.
