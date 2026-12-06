# Scoring request: ARC2 Evgen Consensus Sparse

Recorded:

- UTC: `2026-11-02T11:34:00Z`
- UTC+8: `2026-11-02T19:34:00+08:00`

Status: `awaiting_explicit_scoring_authorization`

Candidate:

`kaggle_kernels/candidate_arc2_evgen_consensus_sparse/`

Kernel:

`intoxicatinglips/arc2-evgen-consensus-sparse`

Kernel version: `1`

Artifact hashes:

- notebook:
  `95194e695c72024851a6ec3f684807ef67b93ea5aa99b06c0252ca7c8c02a6e2`;
- metadata:
  `41623c0330d8edc0347dc4803b4f8241be6a2700f5822f1db09b8cea6a6a8f12`;
- manifest:
  `4cd4a5e33b6baa721d521d8985b85a6eeb944a6daea1981e8060af0ec414d602`.

Remote dev result:

- status `KernelWorkerStatus.COMPLETE`;
- `120` tasks / `172` outputs;
- `attempt_1` changes `0`;
- changed outputs `0934a4d8_0`, `cbebaa4b_0`, `cbebaa4b_1`,
  `f560132c_1`;
- all four changed outputs exact on public evaluation;
- known losses `0`;
- dev-output task units `3.0 -> 4.0 -> 5.5`
  (baseline -> pre-experts -> final; only four fresh GPU tasks);
- four-task dev units `3.0 -> 4.0`;
- pass A `18.9m`, pass B `17.3m`, `36.1m` remaining, no timeout;
- connector `ok:2`, code-pack `ok:1`, Astra `1` (`0934a4d8_0`),
  exact rules `0`.

The 120-task file is a dev output with fallback for non-dev tasks; its
task-unit total is not a full-pool CV estimate. Use
`research/ARC2_CONSENSUS_DIVERSITY_FULL_120_20261102.json` for the full-pool
selector reference (NVARC-A local selector pool, not a full Evgen model run),
and
`research/ARC2_KOUSHIK_ASTRA_SPARSE_FULL_120_20261102.json` for the
separate Koushik/Astra replay (not the Evgen base).

Requested action, only after explicit user approval:

- submit kernel version `1` to competition scoring once;
- record the submission id, status, public score, and timestamp;
- do not retry or submit another scoring attempt without a new approval.

Prepared command:

```bash
kaggle competitions submit arc-prize-2026-arc-agi-2 \
  -k intoxicatinglips/arc2-evgen-consensus-sparse \
  -v 1 \
  -f submission.json \
  -m "ARC2 Evgen Consensus Sparse v1 approved scoring"
```

After submission, read the authoritative receipt with:

```bash
kaggle competitions submissions arc-prize-2026-arc-agi-2 -v -q
```

Evidence:

`research/ARC2_EVGEN_CONSENSUS_DEV_SUCCESS_20261102.json`

No scoring submission has been made.
