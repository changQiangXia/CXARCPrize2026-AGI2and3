# ARC2 D4 Adapter Diversity Astra

Status: locally validated, remote dev not authorized.

This candidate is an exact structural variant of
`candidate_arc2_adapter_diversity_astra`, with only these identity changes:

- private adapter dataset:
  `intoxicatinglips/arc2-nabidnur-holdout760-d4-r256`;
- adapter SHA-256:
  `2d4d09798c6f279db4d5f0e6e1c9019d38c36451b66d2dde7ac2fcf048fa6d82`;
- kernel ID:
  `intoxicatinglips/arc2-d4-adapter-diversity-astra`;
- title:
  `ARC2 D4 Adapter Diversity Astra`;
- visible dev panel:
  `31f7f899,135a2760,8e5c0c38`.

The execution logic remains:

1. base A pass;
2. base B tail for ordinary uncertainty;
3. D4 adapter C only for confident-but-contested outputs;
4. frozen base A+B attempt 1;
5. adapter contributes only a shape-compatible alternative attempt 2 absent
   from the full base pool;
6. Astra last, attempt-2-only and fail-open.

Validation:

- static variant validator: all checks pass;
- notebook SHA-256:
  `6a15d9805db9389f505c918ce882d4ec13213144a47efc0b16e4e13963c94029`;
- metadata SHA-256:
  `6669ca41cda0ee2b730e359e01aec5e298062fb59e495e3b26ac2cc7d874f8f6`;
- full project regression: `148 passed`.

No kernel push, remote dev or scoring submission has been performed.
