# ARC3 AGI Boys Cache-Safe Stage-0 Dev Run

Recorded:

- First push UTC: `2026-10-26T05:07:09Z`
- First retry UTC: `2026-10-26T05:12:53Z`
- Second retry UTC: `2026-10-26T05:15:02Z`
- Control-only retry UTC: `2026-10-26T05:16:17Z`
- Second control-only retry UTC: `2026-10-26T05:18:09Z`
- Third control-only retry UTC: `2026-10-26T05:19:11Z`
- Fourth control-only retry UTC: `2026-10-26T05:20:11Z`
- Fifth control-only retry UTC: `2026-10-26T05:23:43Z`
- Sixth control-only retry UTC: `2026-10-26T05:25:45Z`
- Seventh control-only retry UTC: `2026-10-26T05:26:49Z`
- Eighth control-only retry UTC: `2026-10-26T05:29:44Z`
- Ninth control-only retry UTC: `2026-10-26T05:31:34Z`
- Tenth control-only retry UTC: `2026-10-26T06:28:23Z`
- Eleventh control-only retry UTC: `2026-10-26T06:29:45Z`
- Corrected pair retry UTC: `2026-10-26T06:40:01Z`
- Second corrected pair retry UTC: `2026-10-26T06:42:38Z`
- Third corrected pair retry UTC: `2026-10-26T06:47:56Z`
- Clean-identity retry UTC: `2026-10-26T06:51:17Z`
- Approval:
  `批准 ARC3 AGI Boys cache-safe Stage-0 dev，两个 kernel 各 1 pass，不提交 scoring`
- Status: both clean identities cancelled by Kaggle before execution

## Pushed kernels

Treatment:

- Kaggle ID: `intoxicatinglips/arc3-agi-boys-cache-safe-clean`
- active retry version: `1`
- URL:
  <https://www.kaggle.com/code/intoxicatinglips/arc3-agi-boys-cache-safe-clean>
- notebook SHA-256:
  `4811b7596d3a5f4fa3a20811628191971538f79277edec7cb717aca8b7edbf8f`

Control:

- Kaggle ID:
  `intoxicatinglips/arc3-agi-boys-public-control-clean`
- active retry version: `1`
- URL:
  <https://www.kaggle.com/code/intoxicatinglips/arc3-agi-boys-public-control-clean>
- notebook SHA-256:
  `dfbb6ca1d5cd90fb357443ef2959717adadc7045f5ffcef75b765046e6938095`

## Scope

- private kernels;
- internet disabled;
- RTX PRO 6000;
- `dev_default_10`;
- one pass per arm;
- no competition scoring submission.

Version history:

- version 1: both kernels remained queued and were manually superseded;
- version 2: both kernels remained queued and were manually superseded;
- version 3: resubmitted once after the second explicit user instruction.
- version 4: control-only resubmission after version 3 control remained queued.
- version 5: second control-only resubmission after version 4 remained queued.
- version 6: third control-only resubmission after version 5 remained queued.
- version 7: fourth control-only resubmission after version 6 remained queued.
- version 8: fifth control-only resubmission after version 7 remained queued.
- version 9: sixth control-only resubmission after version 8 remained queued.
- version 10: seventh control-only resubmission after version 9 remained queued.
- version 11: eighth control-only resubmission after version 10 was cancelled.
- version 12: ninth control-only resubmission after version 11 remained queued.
- version 13: tenth control-only resubmission after version 12 remained queued.
- version 14: eleventh control-only resubmission after version 13 remained queued.
- corrected version 4/treatment and version 15/control pair pushed after
  startup-retry and precache fixes.
- corrected pair re-pushed as treatment v5 and control v16 after both prior
  corrected versions remained queued.
- corrected pair re-pushed as treatment v6 and control v17 after both v5/v16
  remained queued.
- fresh kernel identities were created for treatment/control so no historical
  version output or per-kernel queue state is reused.

## Local preflight

- candidate/control static validation: pass;
- base and isolated Kaggle tests: `479/479`;
- local/remote preflight ready: `true`;
- scoring authorization: `false`.

## Pending checks

- wait for terminal kernel status;
- download outputs;
- verify all ten games;
- verify `server_health.json` reaches `ready`;
- verify episodic/evidence metrics per game;
- verify control is evidence-disabled;
- verify treatment is evidence-enabled and non-inert;
- run the Stage-0 safety gate.

No scoring decision will be made from this one-pass run.

## Cache and source audit (2026-10-26 05:27 UTC)

Observed statuses:

- treatment version 3: `KernelWorkerStatus.RUNNING`;
- control version 10: `KernelWorkerStatus.CANCEL_ACKNOWLEDGED`.

Pulled control version 10 source and compared it with local:

- remote and local both contain 45 cells;
- all cell sources are identical;
- canonical source SHA-256:
  `f635299ee491654e9788a4564c9a009026a4b8b33d7bf03418fc155cd904ba23`;
- package-level notebook JSON differs because Kaggle rewrites serialization
  and generated metadata.

Cache-sensitive paths:

- `/kaggle/taaf-kaggle-source-share` is deleted before every source-bundle
  copy;
- `/kaggle/working` is session-scoped and receives fresh episodic/evidence
  stores;
- `/tmp/sgl-intel` is initialized within the run container and guarded by an
  install marker;
- source bundle and imported runtime are copied/applied in a deterministic
  order.

Conclusion: no evidence that stale notebook/source cache caused the queue
state. Control version 10 was cancelled, while treatment version 3 was actively
running. Repeated pushes create new queued versions and therefore reset queue
position rather than cleaning a demonstrated cache problem.

## Treatment version 3 completion audit

Observed:

- status: `COMPLETE`;
- duration: `19m 30s`;
- games: `10`;
- total actions: `1` (warmup RESET only);
- total generated tokens: `0`;
- mean score: `0.00`.

Serving timeline:

- model precache loaded 185.40GB in `1095.99s`;
- target model shards took `1104.91s`;
- health monitor still reported `loading` at `1170.15s`;
- benchmark ended before SGLang reached ready.

Failure mechanism:

1. benchmark was released by the nonblocking health change;
2. the first analyzer grace was only `900s`;
3. after grace expired, each game exhausted 11 consecutive analyzer failures;
4. all ten games ended before the 20-minute model-load path completed.

This is a startup/retry regression, not evidence against cache-safe memory.
Control never executed, so no matched Stage-0 comparison exists.

## Corrective candidate changes

- first-request analyzer grace increased from `900s` to `2400s`;
- model precache starts immediately instead of waiting 60 seconds;
- model precache concurrency increased from 3 to 12 readers;
- duplicate server-cell precache start removed;
- non-scoring dev per-game window increased from 25 to 45 minutes;
- warmup RESET and nonblocking health monitoring remain enabled.

The corrected notebooks were validated and pushed under clean identities but
were cancelled before execution:

- treatment SHA-256:
  `d26a1ebcf64a0c679c36158ad6ad2c62332f47fc6baf7311fbd7bcbe8a7c72aa`;
- control SHA-256:
  `d5c3988106b5fbb62e1064bac45389720cfaf2e1a2a2b2eedddc2952a19b6171`;
- local candidate/control validation passes;
- base and isolated Kaggle suites pass `479/479`.

## Queue diagnosis (2026-10-26 07:18 UTC)

The repeated "retry" observations before this audit were not reliable
version-specific status checks. The installed Kaggle CLI 2.2.4 parsed a suffix
such as `owner/slug/6` but omitted that version from
`GetKernelSessionStatus`; every such call returned the notebook's latest
session status. Kaggle CLI 2.2.5 fixes this by sending the API label `v6`.
The isolated `kaggle` environment has now been upgraded from 2.2.4 to 2.2.5.

Version-specific status after the upgrade:

| Arm | Version | Status | Log bytes |
|---|---:|---|---:|
| treatment | 3 | `COMPLETE` | previously downloaded |
| treatment | 4 | `CANCEL_ACKNOWLEDGED` | not checked |
| treatment | 5 | `CANCEL_ACKNOWLEDGED` | not checked |
| treatment | 6 | `CANCEL_ACKNOWLEDGED` | 0 |
| control | 10 | `CANCEL_ACKNOWLEDGED` | not checked |
| control | 14 | `CANCEL_ACKNOWLEDGED` | not checked |
| control | 15 | `CANCEL_ACKNOWLEDGED` | not checked |
| control | 16 | `CANCEL_ACKNOWLEDGED` | not checked |
| control | 17 | `CANCEL_ACKNOWLEDGED` | 0 |
| clean treatment | 1 | `CANCEL_ACKNOWLEDGED` | 0 |
| clean control | 1 | `CANCEL_ACKNOWLEDGED` | 0 |

Quota readback at approximately 07:10 UTC:

- GPU time used: `33,293.721s`, or `9.248h`;
- GPU time reserved by running sessions: `0s`;
- weekly allowance: `30h`;
- weekly reset: `2026-10-31T00:00:00Z`.

All post-v3 sessions are therefore terminal now, and no GPU session lease is
reserved. The corrected and clean jobs never produced a container log, so
their failure occurred before notebook execution. This rules out notebook
source, `/kaggle/working`, `/tmp/sgl-intel`, model precache, and all other
in-container cache paths as causes of the queue wait.

Public competition kernels using `NvidiaRtxPro6000` were observed `RUNNING` or
`COMPLETE` at the same time, so the RTX PRO 6000 fleet and the competition were
not globally unavailable. The remaining explanation is account/kernel-level
accelerator scheduling or admission state, potentially aggravated by rapidly
creating and cancelling many batch GPU sessions. The supported next step is
one lightweight RTX-only diagnostic push, not another candidate or matched
pair. No diagnostic push or competition submission is authorized by this
record.

The authorized diagnostic was later pushed once as
`intoxicatinglips/rtx-device-diagnostic` version 3. It completed, but Kaggle
silently substituted two Tesla T4 GPUs even though both the submitted and
remote metadata reported `NvidiaRtxPro6000`. Its GPU quota delta was
`28.955s`. See
`research/ARC3_RTX_ADMISSION_PROBE_20261026.md` for the result and artifact
paths.

## Corrected clean-pair retry (2026-10-26 07:47 UTC)

After the diagnosis, the user requested a direct treatment/control retry.
Both corrected notebooks were verified byte-for-byte against their clean
identity copies and pushed once:

- treatment:
  `intoxicatinglips/arc3-agi-boys-cache-safe-clean` version 2;
- control:
  `intoxicatinglips/arc3-agi-boys-public-control-clean` version 2;
- treatment SHA-256:
  `d26a1ebcf64a0c679c36158ad6ad2c62332f47fc6baf7311fbd7bcbe8a7c72aa`;
- control SHA-256:
  `d5c3988106b5fbb62e1064bac45389720cfaf2e1a2a2b2eedddc2952a19b6171`;
- both pushes were accepted;
- no scoring submission was made.

The pair is subject to a five-minute no-polling window before the first status
check.

First check at `2026-10-26T07:52:15Z`:

- treatment v2: `QUEUED`;
- control v2: `QUEUED`;
- GPU quota used: `33,350.729s`;
- GPU quota reserved: `0s`.

Neither arm received a worker during the five-minute window. In line with the
established no-polling policy, the pair was not repeatedly queried and was not
retried automatically.

After the user explicitly requested another retry, the unchanged corrected
pair was pushed again at approximately `2026-10-26T07:53:45Z`:

- treatment:
  `intoxicatinglips/arc3-agi-boys-cache-safe-clean` version 3;
- control:
  `intoxicatinglips/arc3-agi-boys-public-control-clean` version 3;
- both pushes were accepted;
- no scoring submission was made.

The v3 pair is again subject to one status check after a five-minute
no-polling window.

User-reported stuck check at `2026-10-26T07:56:10Z`:

- treatment v2: `CANCEL_ACKNOWLEDGED`;
- treatment v3: `QUEUED`;
- control v2: `CANCEL_ACKNOWLEDGED`;
- control v3: `QUEUED`;
- GPU quota used: `33,350.729s`;
- GPU quota reserved: `0s`.

The superseded v2 sessions are terminal, so stale v2 sessions are not holding
the account's two batch-session slots. The active v3 pair is waiting for an
RTX worker while no GPU session lease is reserved.

## Stop condition reached (2026-10-26 08:16 UTC)

The user observed that both v3 arms remained `QUEUED` for more than 20 minutes
after the `07:53:45Z` push. Combined with:

- zero reserved GPU time;
- previous v3 and v4 lightweight probes being silently placed on T4;
- public RTX PRO 6000 jobs running elsewhere;
- the corrected pair being byte-identical across clean identities;

this is treated as persistent RTX worker admission starvation for the account,
not a candidate or cache failure.

Decision:

1. Do not create another treatment/control version.
2. Cancel the queued v3 pair before any future accelerator request so it does
   not consume the account's two batch-session slots.
3. Do not use repeated batch-kernel pushes as a queue repair mechanism.
4. Continue useful development locally; reserve any future online attempt for a
   single explicitly authorized check.

No competition scoring submission was made.

After the user explicitly requested a further retry, the unchanged pair was
pushed once more at approximately `2026-10-26T08:16:55Z`:

- treatment:
  `intoxicatinglips/arc3-agi-boys-cache-safe-clean` version 4;
- control:
  `intoxicatinglips/arc3-agi-boys-public-control-clean` version 4;
- both pushes were accepted;
- no scoring submission was made.

The v4 pair is subject to one status check after a five-minute no-polling
window. No further version is to be created automatically.

First v4 check at `2026-10-26T08:22:22Z`:

- treatment v4: `CANCEL_ACKNOWLEDGED`;
- control v4: `CANCEL_ACKNOWLEDGED`;
- GPU quota used: `33,350.729s`;
- GPU quota reserved: `0s`.

## Attachment-cache audit (2026-10-26 08:22 UTC)

The user suggested a stale cache might be responsible. The evidence supports
separating two cache classes:

1. Local and in-container caches are not causal. There is no
   `/root/.cache/kagglehub`; `/root/.kaggle` is only a 4 KiB credential
   directory. The queued sessions have no logs and therefore never started a
   notebook container, so notebook source, `/tmp`, `/home`, `/kaggle/working`,
   and `site-packages` caches cannot produce the pre-start queue state.
2. Server-side asset staging/cache remains possible. The candidate attaches
   two datasets and two models, while the no-attachment diagnostic can start.
   Kaggle exposes no user-facing API for clearing those server caches.

Remote accessibility checks at `08:22 UTC`:

- `dfranzen/pennyroyal-v253`: file listing succeeds;
- `dfranzen/taaf-kaggle-source-bundle-copy`: file listing succeeds;
- `dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1`:
  model instance and version 1 file listing succeed;
- `dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1`:
  model instance and version 1 file listing succeed.

This rules out missing source references, but not an unhealthy server-side
staging cache. Fresh clean identities proved that notebook-level identity does
not clear the problem. A proper attachment diagnosis would require an
explicitly authorized asset-mount probe that references the same datasets and
models but performs no inference; it should not be inferred from another
candidate retry.

The authorized probe later completed on T4 and mounted every candidate asset:

- Pennyroyal runtime: 211 files, 6,701,704,375 bytes;
- TAAF source bundle: 73 files, 1,518,896 bytes;
- target model: 50 files, 181,240,184,163 bytes;
- drafter model: 12 files, 4,160,111,067 bytes.

The probe started at `08:23:44Z`, completed at `08:23:45Z`, and consumed
`7.004s` of GPU quota. This rules out the candidate's exact server-side
dataset/model attachment graph as the source of the RTX queue. The remaining
failure class is RTX PRO 6000 worker admission. See
`research/ARC3_ASSET_MOUNT_PROBE_20261026.md`.
