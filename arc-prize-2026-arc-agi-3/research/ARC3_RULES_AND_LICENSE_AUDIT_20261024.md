# ARC-AGI-3 Rules and License Audit

Time:

- UTC: `2026-10-23T19:08:22Z`
- UTC+8: `2026-10-24T03:08:22+08:00`

Scope: official Kaggle Competition Rules, Code Requirements, and Data
Description for `arc-prize-2026-arc-agi-3`, plus the licenses of the current
candidate inputs.

## Confirmed mechanics

- One competition submission per day.
- Up to two Final Submissions for judging.
- Public leaderboard uses half of 110 hidden games; private leaderboard uses the
  other half. The 25 public environments are for development.
- A grid is at most 64x64 and uses integer cells 0-15.
- Agents may receive up to seven environment actions: `RESET`, `ACTION1`-
  `ACTION5`, coordinate `ACTION6`, and `ACTION7`.
- Per-level score is `min(human_actions / agent_actions, 1.0)` squared.
- Per-game score is a level-index-weighted average; total score averages game
  scores.
- The host calculates the submission file from the agent run.
- No multiple Kaggle accounts.

## External data and code

The competition explicitly permits external data and tools, subject to the
Reasonableness Standard:

- external data must be publicly available and equally accessible to all
  participants for the competition at no cost, or of minimal cost;
- external models are acceptable unless specifically prohibited by the Host;
- excessive access or license cost can make a model, dataset, or tool
  ineligible under the Host's Reasonableness assessment.

The general rules also require any open-source code used in a submission to
carry an OSI-approved license that does not limit commercial use, unless a
competition-specific exception applies.

### Synthetic games

Skyfall `arc-agi-3-games` is Apache-2.0, publicly accessible at no charge, and
contains original generated games rather than hidden competition data. The
games are therefore suitable for local development and validation.

This does not make the panel representative of the hidden set, and it does not
permit training on competition hidden data. The panel remains
`training_allowed=false` in our registry.

### Public official environments

The 25 official public environments are Competition Data. Competition use is
allowed, but the data-security clause forbids redistributing Competition Data
to non-participants. Do not publish our local environment copy or derived
artifacts that redistribute the game files.

## Winner license

Winners must grant the Sponsor a CC-BY 4.0 license for the winning submission
and the source code used to generate it. Winners must provide complete code,
inference/training details, environment information, and reproduction
instructions.

The rules require an open-source system, model, and weights under the OSI Open
Source AI definition, with specific exemptions:

- generally commercially available software can be identified rather than
  relicensed;
- input data or pretrained models with an incompatible license need not be
  relicensed.

The exemption lowers, but does not eliminate, the operational risk: the
participant still needs the right to use each input, and the Host may require
all unidentified license issues to be remediated.

## Current candidate risk

| Input | Declared status | Risk |
|---|---|---|
| Franzen harness patch | Notebook declares Apache-2.0 | Low |
| `jeroencottaar/taaf-kaggle-source-share` | MIT | Low |
| `dfranzen/pennyroyal-v253` | Kaggle dataset-level license is Unknown; upstream Franzen source and Pennyroyal fork are both verified Apache-2.0; bundled dependencies retain upstream licenses | Medium-high, primarily incomplete SPDX/provenance rather than a known contradictory license |
| Intel Qwen3.8 AutoRound weights | Kaggle model metadata declares no license/description; upstream Qwen weights are Qwen Community License 1.0 | Medium; incompatible-pretrained-model exemption may apply, but rights/access must remain valid |
| Albucino MTP drafter | Kaggle model metadata declares no license/description; upstream license unresolved | Medium-high |
| Skyfall generated games | Apache-2.0 | Low |

The `prvsiyan` v17 notebook independently records the Pennyroyal unknown-license
question as unresolved and names an Apache-2.0 alternative:

- `lordhansolo/vllm-main-e975732-arc3`
- `lordhansolo/arc3-vllm-e975732-gdn-recoverssm`
- mixed NVFP4/FP8 Qwen3.8 Flash-Next

That alternative is not a drop-in replacement. Its exact source lineage scored
23.84 in the audited version, below our current 30.23 observation and the
selected Franzen-family sample.

The current Kaggle model metadata for both target and drafter contains only ID,
owner, slug, title, visibility, and empty description; it does not declare a
license. The notebook attribution to Qwen Community License 1.0 is therefore
useful but not a complete drafter/runtime license manifest.

For the serving runtime specifically:

- `da-fr/arc-agi-3-solution` is verified Apache-2.0 by the GitHub license API;
- `jpezzulli/sglang-rtxpro6000` is verified Apache-2.0 by the GitHub license API;
- the Kaggle wheelhouse description says bundled packages retain upstream
  licenses, but the dataset-level field remains Unknown and provides no
  per-wheel SPDX manifest.

This is materially less alarming than an unknown source-code license, but a
winner package should still include a dependency license inventory.

## Decision

Continue using the current candidate for score experiments, but do not treat it
as a cleared final winner-compliance package while the Pennyroyal and drafter
licenses remain unresolved.

Before selecting the two Final Submissions:

1. Seek a Host/Kaggle clarification or a traceable upstream license manifest
   for every Pennyroyal wheel and the drafter.
2. Prefer the OSI-licensed source bundle where we control the code.
3. Keep a tested Apache-2.0 serving fallback available if the unknown-license
   input is ruled ineligible.
4. Do not publish or redistribute Competition Data or private source artifacts.
5. Preserve complete win reproduction documentation in case the submission is
   competitive.

This is an operational competition-risk assessment, not a legal opinion.

## Sources

- [Competition Rules](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/rules)
- [Code Requirements](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/overview/code-requirements)
- [Data Description](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/data)
- [Skyfall game generator](https://github.com/Skyfall-Research/arc-agi-3-games)
- [Current Pennyroyal attachment](https://www.kaggle.com/datasets/dfranzen/pennyroyal-v253)
- [MIT TAAF source share](https://www.kaggle.com/datasets/jeroencottaar/taaf-kaggle-source-share)
