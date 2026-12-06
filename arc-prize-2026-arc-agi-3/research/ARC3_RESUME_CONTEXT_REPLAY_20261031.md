# ARC3 Resume-Context Replay

- Run: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/remote_outputs/arc3_safe_arbiter_dev_v3_complete`
- Games: `3`
- Requests / responses: `258` / `255`
- Resume requests: `77`
- Resume control messages: `1402`
- Resume images in logged contexts: `1402`
- Control-character share: `0.132`
- Estimated prompt-token saving from pruning: `0.090`
- Prompts over 100k tokens: `48 -> 20`
- Non-control messages lost: `0`
- Control messages with non-user role: `0`
- Orphan tool results before / after prune: `0` / `0`
- Assistant tool calls retained after prune: `5012`

## Per game

| Game | Requests | Resume requests | Control messages | Control images | Token saving | Prompts >100k | Pruned >100k |
|---|---:|---:|---:|---:|---:|---:|---:|
| `r11l` | 82 | 24 | 724 | 724 | 0.150 | 20 | 0 |
| `re86` | 96 | 27 | 447 | 447 | 0.072 | 14 | 9 |
| `vc33` | 80 | 26 | 231 | 231 | 0.047 | 14 | 11 |

The only control kind present in these logs is `resume`. Pruning removes scheduling restatements and duplicate unchanged board images while retaining assistant reasoning, tool calls, tool results, and executed-action summaries. The token figures are estimates from recorded usage and character shares.
