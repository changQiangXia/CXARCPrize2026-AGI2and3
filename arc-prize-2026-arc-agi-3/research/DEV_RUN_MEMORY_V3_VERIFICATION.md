# ARC3 Memory Candidate v3 Dev Verification

Checked at `2026-10-23T16:26:55Z`.

## Identity

- Kernel: `intoxicatinglips/arc3-franzen-memory-candidate`
- Version: `3`
- Kernel status: `KernelWorkerStatus.COMPLETE`
- Notebook SHA-256:
  `7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`
- Competition submission: none

## Runtime Result

The non-rerun dev benchmark completed 10 public games, one pass, in
`25m 8s`. Every game received environment actions and produced parseable
event data.

- Games run: `10`
- Games won: `1` (`sb26-7fbdac44`, all 8 levels)
- Mean game score: `49.28`
- Median game score: `45.69`
- Total actions: `1246`
- Total tokens: `907843`

The one win matters only as evidence that the execution path is healthy. This
run was an integration check, not an estimate of hidden-set score.

## Memory Evidence

`solved_level_memory_status.json` reports:

```json
{
  "enabled": true,
  "installed": true,
  "reason": "patched"
}
```

The execution log contains:

- installed status: `1`
- recorded solved levels: `47`
- memory queries: `48`
- compact rules captured: `46`
- context-trim memory injections: `13`

The presence of `pinned` log lines confirms that the memory layer was exercised
at an actual context-trim boundary, not merely installed.

## Failure Checks

The downloaded execution log has no occurrences of:

- `FATAL`
- `Traceback (most recent call last)`
- `CUDA error`
- `out of memory` / `OOM`
- `Kernel died`
- `benchmark failed`

The log ends with successful notebook conversion and has a normal benchmark
summary. The previously observed v1/v2 CUDA startup failure is not present in
v3.

## Artifact Checks

- Authoritative complete download:
  `remote_outputs/memory_candidate_dev_v3_retry/` (`392 MB`, 92 files).
- `benchmark.json`: valid JSON and contains all 10 game runs.
- Ten `*_events.jsonl`: valid JSONL, zero malformed records, every game has
  nonzero actions.
- Ten `*_requests.jsonl`: valid JSONL, zero malformed records.
- Ten prompt logs and ten solver-analysis files are present.
- `solved_level_memory_status.json`: valid JSON; memory installed and enabled.
- Kernel execution log: valid JSON event list with 536 records.
- No zero-byte files remain in the complete output directory.

Selected evidence hashes:

- `benchmark.json`:
  `f13a448f835ea61a9921dd11410eab2ad608fee93995496d334217616a087bf7`
- `solved_level_memory_status.json`:
  `c00cba1e1893ad59ce6a234137428489426d8cf96900c7d699a65f48d9c22a27`
- Execution log:
  `00b3f9d9bfc925cc074e0d75ce4888eb1b0f4270547124bd47c910781069172b`

The first download attempt timed out and was discarded as evidence. The
subsequent complete download is byte-consistent with the separately selected
benchmark, status, and log files.

## Decision

ARC3 v3 dev is valid for the intended integration purpose. The exact-base path
starts on RTX PRO 6000, solved-level memory installs, records and answers level
queries, and injects memory after context trimming without a fatal runtime
error.

No ARC3 competition submission was made. This result does not establish a
score improvement over the base; score impact still requires a controlled
base-versus-memory comparison.
