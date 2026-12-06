# ARC2 D4 Adapter Anchored Astra

Private local candidate shell. No Kaggle push, dev run, dataset upload, or
scoring submission is authorized.

The candidate starts from `ARC2 D4 Adapter Diversity Astra` and changes only
the adapter-novelty trust rule:

- preserve the Qwen baseline submission byte-for-byte unless the adapter gate
  fires;
- require the baseline attempt 1 to equal primary A top-1;
- require the adapter top-1 to equal that same answer exactly;
- only then allow the first lower-ranked adapter grid absent from the complete
  base pool to replace attempt 2, capped at adapter rank 2;
- leave attempt 2 unchanged when the pinned primary top-1 already has full
  support across every observed view;
- keep Astra last and attempt-2-only with fail-open behavior.

Both previously observed adapter gains satisfy this anchor:

- `31f7f899_0`: truth at adapter rank 2, adapter top-1 equals base top-1;
- `8f3a5a89_0`: truth at adapter rank 2, adapter top-1 equals base top-1.

Anchored replay retains both gains and zero losses. Independent confirmation on
the fixed public 16-task eligibility panel is pending.

Notebook SHA-256:
`a8851465f73b2d6e24d1fd6d62257f5b7bdcdc712861c446d08410a2650355e7`

Metadata SHA-256:
`4a55bfbecd08deadbef00fb5e420b5f6143ee3f33242c05517823a1ecf12f592`
