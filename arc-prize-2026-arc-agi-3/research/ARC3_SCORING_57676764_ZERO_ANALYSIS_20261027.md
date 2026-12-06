# ARC3 Submission 57676764 Zero-Score Analysis

Recorded: `2026-10-27T16:24:04Z`

## Confirmed result

- submission ref: `57676764`
- kernel: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`
- version: `13`
- status: `SubmissionStatus.COMPLETE`
- public score: `0.00`
- error_description: empty
- scoring logs: not exposed by the Kaggle API for this code competition

The terminal status is COMPLETE, so this is not an API upload failure or an
unfinished submission.

## Most likely failure class

The score is a systemic zero rather than a weak policy result. The current
candidate's competition branch lacks several start-time protections that the
recent public Stack S16 documents as necessary to avoid blanket `0.00`:

1. gateway readiness is awaited for only 600 seconds;
2. the competition game list is fetched only once;
3. each game's start RESET is not retried;
4. there is no startup keep-alive while the model server is still loading.

The public S16 notes reproduce the first failure mode against TAAF's local
gateway: one failed start RESET closes the shared scorecard and can crash all
110 games, producing exactly `0.00`.

The same public notes report slow-storage waves where:

- model startup took 39-47 minutes;
- one 185GB precache took 70 minutes;
- a run with no game action for about 15 minutes can terminate with the score
  accumulated so far.

## Local dev boundary

v13 dev passed because:

- the dev-only server-ready gate waited for the model before games started;
- public bundled environments were used instead of the live gateway;
- only 10 games were opened;
- local dev does not exercise the shared live scorecard.

Therefore the successful dev run could not validate the scoring startup path.

## Decision

- record `0.00` as the authoritative hidden result;
- do not resubmit v13;
- add competition-only startup hardening before any future scoring:
  - 3600-second gateway wait;
  - game-list retry;
  - start RESET retry;
  - warmup and keep-alive RESET retries;
  - longer analyzer startup grace;
- do not claim a new score candidate until these changes pass static/runtime
  checks.
