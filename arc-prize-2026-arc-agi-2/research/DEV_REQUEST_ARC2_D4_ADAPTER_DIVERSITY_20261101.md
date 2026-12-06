# ARC2 D4 adapter-diversity dev request

Recorded:

- UTC: `2026-11-01T04:47:00Z`
- UTC+8: `2026-11-01T12:47:00+08:00`

Status: `held_pending_24_task_confirmation_and_user_approval`

## Candidate

- kernel:
  `intoxicatinglips/arc2-d4-adapter-diversity-astra`;
- local source:
  `kaggle_kernels/candidate_arc2_d4_adapter_diversity_astra/`;
- notebook SHA-256:
  `6a15d9805db9389f505c918ce882d4ec13213144a47efc0b16e4e13963c94029`;
- metadata SHA-256:
  `6669ca41cda0ee2b730e359e01aec5e298062fb59e495e3b26ac2cc7d874f8f6`;
- static validator: all checks pass;
- full project regression: `148 passed`;
- remote execution: one pass, private, offline, Nvidia L4.

## Adapter dataset

- handle:
  `intoxicatinglips/arc2-nabidnur-holdout760-d4-r256`;
- status: `ready`;
- platform file size: `1,057,197,744` bytes;
- raw adapter SHA-256:
  `2d4d09798c6f279db4d5f0e6e1c9019d38c36451b66d2dde7ac2fcf048fa6d82`.

## Treatment

- base checkpoint A is the main pass;
- base-seed B tails remain for ordinary uncertainty;
- D4 adapter C is used only for confident-but-contested outputs;
- base A+B `attempt_1` stays frozen;
- adapter C may fill only a shape-compatible `attempt_2` whose grid is absent
  from the full base pool;
- Astra remains last, attempt-2-only and fail-open.

The D4 adapter passed a fixed eight-task matched pilot:

- control `22.9167`;
- composite `35.4167`;
- gained `31f7f899_0`;
- lost `0`.

The 24-task test-shaped confirmation must pass before this request is eligible.

## Proposed dev

One private non-scoring run:

- tasks: `31f7f899,135a2760,8e5c0c38`;
- purpose:
  - confirm the adapter bundle mounts and loads `506` tensors;
  - reproduce the adapter-diversity gain on `31f7f899`;
  - preserve the control solve on `135a2760`;
  - preserve the second-output solve on `8e5c0c38`;
- full 120-task / 172-output commit schema;
- no competition submit.

## Pass criteria

- terminal `COMPLETE`;
- adapter reports `506` loaded tensors;
- `31f7f899_0` is exact in the final attempts;
- `135a2760_0` and `8e5c0c38_1` remain exact;
- `attempt_1` remains unchanged;
- Astra is `ok` or explicitly fail-open;
- complete schema with no traceback, OOM, mount failure or timeout;
- no scoring submit.

Any retry, changed hash, different kernel or scoring action requires separate
explicit user approval.

## Approval phrase

`批准 ARC2 D4 Adapter Diversity Astra dev，1 pass，不 scoring`
