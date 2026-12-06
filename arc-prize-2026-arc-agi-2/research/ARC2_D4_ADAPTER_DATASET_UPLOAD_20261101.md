# ARC2 D4 adapter dataset upload

Recorded:

- UTC: `2026-11-01T04:45:00Z`
- UTC+8: `2026-11-01T12:45:00+08:00`

Status: `ready`

## Dataset

- handle:
  `intoxicatinglips/arc2-nabidnur-holdout760-d4-r256`
- URL:
  `https://www.kaggle.com/datasets/intoxicatinglips/arc2-nabidnur-holdout760-d4-r256`
- visibility: private by metadata;
- status: `ready`.

Platform files:

| File | Bytes |
| --- | ---: |
| `README.md` | `829` |
| `adapter_model.safetensors` | `1,057,197,744` |
| `training_manifest.json` | `1,075` |

Kaggle accepted a `833,709,427`-byte gzip and exposes the expanded raw adapter
at the exact source byte size.

## Identity

- raw adapter SHA-256:
  `2d4d09798c6f279db4d5f0e6e1c9019d38c36451b66d2dde7ac2fcf048fa6d82`;
- gzip SHA-256:
  `43a2dfd4bb0c9e7a1646cc72fefaa5c6901f4f66683a80bcf2669b93b2e2063b`;
- tensors: `506`;
- parameters: `528,564,224`.

The gzip passed `gzip -t` before upload.

## Boundary

This action uploaded the private adapter dataset only. It did not push a
kernel, run a remote dev, or submit to the competition.
