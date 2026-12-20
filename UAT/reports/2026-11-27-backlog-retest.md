# Local viewer backlog retest

Candidate `local-d2f44f28-fe2afcc36830` closes UAT-003 through UAT-012 and retains the fixes for UAT-001 and UAT-002. The automated tests used disposable scenes and the packed or production viewer. Chromium and Firefox ran at 1440×900 and 768×900 in the candidate matrix. [Findings and closure criteria](../backlog.md) · [Per-finding attempt IDs and hashes](2026-11-27-backlog-retest.json)

Served assets SHA-256: `57d5fa581cb7650056309577f9d04a076381f269ab1ca1c89ccbce3ed45c5555`. The pull-request preflight passed 187 product tests, 17 harness tests and the TypeScript production build. Each local bundle retains the plan, fixtures, harness snapshot, build identity and attempt manifests.

| Local run | Executed and passed | Failed | Blocked | Operator-led, unexecuted | Visual reviews pending |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Pull-request checks](../runs/20261127T213105Z-a6e36786/verification.md) | 11 | 0 | 0 | 0 | 3 |
| [Candidate matrix](../runs/20261127T211811Z-07906f4c/verification.md) | 288 | 0 | 0 | 56 | 76 |
| [Transition commissioning](../runs/20261127T213057Z-6b635b49/verification.md) | 124 | 0 | 0 | 0 | 0 |
| [Installed package and Chrome (selected)](../runs/20261127T211812Z-fa11c612/verification.md) | 4 | 0 | 0 | 0 | 1 |
| [Performance journeys](../runs/20261127T213720Z-f8a9fc9e/verification.md) | 9 | 0 | 0 | 0 | 0 |
| [Settled transform and discard evidence](../runs/20261127T212117Z-5ceb96a7/verification.md) | 8 | 0 | 0 | 0 | 0 |

Execution and review are recorded separately. A visual attempt counts as executed when its automated assertions pass. The final column counts attempts still awaiting a judgment on the images. The installed run covers the existing-library tarball, occupied and available ports, Vite/production parity and installed Chrome.

## What the local evidence establishes

| Findings | What was verified |
| --- | --- |
| UAT-001, UAT-002 | Reviewers inspected the startup and initial, Top and Reset car frames. Untouched starts were clean. Selection survived Reset, and the complete car remained inside the frame. Real edits set the dirty indicator and the dirty-switch control prompted. |
| UAT-003, UAT-004, UAT-006 | Fresh sessions reopened untouched and edited cars with all 63 steps in order. The text-edited car had 65 parts. Cleared documents reopened with zero bytes. Accepted .ldr and .dat names were discoverable, including uppercase forms and names with spaces. |
| UAT-005 | All 124 commissioning attempts returned the intended 64-part car with 63 steps. The tests exercised first availability, the first count change, a delayed read and a settled control. Each saved file was compared after reopening. |
| UAT-007, UAT-008 | Reversed read responses preserved the latest file identity and content. A held read guarded viewport edits. Two byte-identical files had independent Undo histories. The two-piece and three-piece stages of a delayed write both survived fresh-session reopening. |
| UAT-009 | The packed CLI exited 1 on an occupied port with an actionable message. The same binary then started on an available port and served a file saved and reopened through the UI. |
| UAT-010, UAT-011 | Three repeated Cancel/Discard cycles per configuration finished with zero uncaught browser errors. Shift-clicking blue a second time removed it and left only the red source line highlighted. |
| UAT-012 | A 503 on the first starter read left Save disabled and produced zero write requests. Retry recovered the original 77 bytes. A deliberate edit survived Save and fresh-context reopening. |

## Retest history

An earlier commissioning run passed 119 of 124 trials. Five timed out while waiting for Save responses. The linked trace shows HTTP 200 after the test timer expired. Two intermediate harness runs also exposed filename input starting before the modal displayed its suggested name. The final harness waits for the suggestion, replaces and verifies it, then starts the response timer at confirmation. Ten targeted trials passed before the full 124-attempt rerun. [Original trace and network log](../runs/20261127T211812Z-3429a98b/attempts/31d51e52beed45babb38514a5d9eaf62/network.json)

Immediate screenshots could capture a stale transform readout or a blue brick disappearing after discard. In a Firefox narrow-window probe the readout caught up by 204 ms and the discarded brick disappeared by 328 ms. The eight supplemental captures wait for the actual readout and repainted starter. They use the same served assets as the full matrix. The frame archive below contains original PNGs from the full candidate.

## Retained camera frames

| Browser and viewport | Initial | Top | Reset |
| --- | --- | --- | --- |
| chromium-1440x900 | [Initial](2026-11-27-backlog-retest/chromium-1440x900/initial-car.png) | [Top](2026-11-27-backlog-retest/chromium-1440x900/top-car.png) | [Reset](2026-11-27-backlog-retest/chromium-1440x900/reset-car.png) |
| chromium-768x900 | [Initial](2026-11-27-backlog-retest/chromium-768x900/initial-car.png) | [Top](2026-11-27-backlog-retest/chromium-768x900/top-car.png) | [Reset](2026-11-27-backlog-retest/chromium-768x900/reset-car.png) |
| firefox-1440x900 | [Initial](2026-11-27-backlog-retest/firefox-1440x900/initial-car.png) | [Top](2026-11-27-backlog-retest/firefox-1440x900/top-car.png) | [Reset](2026-11-27-backlog-retest/firefox-1440x900/reset-car.png) |
| firefox-768x900 | [Initial](2026-11-27-backlog-retest/firefox-768x900/initial-car.png) | [Top](2026-11-27-backlog-retest/firefox-768x900/top-car.png) | [Reset](2026-11-27-backlog-retest/firefox-768x900/reset-car.png) |

The performance profile exercises editing, saving, reopening and three repeated switch/rotate cycles on each model size. It records timings on this machine. No response-time target has been approved. An exploratory 256-piece run during the parallel matrix timed out, and the performance row uses the subsequent serial profile. [Contended attempt](../runs/20261127T211903Z-8ee3219b/attempts/564a4dcba81d414086835fbe921b1f7c/result.json)

## Scope

These results support local backlog closure. A release decision also requires the remaining operator exercises, supported-device and installation checks, deployed-origin evidence and independent release review. A clean copy of the complete candidate bundle produced the same offline verification rows and counts. Automated visual observations on the backlog were recorded by AI reviewers. The local runs are Git-ignored. The adjacent JSON keeps identifiers and digests for the original evidence bundles.
