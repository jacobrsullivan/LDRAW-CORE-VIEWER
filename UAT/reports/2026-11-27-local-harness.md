# Local UAT harness verification

**The candidate did not qualify for release.** This report covers candidate `local-d2f44f28-c701afde8c5c` on macOS-26.7.2-arm64-arm-64bit with Node v24.18.0. Production assets from the contributing automated profiles have SHA-256 `6018fd1e7b3717a0521f467f12dbf5e99bf0f38c09d360f399658c661eeb1cea`. The checkout includes the earlier startup and camera remediations.

The catalogue defines 102 variants. The candidate profile assigns 72 automated and 14 guided variants to both widths in both browsers. Each run below carries its exact verifier, fixtures and harness source hashes. The reports include the action, target, attempt ID and related finding for each cell.

| Profile | Required | Execution pass | Fail | Blocked | Not run | Visual passes awaiting review | Run and cell evidence |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| pr | 11 | 9 | 2 | 0 | 0 | 3 | [20261127T202808Z-803d692d](../runs/20261127T202808Z-803d692d/verification.md) |
| candidate | 344 | 172 | 116 | 0 | 56 | 39 | [20261127T201847Z-1f0f3d73](../runs/20261127T201847Z-1f0f3d73/verification.md) |
| commissioning | 124 | 14 | 110 | 0 | 0 | 0 | [20261127T201846Z-c59d4abd](../runs/20261127T201846Z-c59d4abd/verification.md) |
| installed | 7 | 3 | 1 | 1 | 2 | 1 | [20261127T202016Z-a7b0b0a0](../runs/20261127T202016Z-a7b0b0a0/verification.md) |
| performance | 9 | 1 | 8 | 0 | 0 | 0 | [20261127T201806Z-c08d870c](../runs/20261127T201806Z-c08d870c/verification.md) |
| guided | 5 | 0 | 0 | 0 | 5 | 0 | [20261127T201214Z-50b8c08c](../runs/20261127T201214Z-50b8c08c/verification.md) |
| deployed | 1 | 0 | 0 | 1 | 0 | 0 | [20261127T202415Z-cbf11cf4](../runs/20261127T202415Z-cbf11cf4/verification.md) |

Pending visual reviews are included in the execution-pass column. Some attempts failed at a load, selection or timing prerequisite before reaching a file comparison. A failed cell counts one unsuccessful obligation, irrespective of how many checks it contains. Raw evidence bundles are local and Git-ignored. [Aggregated release record](../runs/20261127T201847Z-1f0f3d73/release.json) · [Retained finding evidence](2026-11-27-local-harness-evidence.json)

## Engineering controls

- The TypeScript production build and all 17 Python harness tests passed. In the final concurrent PR preflight all 176 Vitest assertions passed, but the process exited 1 after three uncaught exceptions in TransformClickCoordination.test.ts. An isolated npm test rerun passed all 176 with exit 0. The preflight retains its original failure. The harness tests exercised ordered STEP and comment preservation, wrong transforms and equal-count inputs, clipped frames and missing colour regions, unexpected prompts, damaged files, stale observations, subset rejection and interrupted retries.
- A copy of the full PR bundle in a clean directory gave the same strict verdict and byte-identical JSON as the original using the independently retained catalogue. The historical 32-attempt bundle also passed its original integrity checks.
- The original dirty-switch attempt raised the intermittent UAT-010 browser exception. A retry appended to the same PR ledger passed. Both attempt records and the original preflight result are retained.
- The clean installed tarball opened both shipped scenes and saved and reopened an edited scene through its CLI. Installed Chrome also completed the smoke journey. The Vite/production parity check compared corresponding saved bytes on the two servers. The occupied-port case exposed an incorrect success banner.
- The Firefox retest confirmed deferred multiline typing, native multiline paste, space-containing filenames and the failed modal save/retry path. The real clipboard gesture was exercised at two debounce boundaries. [Paste and overlap retest](../runs/20261127T201807Z-f64c523d/summary.json) · [Naming and modal retest](../runs/20261127T201407Z-127805ab/summary.json)

## Save during scene transitions

Each repetition starts on the starter and selects a previously saved copy of the car. The following counts are reconstructed from the actual destination bytes. A correct piece count can still fail ordered content or fresh discovery. The held-response conditions deliberately delay the read, so their frequency does not estimate ordinary use.

| Save trigger | Extension | Attempts | One starter piece | 64 car parts | Other part count | No served artifact |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| picker | .ldr | 20 | 13 | 6 | 0 | 1 |
| picker | .dat | 20 | 20 | 0 | 0 | 0 |
| count | .ldr | 20 | 11 | 6 | 0 | 3 |
| count | .dat | 20 | 15 | 5 | 0 | 0 |
| settled | .ldr | 2 | 0 | 2 | 0 | 0 |
| settled | .dat | 2 | 0 | 2 | 0 | 0 |
| barrier | .ldr | 20 | 20 | 0 | 0 | 0 |
| barrier | .dat | 20 | 20 | 0 | 0 | 0 |

All 40 held-response attempts wrote one starter piece. All four settled controls wrote 64 car parts. Both settled .dat copies still failed discovery. UAT-003, UAT-004 and UAT-005 remain open. The additional engineering findings cover empty source being replaced by the starter, a superseded load winning, a lost dirty marker, the CLI port diagnostic, an uncaught reconciliation exception and failure to remove a brick from a multi-selection. The backlog records the actual documents and closure criteria. [Findings backlog](../backlog.md)

## Scope of the verdict

Performance samples include three attempts per size with a fresh context. The report includes counts, medians and nearest-rank p95 for completed milestones, including partial measurements from failed runs. Host caches and concurrent engineering work affect these observations. A repeatable idle-machine baseline and approved budgets are still needed for a performance claim.

The deployment recorded a missing writable origin. Edge was unavailable on this host. Safari, clean default library provisioning, screen-reader and touch use, guided interactions and independent visual review retain their explicit obligations. A second person has yet to sign off on the copied evidence. [Local run and review instructions](../README.md)

## Final focused retest

A focused run exercised stabilized brick hit targets, the held-save boundary and failed-write recovery in four configurations. Two consecutive Shift-clicks on the blue brick left both bricks selected in all four cells. UAT-011 includes the actual coordinates and observed counts. [Focused ledger](../runs/20261127T202808Z-e1e9b7cd/summary.json)
