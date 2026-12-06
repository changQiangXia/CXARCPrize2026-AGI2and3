# ARC3 GPU Driver Mount Retry

Recorded: `2026-10-26T16:02:00Z`

## Pulled evidence

The terminal logs and preflight artifacts for the latest matched run were
downloaded and compared with the earlier successful cache-safe run:

- control: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook` version 8;
- treatment: `intoxicatinglips/arc3-agi-boys-cache-safe-noop-guard` version 2;
- both terminal statuses: `KernelWorkerStatus.ERROR`;
- both failed before model setup;
- `nvidia-smi` returned code 12 with
  `NVIDIA-SMI couldn't find libnvidia-ml.so`;
- the preflight torch fallback reported `2.10.0+cpu`, no CUDA, and zero
  devices;
- no competition scoring submission was made.

Remote metadata for both versions still records
`machine_shape="NvidiaRtxPro6000"`. The authenticated account also had
`20.71h` of GPU quota remaining at the time of inspection, so quota exhaustion
and metadata loss are excluded as explanations.

## Diagnosis

The failed preflight started around 6.5 seconds and exhausted three attempts
by about 15 seconds. The prior successful cache-safe run found the host driver
at `/usr/local/nvidia/lib64/libcuda.so.580.178.04` only after about 53 seconds
of ordinary setup. This makes an asynchronous Kaggle driver-mount delay more
plausible than a permanently CPU-only worker.

The system Torch being `2.10.0+cpu` is not decisive: the candidate installs its
CUDA-enabled serving environment later. The missing NVML shared library in the
first 15 seconds is the material observation.

## Guarded fix

The startup preflight now:

- waits up to 120 seconds for the host NVIDIA driver;
- uses bounded attempts at cumulative delays of approximately
  `0, 5, 15, 30, 50, 80, 120` seconds;
- records each attempt's return code, stdout, stderr, and elapsed time;
- retains the Torch fallback and detailed probe artifact;
- still requires exactly one `RTX PRO 6000`, so T4 or CPU workers fail closed;
- remains before wheel installation and the large model precache.

This changes only startup readiness handling. The candidate behavior, matched
panel, single-variable guard comparison, and scoring prohibition are unchanged.

## Authorization

The user authorized another dev retry after the fix. The new matched arms are:

- control version 9;
- treatment version 3.

Both versions were accepted by Kaggle at `2026-10-26T16:06:16Z`.

Competition scoring remains explicitly unauthorized.
