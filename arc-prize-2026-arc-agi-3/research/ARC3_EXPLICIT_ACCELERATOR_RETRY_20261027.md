# ARC3 Explicit Accelerator Retry

Recorded: `2026-10-26T16:12:27Z`

## v9/v3 receipts

The version-specific outputs were downloaded to:

- `remote_outputs/arc3_agi_boys_cache_safe_v9_retry3/`
- `remote_outputs/arc3_agi_boys_cache_safe_noop_guard_v3_retry3/`

Both arms reached `KernelWorkerStatus.ERROR` after the bounded GPU probe:

- attempts were recorded at approximately `0, 5, 15, 30, 50, 80` seconds;
- every attempt returned code `12`;
- every error was `libnvidia-ml.so` not found;
- system Torch remained `2.10.0+cpu` with zero CUDA devices;
- neither arm reached model installation, weight loading, or candidate logic;
- no competition scoring submission was made.

## New evidence

The public Kaggle CLI guide, discussion `683172`, documents that an RTX PRO
6000 can be requested explicitly when pushing:

```bash
kaggle kernels push -p <folder> --accelerator NvidiaRtxPro6000
```

The installed CLI is `2.2.5` and supports this flag. Its API source uses
`acc` to override the accelerator request.

The prior pushes supplied only local metadata. Therefore the next run must use
the explicit flag. Remote metadata retaining `NvidiaRtxPro6000` is not proof
that the runtime received an RTX worker.

A public RTX probe completed on two Tesla T4s despite recording
`machine_shape="NvidiaRtxPro6000"` in its metadata. This confirms that
Kaggle can substitute an accelerator while preserving the requested shape in
metadata. The candidate still fails closed on anything other than one RTX PRO
6000.

## Durable guard

`src/push_arc3_matched_dev.py` now:

- validates both kernel identities, privacy, GPU enablement, RTX shape,
  competition scope, and internet-off settings;
- always supplies `--accelerator NvidiaRtxPro6000`;
- supports dry-run validation by default;
- only pushes kernels and contains no polling or competition submission path.

The next matched retry is control version 10 and treatment version 4, both
dev-only. Competition scoring remains unauthorized.

Both versions were accepted by Kaggle at `2026-10-26T16:12:27Z`.
