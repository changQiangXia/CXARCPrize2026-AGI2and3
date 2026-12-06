# ARC3 Asset Mount Probe

Recorded: `2026-10-26T08:29:09Z`

## Purpose

Test whether the candidate queue was caused by stale Kaggle server-side
dataset/model staging or mount state. The probe used the exact same competition,
two datasets, and two models as the candidate pair, but it did not load a model,
run inference, or execute candidate code.

## Configuration

- Kernel: `intoxicatinglips/arc3-asset-mount-probe`
- Version: `1`
- Accelerator: `NvidiaTeslaT4`
- Internet: disabled
- Competition: `arc-prize-2026-arc-agi-3`
- Datasets:
  - `dfranzen/pennyroyal-v253`
  - `dfranzen/taaf-kaggle-source-bundle-copy`
- Models:
  - `dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1`
  - `dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1`
- Scoring submission: none

## Result

The kernel reached `COMPLETE`.

Observed mounts:

| Asset | Path | Files | Bytes |
|---|---|---:|---:|
| Pennyroyal runtime | `/kaggle/input/datasets/dfranzen/pennyroyal-v253` | 211 | 6,701,704,375 |
| TAAF source bundle | `/kaggle/input/datasets/dfranzen/taaf-kaggle-source-bundle-copy` | 73 | 1,518,896 |
| Target model | `/kaggle/input/models/dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/transformers/default/1` | 50 | 181,240,184,163 |
| Drafter model | `/kaggle/input/models/dfranzen/albucino-qwen3-8-flash-next-drafter/transformers/default/1` | 12 | 4,160,111,067 |

Runtime observations:

- actual accelerator: `2 x Tesla T4`;
- probe start: `08:23:44Z`;
- probe completion: `08:23:45Z`;
- GPU quota delta: `7.004s`;
- `GPU time reserved` returned to `0s`.

## Conclusion

The exact candidate attachment graph is healthy and immediately mountable.
There is no evidence of a stale or corrupt Kaggle dataset/model mount cache.
The candidate queue is therefore specific to RTX PRO 6000 worker admission,
not notebook source, local cache, competition data, dataset staging, or model
staging.

Artifacts:

- `remote_outputs/arc3_asset_mount_probe_v1/asset_mount_probe.json`
- `remote_outputs/arc3_asset_mount_probe_v1/arc3-asset-mount-probe.log`
