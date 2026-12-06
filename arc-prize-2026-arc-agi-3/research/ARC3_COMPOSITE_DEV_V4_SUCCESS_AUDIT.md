# ARC3 Score-First Composite Dev V4 Success Audit

Recorded:

- UTC: `2026-10-25T13:50:00Z`
- UTC+8: `2026-10-25T21:50:00+08:00`

## Kernel status

`intoxicatinglips/arc3-score-first-deterministic-composite` reported:

```text
KernelWorkerStatus.COMPLETE
```

The run completed 10 public games in approximately 25 minutes. The worker
status is successful, but two game sessions crashed and the artifact is not a
matched nonregressive safe/control pair.

## Evaluation

Recomputed RHAE with `src/arc3_local_eval.py`:

- games: `10`
- mean RHAE: `40.932`
- median RHAE: `38.690`
- positive games: `9`
- completed levels: `41`
- actions: `1153`

| Game | RHAE | Levels | Actions |
|---|---:|---:|---:|
| ar25 | 58.33 | 6/8 | 194 |
| ft09 | 47.62 | 4/6 | 96 |
| lp85 | 41.67 | 5/8 | 67 |
| r11l | 28.57 | 3/6 | 43 |
| re86 | 8.33 | 2/8 | 60 |
| sb26 | 95.73 | 8/8 | 153 |
| sc25 | 0.00 | 0/6 | 144 |
| tr87 | 71.43 | 5/6 | 188 |
| tu93 | 21.93 | 4/9 | 112 |
| vc33 | 35.71 | 4/7 | 96 |

This single-pass public diagnostic is not a hidden-score estimate and is not a
non-inferiority result.

The run is classified as **exploratory trial only**. It was neither a
nonregressive candidate run nor an optimization built on the nonregressive
candidate.

## Failure found

`re86` and `tr87` ended with:

```text
FileNotFoundError:
/kaggle/working/runtime_postprocess_status.json.tmp
-> /kaggle/working/runtime_postprocess_status.json
```

The controller persisted one shared status path from concurrent game sessions
using the same temporary filename. One thread could replace or remove the
temporary file while another thread attempted its own replace.

The log also contains intermittent episodic pre-sync/playbook
`FileNotFoundError` messages with the same atomic-write pattern.

## Fix

- runtime and episodic JSON writes now use per-path locks and unique
  process/thread temporary filenames;
- runtime status persistence is telemetry-only: an `OSError` is logged and the
  action path continues;
- concurrent write regression tests cover both runtime and episodic files;
- simulated disk failure no longer interrupts `_normalize_python_actions`.

## Decision

Do not use this v4 run as evidence that the nonregressive safe candidate
passed Stage-0:

- it ran the aggressive deterministic composite;
- hypothesis status shows early fork enabled and retry at 140;
- no same-source v3 control or composite profile/circuit-breaker status exists;
- two game sessions crashed.

The run is useful only as a crash-discovery and performance diagnostic.

## Rebuilt artifacts

After the atomic-write fix:

- nonregressive safe notebook:
  `be7a65a2ea370fa84f14c1705df24702f0f876d850783962155add93a637dffd`
- same-source v3 control:
  `9189f8c25a3f423cc0e0d1e1d185f3166038e3e184e0526f489d6f57633550e3`
- base and isolated Python suites: `452/452` each
- candidate and control static validators: pass

## Artifacts

- `research/ARC3_COMPOSITE_DEV_V4_EVALUATION.json`
- `remote_outputs/composite_dev_v4_success_keyfiles/benchmark.json`
- `remote_outputs/composite_dev_v4_success_keyfiles/arc3-score-first-deterministic-composite.log`
