# Viewer backlog retest · 27 November 2026

Candidate `local-d2f44f28-patch-d1b7b3cd9ea2` is the local viewer 1.0.4 build at `d2f44f28` with the remediation patch applied. Run `20261127T191448Z-8a0b128f` passed all 32 attempts. The evidence verifier checked the artifact digests. The TypeScript production build and all 176 unit tests passed.

| Browser | Viewport | Passed | UAT-001 starter | UAT-002 camera frames |
| --- | --- | ---: | --- | --- |
| Chromium 159.0.8154.6 | 1440×900 | 8/8 | [Untouched file](2026-11-27-remediation/chromium-1440x900/untouched-default.png) | [Initial](2026-11-27-remediation/chromium-1440x900/initial-car.png) · [Reset](2026-11-27-remediation/chromium-1440x900/reset-car.png) |
| Chromium 159.0.8154.6 | 768×900 | 8/8 | [Untouched file](2026-11-27-remediation/chromium-768x900/untouched-default.png) | [Initial](2026-11-27-remediation/chromium-768x900/initial-car.png) · [Reset](2026-11-27-remediation/chromium-768x900/reset-car.png) |
| Firefox 159.0 | 1440×900 | 8/8 | [Untouched file](2026-11-27-remediation/firefox-1440x900/untouched-default.png) | [Initial](2026-11-27-remediation/firefox-1440x900/initial-car.png) · [Reset](2026-11-27-remediation/firefox-1440x900/reset-car.png) |
| Firefox 159.0 | 768×900 | 8/8 | [Untouched file](2026-11-27-remediation/firefox-768x900/untouched-default.png) | [Initial](2026-11-27-remediation/firefox-768x900/initial-car.png) · [Reset](2026-11-27-remediation/firefox-768x900/reset-car.png) |

**UAT-001 · Closed.** In every configuration the untouched filename was clean and CAR.ldr opened directly. Typing a second part still triggered the save prompt and Cancel retained both pieces. Rotating a brick also marked the file as edited. The relevant attempts are `startup`, `dirty-switch` and `transform` in each matrix cell.

**UAT-002 · Closed.** In each `camera-reset` attempt, selecting a brick and choosing Top changed the view. Reset returned the entire car to its initial framing while retaining the selection. Codex reviewed the initial, Top and Reset captures at both widths in both browsers.

Full local evidence is under `UAT/runs/20261127T191448Z-8a0b128f/BROWSER-WIDTHx900/CASE/`. The original failures are preserved in the [baseline report](2026-11-27.md). [Findings backlog](../backlog.md)
