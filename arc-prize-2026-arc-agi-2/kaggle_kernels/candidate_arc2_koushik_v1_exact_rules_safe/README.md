# ARC2 Koushik V1 Exact Rules Safe

- Kernel: `intoxicatinglips/arc2-koushik-v1-exact-rules-safe`
- Base: Koushik v1 + Astra expert
- Treatment: audited demonstration-exact CPU rules
- `attempt_1` is immutable
- Rules may only fill duplicate or placeholder `attempt_2` slots
- All rules must reproduce every demonstration exactly
- The one noisy `near2:` rule is excluded
- Fail-open on any rule or schema error
- Rule source: public ARC 2026 source bundle, MIT-0
- Remote dev/scoring authorization: NOT GRANTED
