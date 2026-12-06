# Lalalia9 Solved-Level-Memory Rescore Audit

Time:

- UTC: `2026-10-23T19:18:35Z`
- UTC+8: `2026-10-24T03:18:35+08:00`

## Correction

The earlier archived metadata reported:

- `lalalia9/arc3-franzen-v19` v1: `31.46`;
- v2: `0.00`.

A fresh exact-version archive now reports:

- v1: `31.46`;
- v2: **`26.70`**.

The earlier `0.00` is therefore a stale/unresolved score observation, not final
evidence that memory produced a zero-score run.

## Exact source identity

The v1 and v2 notebooks were both archived:

- v1:
  `research/public_arc3/lalalia9/v001__scriptVersionId-360154020/source.ipynb`
- v2:
  `research/public_arc3/lalalia9/v002__scriptVersionId-360551725/source.ipynb`

All 11 code cells are byte-identical:

- v1 code SHA-256:
  `4b8a6d54015d9c1e44f6a292415df171a24f0f23aef77741c39015773f93236e`
- v2 code SHA-256:
  `4b8a6d54015d9c1e44f6a292415df171a24f0f23aef77741c39015773f93236e`
- Shared harness patch SHA-256:
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`

The only source change is the top markdown description, which documents the
paper-track writeup and the memory mechanism. Notebook file hashes differ only
because of that markdown:

- v1 notebook:
  `b92f0e033cdd4ef9e12d114284fc5a46f6e783ceb4e4973e92fc5bb44f5d5d8f`
- v2 notebook:
  `f18544c51a76c87b725b3a84473a4cdebfa0e9adb3df214f61b6c5c93a6aa8ab`

## What this proves

This is a rare direct same-code observation:

- exact same policy, model inputs, memory code, scheduler, and serving code;
- two scored versions;
- scores `31.46` and `26.70`;
- delta `-4.76` with no executable change.

It does not prove memory has no effect because there is still no paired
memory-off control under the same terminal conditions. It does prove two other
points:

1. A single run can move several points even when code is unchanged.
2. A processing-time `0.00` must be re-read before it is used as a mechanism
   failure; public score records can change after the first local snapshot.

The `26.70` observation is close to our own `25.78` and to the repeated-copy
literature mean of `25.77`. It makes a low memory-family draw more plausible
without establishing a memory uplift.

## What the author's v2 description adds

The v2 markdown cites the paper-track writeup
“Luck, Tokens and Memory: What Moves a Single-GPU LLM Agent on ARC-AGI-3”.
Its executive summary makes three claims:

- compaction of per-turn prompts and 12 streams instead of 10 looked neutral
  on public simulations but lost roughly `7-8` hidden-leaderboard points;
- keeping Franzen's exact prompt/serving configuration was therefore safer;
- the memory block was written only during an existing history drain and
  measured `94.3%` prefix-cache hit rate with unchanged throughput.

These are medium-grade author-reported observations, not independently
replayed here. They reinforce the project rule that public-game-neutral
efficiency changes can transfer negatively to hidden games.

A single targeted search in `arc-prize-2026-paper-track` for
`Luck, Tokens and Memory` returned `Not found`; no broader paper-track crawl or
retry was performed. The only captured writeup evidence is the author's
summary embedded in notebook v2.

## Impact on the memory candidate

The pending memory-only submission remains a legitimate hypothesis:

- v1 memory-only: `31.46`;
- same-code v2 memory-only: `26.70`;
- our pending memory-only result will add another observation.

The correct decision is to wait for the current submission and then use
paired control/treatment experiments. Do not describe v2 as a failure, and do
not claim that the `31.46` run proves a stable gain.

The current locally hardened memory module adds explicit caps and fail-open
wrappers relative to the compact public patch. Those hardening changes still
need an independent ablation because they change log length and behavior at
the margins.

## Documentation correction policy

For each version used in a decision:

1. Re-read the exact version score once from the immutable version archive.
2. Store the fetch time.
3. Keep stale snapshots for audit history, but do not let them override newer
   terminal scores.
4. Do not treat a transient `0.00`, `ERROR`, or `PENDING` as a policy result.

## Artifacts

- v1 metadata:
  `research/public_arc3/lalalia9/v001__scriptVersionId-360154020/metadata.json`
- v2 source:
  `research/public_arc3/lalalia9/v002__scriptVersionId-360551725/source.ipynb`
- v2 metadata:
  `research/public_arc3/lalalia9/v002__scriptVersionId-360551725/metadata.json`
