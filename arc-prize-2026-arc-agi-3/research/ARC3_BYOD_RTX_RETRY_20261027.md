# ARC3 BYOD RTX Retry

Recorded: `2026-10-26T16:16:44Z`

## v10/v4 receipts

Version-specific outputs were downloaded to:

- `remote_outputs/arc3_agi_boys_cache_safe_v10_retry4/`
- `remote_outputs/arc3_agi_boys_cache_safe_noop_guard_v4_retry4/`

Both arms failed before model setup with the same result as v9/v3:

- `nvidia-smi` returned code `12` at approximately
  `0, 5, 15, 30, 50, 80` seconds;
- `libnvidia-ml.so` was absent throughout;
- system Torch had no CUDA runtime or devices;
- no candidate code, model load, or game action ran;
- no scoring submission was made.

Passing an explicit `--accelerator NvidiaRtxPro6000` therefore did not change
the runtime assignment.

## Public differential

A recent public ARC3 notebook,
`ondrewsha/arc-agi-3-stack-s16`, completed and printed:

```text
GPU: NVIDIA RTX PRO 6000 Blackwell Server Edition capability: (12, 0)
```

It uses the same competition, target model, draft model, Pennyroyal wheelhouse,
source bundle, Python 3.12 wheel, and RTX request as this candidate. The
material difference is its runtime image:

```text
gcr.io/kaggle-private-byod/python@sha256:57e612b484cf3df5026ee4dcc3cb176974b22b2bc0937fb1e16132a8be4cb13c
```

The project candidate had remained pinned to:

```text
gcr.io/kaggle-images/python@sha256:e5452ce6268c2e8345cfe5141f31ca7ff47032aca46a7ea532bbb87481281d0c
```

The pinned public base image has now been observed to produce no NVIDIA driver
mount in five matched attempts, across both implicit and explicit RTX requests.

## Change

- all candidate metadata generation now uses the verified private BYOD image
  used by the successful RTX run;
- the dev launcher rejects any other Docker image before pushing;
- notebook source hashes are unchanged;
- the fail-closed RTX identity check remains in place.

The next matched retry is control version 11 and treatment version 5. It is
dev-only; scoring remains unauthorized.

Both versions were accepted by Kaggle at `2026-10-26T16:19:12Z`.
