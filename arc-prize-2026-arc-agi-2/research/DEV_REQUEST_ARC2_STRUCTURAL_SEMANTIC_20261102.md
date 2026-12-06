# ARC2 structural-semantic dev request

Recorded:

- UTC: `2026-11-02T14:03:00Z`
- UTC+8: `2026-11-02T22:03:00+08:00`

Status: `v2_dev_complete_valid_no_scoring`

Candidate:

`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`

Kernel:

`intoxicatinglips/arc2-evgen-structural-semantic`

Hashes:

- notebook:
  `0e6b5213098b219862dabada493d8648d1a296bb5b8c2486817d05af6ab861a8`;
- metadata:
  `735156156ae5a1bf60e9dcb428b185faadb4bd2dc4cf590edc1cefcaaab9a302`;
- manifest:
  `d58ade27af9e0e277cb541c5c243578f788af81d22ae26d108ee436fc4828a91`.

## Evidence

- exact scored Evgen V21 A/B base;
- structural/consensus and sparse experts already remote-dev validated;
- adds one demonstration-complete horizontal semantic expert;
- public frozen-pool `34.8333 -> 38.3333`, zero loss;
- paired bootstrap `[+0.4167, +6.2500]` points;
- seven independent panels zero-loss;
- actual Evgen A/B panel restores `b5ca7ac4_0` with zero attempt-1 changes;
- full local regression and static validation pass.

## Risk

- the semantic rule has zero triggers on the provided test-shaped sample;
- only one public evaluation output and one real Evgen A/B output have been
  observed for the new rule;
- full 120-task four-L4 parity remains unverified.

## Approval boundary

No command below may run without explicit approval. It does not authorize
scoring.

```bash
cd /root/autodl-tmp/arc-prize-2026-arc-agi-2
kaggle kernels push -p kaggle_kernels/candidate_arc2_evgen_structural_semantic
```

Dev acceptance:

- terminal `COMPLETE`;
- `120` tasks / `172` outputs;
- both A/B pool counts present;
- attempt-1 changes `0`;
- every changed output exact;
- changed-wrong outputs `0`;
- no timeout, OOM, traceback, missing mount, or malformed grid;
- horizontal semantic diagnostics present.

Observed v2:

- `COMPLETE`;
- `120` tasks / `172` outputs;
- `attempt_1` changes `0`;
- changed-wrong outputs `0`;
- horizontal semantic executed and promoted `b5ca7ac4_0`;
- selected seven-task panel `4.0 -> 6.5` task units;
- no timeout/OOM/traceback;
- scoring remains unauthorized.
