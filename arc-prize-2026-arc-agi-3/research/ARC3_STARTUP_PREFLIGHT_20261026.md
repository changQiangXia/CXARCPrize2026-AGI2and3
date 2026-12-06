# ARC3 Startup Preflight

Recorded: `2026-10-26T08:43:00Z`

## Motivation

Recent public incidents included:

- RTX PRO 6000 requests silently running on a different GPU;
- model-mount errors before loading;
- slow or poisoned regional dataset/model caches;
- empty or incomplete mounted model directories;
- failures discovered only after expensive installation or model setup.

The candidate already had a GPU assertion and late server-cell shard checks.
The new preflight moves equivalent checks to the first environment cell, before
wheel installation, source processing beyond the harness patch, or the 185GB
model precache.

## Fail-closed checks

The preflight writes `/kaggle/working/startup_preflight.json`.

Before heavy setup it verifies:

- exactly one visible GPU;
- the GPU name contains `rtx pro 6000`;
- target and draft model directories resolve;
- `config.json`, generation config, tokenizer files, and the safetensors index
  are present;
- every shard referenced by both indexes exists, is non-empty, and has a safe
  relative path;
- target and draft shard counts and total bytes are recorded;
- the wheelhouse requirements lock exists;
- exactly one SGLang wheel and one `uv` wheel are present;
- the source bundle contains `benchmark_initial.pkl`.

On any mismatch, the preflight writes `status=failed` and the exception before
raising, so Kaggle output identifies the infrastructure failure directly.

The Stage-0 gate now consumes this artifact for `agi_cache` runs. A run fails
closed unless both control and treatment report:

- `status=ready`;
- exactly one RTX PRO 6000;
- a complete positive-size target shard graph;
- a complete positive-size draft shard graph;
- valid wheelhouse wheels and requirements;
- a valid source bundle.

Target and draft assets also carry deterministic fingerprints: exact hashes for
the model index and small metadata/tokenizer files, plus first/last 64 KiB shard
samples. Both matched arms must report identical fingerprints. See
`research/ARC3_MATCHED_ASSET_FINGERPRINT_20261026.md`.

For the no-op-guard branch, the same gate also accepts an explicit expected
`ARC3_NOOP_REPEAT_GUARD` value, so guard activation can be checked without
weakening the startup gate.

## Shared placement

The preflight is identical in treatment and control. It changes no model,
prompt, scheduler, action policy, or scoring behavior. The cache-safe
treatment/control difference remains limited to title and profile cells.

## Current identities

- cache-safe treatment SHA-256:
  `016c9d623b7150b8bb66a5845b4529c56f6731f367138c981325151818c9e58a`
- cache-safe control SHA-256:
  `dd7a753762927bbebcb65f57119026f32c626681bcbfc2452eb4372849ee7bb8`
- no-op-guard treatment SHA-256:
  `2f0564fafd3a1e2351b6879f68d448ea948fb8f49efdd49a4c35e4ca53da53d9`

## Verification

- original cache-safe treatment/control static validation: pass;
- no-op-guard static and behavior validation: pass;
- preflight is fail-closed and appears before precache/install cells;
- startup/preflight gate unit tests include correct RTX, wrong T4 rejection,
  failed status rejection, missing-artifact rejection, and AGI cache guard
  variants;
- Kaggle Python suite: `497/497`;
- base Python suite: `497/497`.

No kernel was pushed and no scoring submission was made.
