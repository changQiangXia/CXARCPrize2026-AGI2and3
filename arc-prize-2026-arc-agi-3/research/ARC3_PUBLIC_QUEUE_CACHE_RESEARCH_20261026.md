# ARC3 Public Queue and Cache Research

Recorded: `2026-10-26T08:34:06Z`

Updated: `2026-10-26T09:15:00Z`

## Scope

Public ARC-AGI-3 discussions were searched for:

- long `QUEUED` notebook sessions;
- RTX PRO 6000 allocation problems;
- stuck submission reruns;
- dataset, model, mount, and cache incidents;
- participant or organizer workarounds.

The local discussion cache contained 138 ARC-AGI-3 topics. The latest 100 were
refreshed with comments before this review. A final read-only pass added the
latest queue report available in the cache. No kernel was pushed and no scoring
slot was used.

## Direct notebook/RTX queue reports

### Latest one-hour RTX queue report

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752753>

On 2026-10-26 at 07:02 UTC, `mayakaripel` reported that
`ARC-AGI-3 - Franzen V19 memory-off comparison` Version #4 had been stuck in
`Queued` for approximately one hour on RTX PRO 6000. The participant also saw
repeated WebSocket errors for Kaggle's Jupyter event-subscription endpoint.
The topic had no replies when the cache was refreshed.

This is the closest public match by time and symptom. Because the session had
no worker and no container log, the WebSocket errors do not establish causality;
they may be a downstream symptom of the unavailable session.

### Long Queue for RTX Pro 6000

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/742148>

- Reports ranged from several hours to 12 hours.
- Commenters specifically said they could not test notebook versions while
  queued.
- A Kaggle organizer confirmed a capacity problem, then later wrote that
  capacity had been restored and the queue had fully cleared.
- The thread later received another "still Queued" report on 2026-10-04.

### Anyone experiencing long queue time?

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/740262>

- The user reported queue position 4 but no allocation after one hour.

### Return of the long queue

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/745951>

- Multiple reports of 6, 9, 15, and 17 hours in queue during early October.
- Another participant summarized the queue as recurring rather than resolved.

### ARC-AGI-2 cross-check

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-2/discussion/743927>

- A separate ARC-AGI-2 thread reported notebooks being queued for several
  hours for two consecutive days.
- This confirms queue pressure was not unique to one team.

### Most recent RTX-specific reports

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752485>

- On 2026-10-25, a participant reported a draft RTX PRO 6000 session stuck at
  "adding data".
- It occurred with any attachment, including a 1 KiB dataset.
- With no inputs attached, the session started immediately.
- The attachment began moving slowly, then the user received a generic
  "Oops something went wrong" error.

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752623>

- On 2026-10-25, another participant reported that all errors appeared only with
  RTX PRO 6000; CPU and T4 were fine.

These are the closest public matches to our current evidence: T4 works, while
RTX PRO 6000 fails or waits.

## Official acknowledgement of cache instability

### Dataset cache instability

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/751598>

A Kaggle organizer confirmed on 2026-10-23:

- the dataset cache had been unstable in some regions;
- it caused slow model/dataset reads and startup timeouts;
- fixes had been deployed;
- affected reports were still arriving on October 23;
- storing weights in Kaggle Models instead of Datasets might improve caching.

The same acknowledgement appears in:

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/751756>

### Poisoned and regional cache entries

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752147>

On 2026-10-24, a Kaggle organizer stated:

- leftover poisoned cache entries were found in one region;
- those entries were cleared;
- a cache defragmentation job was started;
- later that day, a different region had a new cache issue.

The thread contains repeated errors of the form:

```text
mount data: ERRORED_MOUNTING_DATASET
retry budget exhausted (30 attempts)
dataset loading failed
```

Some participants reported the error before any model loading began.

### Persistent slow model reads after the fix

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752253>

On 2026-10-24, a participant reported that two identical runs took over an hour
just to read model files, despite model weights already being stored in Kaggle
Models.

The participant's mitigations were:

- keep at least one cheap game action active while the server starts;
- extend server and analyzer startup deadlines;
- restart a dead server during loading;
- verify in an interactive log that the server is ready and actions are moving
  before submitting.

These mitigations address in-container slow loading, not a pre-worker `QUEUED`
candidate.

## Submission/scoring queue reports

These are related but distinct from notebook worker admission.

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/748173>

- Multiple teams reported scoring reruns stuck for days.
- Teams with one pending submission could not submit again.
- A Kaggle organizer later explicitly "unstuck" at least two affected runs.

<https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-2/discussion/747515>

- A Kaggle organizer said high L4 submission volume caused long queue waits.
- Runs waiting more than 15 hours were incorrectly marked "Kaggle Error".
- Queue timeout was extended and recovery/rescoring was performed.
- This supports organizer-side queue repair as a real failure mode, but it is
  not direct evidence for RTX notebook `QUEUED` sessions.

## What participants reported as workarounds

| Workaround | Public evidence | Reliability |
|---|---|---|
| Cancel and rerun one kernel | Reported once in the RTX queue thread | Mixed; other users remained queued |
| Wait for capacity restoration | Organizer later reported queue fully cleared | Worked after organizer intervention |
| Wait for organizer to unstick scoring rerun | Organizer confirmed specific fixes | Submission queue only |
| Use CPU/T4 for checks | Multiple reports that CPU/T4 worked when RTX failed | Works for environment checks, not the 96GB model |
| Use Colab/cloud serving | One participant tried Colab | Participant called it unstable |
| Assert the real GPU first | Public fail-fast guide | Detects substitution but does not fix queue |
| Keep a game active during model load | Public cache-incident report | Helps startup inactivity, not `QUEUED` |
| Store model weights in Kaggle Models | Organizer suggestion | Already used by our candidate |

No public report found a supported client-side command that clears Kaggle's
server cache. No report found that repeated fresh notebook identities reliably
fix RTX worker admission.

## Mapping to our evidence

Our observations:

- exact candidate datasets and models mounted immediately on T4;
- RTX request ended up on T4 in two lightweight probes;
- RTX candidate sessions stayed `QUEUED` with no container logs;
- old versions were terminal and `GPU time reserved` stayed zero;
- public users report RTX-only failures while T4/CPU continue to work.

Best-supported interpretation:

1. There are two separate known Kaggle failure classes.
2. Recent server-side cache instability definitely occurred and was
   organizer-acknowledged.
3. Our exact candidate attachment graph works in at least one T4 allocation,
   so a universally poisoned cache is not proven.
4. Our pre-start RTX sessions still match the broader RTX worker-admission and
   regional capacity problem.

The local discussion cache was last refreshed before this addendum at
`2026-10-26T07:20:26Z`; the latest indexed topic was the 07:02 UTC report. This
timing boundary should not be mistaken for a live Kaggle status check.

## Practical conclusion

- Do not repeatedly push new versions as a cache-clearing strategy.
- Cancel or abandon stuck RTX sessions so they do not occupy the account's
  batch-session allowance.
- Retry only after a meaningful delay or after an organizer reports capacity
  restored.
- Keep using local compute for candidate development.
- If an online check must be done, use one arm, require early GPU identity and
  mount assertions, and preserve outputs before any long model load.
