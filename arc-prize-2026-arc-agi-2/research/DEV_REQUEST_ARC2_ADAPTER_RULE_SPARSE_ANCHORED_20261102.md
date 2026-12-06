# Dev request: ARC2 anchored adapter/rule sparse candidate

Recorded:

- UTC: `2026-11-02T11:27:00Z`
- UTC+8: `2026-11-02T19:27:00+08:00`

Status: `local_only_awaiting_future_authorization`

Candidate:

`kaggle_kernels/candidate_arc2_adapter_rule_sparse_anchored/`

Kernel:

`intoxicatinglips/arc2-adapter-rule-sparse-anchored`

Artifact hashes:

- notebook:
  `3cbd0cf86ff51eb2237f9ce92b320a99fb23ac6902922991c802ae899a75a1d0`;
- metadata:
  `ea453deddafcb4ae212a7e68dff057cbeb2fc803b3567857fa9e5757a3a2aa29`;
- manifest:
  `51b458af5cc9bcd08390a4feee488b02b4a7b66439e483d7a3a1f8c5603b892f`.

Requested action, only after separate future approval:

- one `NvidiaL4` dev run of the exact candidate;
- inspect `selection_diagnostics.json`, `exact_rule_diagnostics.json`,
  connector/code-pack diagnostics, schema, and terminal status;
- do not submit scoring without separate approval.

Acceptance requirements:

- adapter tensors load (`506` expected) and the log does not show fail-open;
- `attempt_1` remains the primary KGMon top-1;
- adapter promotion requires primary anchor agreement, at least 75% view
  support, and is frozen on fully supported outputs;
- rank 2 may promote a lower-ranked base candidate; rank 3 must be absent
  from the full base pool;
- connector/code-pack and exact-rule overlays remain attempt-2-only and
  fail-open;
- `submission.json` covers all tasks and both attempts;
- every grid is rectangular, in `1..30`, colors in `0..9`;
- no traceback, OOM, mount error, or competition submission.

This candidate has not consumed any of the previously granted dev attempts.
The aggressive adapter dev v1 is now terminal `ERROR` because of a generated
`env = dict(...)` syntax bug; the fixed anchored candidate above includes the
builder correction. The remaining sibling dev is an immutable snapshot:

- `intoxicatinglips/arc2-evgen-consensus-sparse` v1;
- `intoxicatinglips/arc2-adapter-rule-sparse` v1 is `ERROR` and was not retried.
