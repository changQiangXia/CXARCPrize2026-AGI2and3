# ARC3 Matched Asset Fingerprint Gate

Recorded: `2026-10-26T08:56:00Z`

## Problem

File counts and byte sizes can match while two Kaggle regions serve different
or stale cache generations. A matched experiment is then confounded even
though the mount appears healthy.

## Fingerprint design

For target and draft models, startup preflight computes:

- full SHA-256 for `config.json`, generation config, tokenizer files,
  `model.safetensors.index.json`, and chat template;
- size plus SHA-256 of the first and last 64 KiB of every indexed weight shard;
- a deterministic digest over the sorted file and shard fingerprints.

The preflight does not hash all 181GB of target weights. Sampling plus exact
small-file/index hashes keeps startup cost bounded while detecting different
checkpoint generations, stale files, and most same-size cache substitutions.

## Gate behavior

Stage-0 now requires:

- control target fingerprint equals treatment target fingerprint;
- control draft fingerprint equals treatment draft fingerprint;
- both fingerprints are present and non-empty.

A fingerprint mismatch fails the matched run before model loading evidence can
be interpreted.

## Verification

- equal fingerprints accepted;
- mismatched target fingerprint rejected;
- missing fingerprint rejected;
- cache-safe and no-op-guard variants pass static validation;
- Kaggle Python suite: `497/497`;
- base Python suite: `497/497`.

No kernel was pushed and no scoring submission was made.
