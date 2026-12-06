# H75: deferred H73 + H74 action-loop stack

Registered at `2026-10-29 10:28 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_length_stub_scoring_action_loop/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-action-loop`
- Control: H71
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- Notebook SHA-256:
  `1ff25d2ea1a2fd3d2ea3a45415f648050802183cd47b13ae5a0b26a53de1b4f4`
- Notebook bytes: `621,305`

H75 enables exactly the two deferred action-loop switches on H71:

```text
ARC3_STEP_VERIFICATION_HINT=1
ARC3_AUTO_FRAME_DIFF=1
```

The intended loop is:

```text
automatic object-level diff
  -> predicted multi-step effect
  -> code-level actual/predicted check
  -> stop on a theory-invalidating mismatch
```

## Why this is deferred

H73 and H74 are complementary but unmeasured independently. Combining them now
would make it impossible to attribute:

- token inflation from automatic diffs;
- changed tool-call and batching behavior from the verification prompt;
- a win/loss change to either mechanism.

H75 therefore reports:

- static validity: yes;
- ready for dev: no;
- component gates: H73 and H74 each must pass a matched safety test first.

## Validation

All 30 fail-closed checks pass:

- H71 unchanged;
- only title and activation cell `22` differ;
- both switches appear once;
- scoring prompt, length retry, and dead-reasoning stub remain exact;
- summary and adaptive control remain absent;
- solved memory, harness patch, and gameplay policy spans remain exact;
- patched `ToolAgent` rendering is 14,780 characters and contains both
  components exactly once;
- metadata is private/offline/RTX/pinned-BYOD and no submission call exists.

## Status

Locally valid and intentionally deferred. No push, remote dev, or scoring
submission exists.
