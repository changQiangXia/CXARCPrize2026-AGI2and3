# ARC3 AGI Boys v83 Startup Safe

- Kernel: `intoxicatinglips/arc3-agi-boys-v83-startup-safe`
- Exact23 control: `arc3_agi_boys_v83_exact23`
- Control SHA-256: `b9d357bbda90da8190d4bb778b352db0d40334b816ffcd0f2a1de561775c78a9`
- Public lineage: AGI Boys v83, historical public `35.35`
- Changed cells: `4`, `12`, and `20` only
- Increase model startup/HTTP grace from `720/900s` to `3300s`
- Isolate Kaggle system `sitecustomize` from the serving venv
- Replace bundled `libcuda` stubs with the non-empty host driver
- Include host NVIDIA/GLVND library paths in the serving runtime
- Increase gateway wait from `600s` to `3600s`
- Retry game-list collection five times
- Retry a failed live start RESET up to four times
- Trim per-game runtime against the original submission deadline

No model, prompt, scheduler formula, memory, vision, action policy, or harness logic is changed. No push, dev, or scoring submission is authorized.
