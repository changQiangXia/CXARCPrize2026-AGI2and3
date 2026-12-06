# H76: H71 with Solved-Level Memory Off

Registered at `2026-10-29 10:38 Asia/Shanghai`.

## Candidate

- Directory: `kaggle_kernels/arc3_length_stub_scoring_memory_off/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-memory-off`
- Control: H71 `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- Control notebook SHA-256:
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`
- Candidate notebook SHA-256:
  `ef4d4e1c149795d77f4f3af2055797e68ac432521fa01f14f8822f8683275d23`
- Candidate bytes: `621,009`

H76 preserves H71 except for two cells:

- title cell `0`;
- memory activation cell `21`.

The only behavioral switch is:

```python
os.environ["ARC3_SOLVED_LEVEL_MEMORY"] = "0"
```

All other cells are byte-exact, including the scoring/pacing prompt,
length-retry patch, dead-reasoning stub, memory module, model, scheduler,
vision, harness patch, and startup hardening. Summary and adaptive control
remain disabled.

## Why

The best observed online score is memory-v3 at `30.23`. The public AGI Boys
v83 reference has a better headline score but does not use the same
solved-level memory, while safe-v3 changed memory content and several other
mechanisms at once. The causal value of solved-level memory is therefore still
unresolved.

There is also prior same-source local evidence on an older Franzen base:

- memory-off mean RHAE `48.238`;
- memory-on mean RHAE `44.716`;
- delta `-3.522`;
- game W/L/T `2/4/4`;
- bootstrap interval still crossed zero.

That older panel was post hoc, did not match its preregistered screen, and did
not include H71's scoring prompt. It is not promotion evidence, but it is a
reason to resolve the memory switch before stacking more mechanisms.

Measured exposure on the startup-hardened ten-game log shows that the switch
is substantive:

- 441 of 836 requests contain the solved-memory block;
- the block is 5,225 characters at the median and 6,586 at the maximum;
- surrogate tokenizer cost is 1,607 tokens at the median;
- median block share is `1.77%` of the full request, maximum `4.97%`;
- only 22 distinct memory blocks occur across the ten games.

Thus H76 tests memory content and transfer behavior rather than an inert
switch. Full audit:

`research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.md`

H76 supplies a same-source memory-on/memory-off pair on the current low-risk
H71 base. It is an attribution arm, not a claim that memory-off is superior.
Its conservative sibling H77 keeps rules/action counts but removes action and
reasoning traces:

`research/experiments/H77_RULE_ONLY_MEMORY.md`

## Local validation

The deterministic builder and fail-closed validator pass. The validator:

- proves that only cells `0` and `21` differ from H71;
- parses the explicit memory value as `"0"`;
- executes the embedded memory installer with off/on configs;
- confirms memory-off returns `disabled_by_config` and does not patch hooks;
- confirms memory-on still patches hooks;
- compiles every code cell and validates nbformat;
- checks metadata, BYOD digest, RTX shape, offline mode, and competition scope;
- confirms the notebook and plan grant no push, dev, or submission authority.

Evidence:

- `research/ARC3_LENGTH_STUB_SCORING_MEMORY_OFF_VALIDATION.json`
- `research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.json`
- `research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`
- `research/ARC3_RESCUE_DEPLOYMENT_AUDIT.json`

## Evaluation

Plan:
`research/experiments/plans/arc3_scoring_prompt_vs_memory_off_dev_1p.json`

The first stage is one matched pass on `dev_default_10`. Primary endpoint is
paired official per-game score. Completed levels, full wins, actions, tokens,
context trims, and wall clock are safety/supporting endpoints.

Dry-run:

```bash
python -m src.push_arc3_matched_dev \
  --mode length-stub-scoring-memory-off
```

The dry-run passes and performs no Kaggle action.

## Status

Locally ready, but sequencing matters. H76 should be considered only after the
H71 scoring-prompt branch has enough evidence to serve as a stable control.
No push, remote dev, or competition submission is authorized.
