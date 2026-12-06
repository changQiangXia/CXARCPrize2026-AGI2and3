# ARC3 Evidence-Loop Trim Fix Dev Readiness

Recorded: `2026-10-26T17:37:46Z`

## Candidate

- kernel: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`
- next version: 12
- profile: `agi_cache`
- `ARC3_NOOP_REPEAT_GUARD=0`
- notebook bytes: 659023
- notebook SHA-256:
  `de2a4f897725c19f9600ec8f65415a631589a94d8eb2b5af0f284e083dd8cdb1`
- accelerator: `NvidiaRtxPro6000`
- runtime image:
  `gcr.io/kaggle-private-byod/python@sha256:57e612b484cf3df5026ee4dcc3cb176974b22b2bc0937fb1e16132a8be4cb13c`

## Correctness fix

The v11/v5 logs showed repeated:

```text
EVIDENCE_LOOP trim refresh error ignored:
EvidenceLoopConfig object has no attribute max_verified_facts
```

The episodic controller now stores the authoritative `EpisodicConfig`, and
the evidence-loop trim hook passes that object to `force_render`.

The no-op guard audit now scans every request snapshot, deduplicates by
`tool_call_id`, and can recover override or redirect evidence even after
context trimming.

## Local verification

- base Python: `512/512`;
- isolated Kaggle Python: `512/512`;
- cache-safe validator: pass;
- no-op-guard validator: pass;
- nonregressive validator: pass;
- frontier factorial validator: pass;
- evidence-loop dev launcher dry-run: pass;
- unauthorized `--execute`: fail closed, no push;
- old v11/v5 output is correctly rejected by the new validator for:
  - the observed trim-refresh exception;
  - evidence retrieval remaining inert.

## Planned single-arm dev

Plan:

- `research/experiments/plans/evidence_loop_trimfix_smoke.json`

The single-arm run is for telemetry repair, not score selection. Hard
acceptance requires:

- exact RTX PRO 6000 admission;
- 38 target shards and 2 draft shards;
- server ready and positive model activity;
- ten clean games;
- no trim-refresh exception;
- all ten evidence metric files;
- dev mode rather than competition rerun.

Activation acceptance requires positive helper calls or retrieval turns and a
complete evidence schema.

## Authorization

The plan currently has:

- `kernel_push_authorized=false`;
- `remote_dev_authorized=false`;
- `competition_submission_authorized=false`.

The launcher command is:

```bash
python -m src.push_arc3_matched_dev \
  --mode evidence-smoke \
  --execute
```

It will refuse to push until both dev-authorization fields are explicitly
enabled. No scoring path exists in this launcher.

The user approved the single-arm dev with `推`. Version 12 was accepted by
Kaggle at `2026-10-26T17:38:46Z`. No competition scoring submission was made.
