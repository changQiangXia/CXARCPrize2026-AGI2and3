# ARC3 RTX Admission Probe

Created: `2026-10-26T07:20:02Z`

## Purpose

Determine whether the Kaggle account can receive a fresh
`NvidiaRtxPro6000` worker after the cancelled ARC3 batch sessions, without
involving a candidate notebook, competition data, datasets, models, or online
scoring.

## Probe

- Kernel: `intoxicatinglips/rtx-device-diagnostic`
- Version: `3`
- URL:
  <https://www.kaggle.com/code/intoxicatinglips/rtx-device-diagnostic>
- Private: yes
- GPU: `NvidiaRtxPro6000`
- Internet: disabled
- Competition sources: none
- Dataset sources: none
- Kernel sources: none
- Model sources: none
- Notebook SHA-256:
  `e98f3170f10f91f77a1ecad5dca7b42e6bcc4700c15c80bfe4e063edfb57a2ba`

The probe records `nvidia-smi`, the Torch CUDA state, GPU name and memory, and
one synchronized 512x512 GPU matrix multiplication. It writes
`/kaggle/working/rtx_diagnostic.json` and exits.

## Historical control

Version 2 of the same private kernel previously reached `COMPLETE`. Its log
shows:

- allocation and notebook startup completed;
- GPU observed as
  `NVIDIA RTX PRO 6000 Blackwell Server Edition, 97887 MiB`;
- Torch CUDA available with one device;
- notebook execution and conversion finished in about 16 seconds.

## Push and quota state

- version 3 push accepted once at approximately `2026-10-26T07:19:40Z`;
- GPU quota used: `33,293.721s`;
- GPU quota reserved immediately before the push: `0s`;
- weekly quota allowance: `108,000s`;
- weekly reset: `2026-10-31T00:00:00Z`.

## Result

The single post-push status check returned `COMPLETE`. The probe started at
`2026-10-26T07:19:51Z` and its notebook work completed at
`2026-10-26T07:20:00Z`.

The runtime did **not** match the requested accelerator:

- remote kernel metadata still reports
  `machine_shape="NvidiaRtxPro6000"`;
- the actual allocation was `2 x Tesla T4`, each with `15,360 MiB`;
- Torch saw two CUDA devices;
- the synchronized 512x512 matrix multiplication passed with checksum
  `268435456.0`;
- GPU quota increased by `28.955s` and returned to `reserved=0`.

This proves that Kaggle's worker admission path is functioning for the account
and that the probe did not become trapped in a generic queue. It also exposes a
silent accelerator substitution: the API metadata retained the requested RTX
PRO 6000 value while the worker ran on two T4s.

The historical v2 control provides a direct mismatch under the same empty
attachment configuration:

- remote v2 metadata: `machine_shape="NvidiaRtxPro6000"`, no competition,
  dataset, kernel, or model sources;
- v2 runtime: one RTX PRO 6000 with 97,887 MiB;
- remote v3 metadata: the same `machine_shape` and empty attachments;
- v3 runtime: two T4s with 15,360 MiB each.

Competition scope and attachment weight therefore do not explain the
substitution. Kaggle honored the RTX request for v2 and silently fell back for
v3. The exact server-side priority/fallback rule is not exposed by the API.

No second push was made under the current one-probe approval. No competition
scoring submission was made.

## Repeat probe

After the result above, the user explicitly requested another push. Version 4
was submitted from the unchanged v3 source at approximately
`2026-10-26T07:40:30Z`. It has the same RTX PRO 6000 request and no competition,
dataset, kernel, or model attachments.

The single post-window status check returned `COMPLETE`. Version 4 started at
`2026-10-26T07:40:44Z` and completed its notebook work at
`2026-10-26T07:40:52Z`. It was again allocated to `2 x Tesla T4`, not RTX PRO
6000. The synchronized matrix multiplication passed with checksum
`268435456.0`. GPU quota increased by `28.053s` and returned to `reserved=0`.

The repeated substitution on v3 and v4 makes a transient one-off fallback
unlikely. The request currently maps consistently to T4 for this lightweight
probe, despite remote metadata retaining `machine_shape="NvidiaRtxPro6000"`.
