# H67: Pure Summary Conservative Compaction

Registered at `2026-10-29 05:28 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_pure_summary_current_compaction/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-compaction`
- Control: H66 pure summary/current with replacement
- Notebook SHA-256:
  `2b6fcad489e29eb70ae98297d6bd866aad60e50c02fb606802f1b156acf80912`
- Notebook bytes: `628,814`

H67 differs from H66 by exactly one switch:

`ARC3_SUMMARY_REPLACES_HISTORY=0`

At the same summary interval, it retains summaries as checkpoints and leaves
the normal drain boundary active instead of immediately replacing history.

## Why

The public `persistgym` evidence favors summary replacement, but that evidence
uses another model and one run per configuration. Adaptive-floor v1 also showed
that a strong local result can fail to transfer. H67 therefore provides a
matched conservative alternative on the de-adapted base.

## Validation

- H66 control hash unchanged;
- same cell count;
- only title and activation cell differ;
- replacement is `0` exactly once and `1` is absent;
- summary interval, prompt, CURRENT repair, startup hardening, solved memory,
  scheduler, and gameplay policy are exact;
- no adaptive module or controller is present;
- no remote authorization.

The patched fake-agent runtime test confirms the compaction branch appends the
summary request/reply pair, leaving four history messages rather than replacing
the two-message transcript used by H66 replacement. CURRENT metadata repair and
the handoff prompt remain active.

## Matched evaluation

Control:
`intoxicatinglips/arc3-memory-v3-pure-summary-current`

Treatment:
`intoxicatinglips/arc3-memory-v3-pure-summary-current-compaction`

One pass per arm over the exact ten-game panel.

## Kill rule

Reject H67 if compaction summaries cause action starvation, lose an incumbent
win, suppress completed levels, or fail to preserve summary boundaries. Reject
H66 replacement instead if it causes memory loss or post-summary regressions.

## Status

Builder, 28 fail-closed validation checks, and the patched fake-agent runtime
test pass. No remote dev or score exists.
