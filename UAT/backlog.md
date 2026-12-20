# Viewer UAT findings backlog

Assign each new finding the next unused `UAT-NNN` ID. Put that ID in the run’s review note and link the finding from the baseline report. When another attempt reproduces the problem, append its run ID, scenario, browser, viewport, outcome and evidence to the existing entry. Keep the original observations and screenshots.

Mark a finding **Ready for retest** when a candidate build contains a fix. Mark it **Closed** after a reviewer records the candidate build, passing attempt IDs and evidence against the entry’s closure criteria.

## UAT-001 · Untouched starter is marked as edited

**Closed** · Found 27 November 2026 · Scenario `startup` · Local viewer 1.0.4 at `d2f44f28` · Chromium and Firefox, 1440×900 and 768×900.

**Reproduce.** Open a fresh browser session. Wait for the red brick and its source to appear, read the filename, then choose CAR.ldr without editing the starter.

**Expected.** The starter opens cleanly and the viewer switches directly to the car.

**Observed and impact.** The filename reads `Current file: default.ldr *`. Choosing another scene asks whether to save. A user must decide what to do with changes they never made.

**Evidence.** All four `startup` attempts in matrix run `20261127T190302Z-cfc2a9b3` failed the clean-filename check. Each attempt is recorded under its browser and viewport in the run summary. [Baseline report](reports/2026-11-27.md#findings) · [Untouched starter screenshot](reports/2026-11-27-untouched-default.png)

**Close when** the starter opens without an asterisk and switching scenes produces no save prompt in both browsers at both widths. Repeat `dirty-switch` as a control and confirm that making a real edit still prompts and that Cancel retains the edit.

**27 November closure.** Codex verified candidate `local-d2f44f28-patch-d1b7b3cd9ea2` in run `20261127T191448Z-8a0b128f`. The `startup`, `dirty-switch` and `transform` attempts passed in all four configurations. Untouched opens stayed clean and real text and 3D edits still set the dirty flag. [Retest evidence](reports/2026-11-27-remediation.md)

**Integrated local retest.** The initial red brick was clean in all four configurations. Switching the untouched starter opened the car directly. Three dirty Cancel/Discard cycles and a real rotation exercised the edit guards. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-002 · Reset leaves the car clipped

**Closed** · Found 27 November 2026 · Guided camera and layout check · Local viewer 1.0.4 at `d2f44f28` · Chromium and Firefox, 1440×900 and 768×900.

**Reproduce.** Open CAR.ldr and capture the whole car in its initial view. Select a visible brick, choose Top, then Reset. Compare the settled perspective with the initial frame.

**Expected.** Reset brings the whole vehicle back into view.

**Observed and impact.** Reset returns to perspective with part of the car outside the viewport. The user has to reframe it to see the whole model again.

**Evidence.** Guided run `camera-reset-20261127T190326Z` captured `first.png`, `top.png` and `reset.png` in each of the four browser and width directories. [Guided scenario](SCENARIOS.md#guided-camera-and-layout-check) · [Baseline report](reports/2026-11-27.md#findings) · [Settled Reset screenshot](reports/2026-11-27-reset-car.png)

**Close when** a reviewer repeats the selection, Top and Reset sequence in both browsers at both widths and confirms the entire car is visible immediately after the camera settles, without further zoom or orbit. Retain the initial and reset frames for each retest.

**27 November closure.** Codex reviewed the four `camera-reset` attempts in run `20261127T191448Z-8a0b128f` on candidate `local-d2f44f28-patch-d1b7b3cd9ea2`. Each Reset restored a whole-car perspective with the brick still selected. [Initial and reset frames for all four attempts](reports/2026-11-27-remediation.md)

**Integrated local retest.** The reviewer compared the settled initial car, Top view and Reset perspective in each configuration. The whole car fitted in the Reset frame with its selection retained. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-003 · Save As drops the car’s building steps

**Closed** · Found 27 November 2026 · Save As round trip · Chromium 159.0.8154.6, 1440×900 · Candidate `local-d2f44f28-patch-d1b7b3cd9ea2`, run `coverage-audit-20261127T191902Z-6fc292`.

Open the bundled CAR.ldr, wait for the car and source to load, then use Save As to make an .ldr copy without editing. Both files contain 64 part records. The original has 63 `0 STEP` records and the saved copy has zero. The visible car can look correct while its building sequence is lost. [Original file](reports/2026-11-27-coverage/original.ldr) · [Saved copy](reports/2026-11-27-coverage/audit-car.ldr)

**Close when** saving an untouched copy preserves all 63 steps in their original order relative to the parts, and changing one brick also preserves unrelated steps and comments after saving and reopening.

**27 November harness retest.** The local v2 fidelity-copy retest failed again. The original contains 64 placements and 63 STEP lines. The served copy retains 64 placements and zero STEP lines. Run `20261127T201407Z-47ca3b29`, attempt `44b00ea8279046e0b2ac8ff9d0d4d032`. [Retest evidence](reports/2026-11-27-local-harness-evidence.json)

**Integrated local retest.** The untouched and rotated copies each reopened with 64 parts and all 63 STEP records. The text-edited copy reopened with 65 parts and 63 steps. The ordered comparison also checked intervening comments and unaffected placements. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-004 · A saved .dat file is absent from the scene picker

**Closed** · Found 27 November 2026 · Save As and fresh-session reopen · Chromium 159.0.8154.6, 1440×900 · Same candidate and run as UAT-003.

Save the settled CAR.ldr as `settled-car.dat`, then open the viewer in a fresh browser context. The server accepted the save and returned all 64 part records when the file was read directly. The picker listed only CAR.ldr and default.ldr. Users cannot reopen the saved file from the viewer. [Fresh-context control](reports/2026-11-27-coverage/dat-control.json) · [Saved file](reports/2026-11-27-coverage/settled-car.dat)

**Close when** every filename extension accepted by Save As produces a document the user can select and reopen with the original parts.

**27 November harness retest.** The explicit .dat save succeeded and its bytes were served, but its exact filename was absent from the new Chromium picker. Run `20261127T201407Z-47ca3b29`, attempt `2a2d8c08227c4a9f8bcca1216b5c970b`. [Retest evidence](reports/2026-11-27-local-harness-evidence.json)

**Integrated local retest.** Basename, explicit extension, uppercase extension and space-containing names appeared in the fresh picker and reopened with their saved content in all four configurations. Vite and the packaged server also round-tripped all case permutations of .ldr and .dat. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-005 · Immediate Save As after switching scenes wrote the starter brick

**Closed** · Observed once, 27 November 2026 · Scene switch followed by Save As · Chromium 159.0.8154.6, 1440×900 · Same candidate and run as UAT-003.

Reload the starter, select the previously saved 64-piece `audit-car.ldr`, wait for the piece counter to show 64, and immediately Save As `audit-car.dat`. The server returned success, but the saved file contained the starter’s one red brick. In a separate fresh run that waited for the bundled car’s source and network activity to settle, saving as .dat retained all 64 parts. The cause and reproduction frequency remain unverified. [Run observations](reports/2026-11-27-coverage/audit.json) · [One-brick output](reports/2026-11-27-coverage/audit-car.dat) · [Settled control](reports/2026-11-27-coverage/dat-control.json)

**Close when** repeated saves during scene transitions either wait for the new document to be ready or write its correct source. Verify the actual returned bytes for both .ldr and .dat copies, including the first moment Save As becomes available.

**27 November harness retest.** A held scene read reproduced the wrong-document write in Firefox at 1440×900. Save As was enabled. The served .ldr contained the starter’s one red brick in place of the selected 64-piece car. Run `20261127T201407Z-127805ab`, attempt `8bf1611ea8bb4c7c81ba6d8e98975b5a`. [Retest evidence](reports/2026-11-27-local-harness-evidence.json)

**Integrated local retest.** All 124 commissioning writes and fresh reopens passed across both engines and extensions. Held reads disabled Save As until the intended source was ready. Every served copy contained 64 parts and all 63 steps. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T213057Z-6b635b49`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-006 · Saving a cleared editor restores the starter brick

**Closed** · 27 November 2026 · Candidate `local-d2f44f28-c701afde8c5c` · `candidate/editor-empty-immediate/viewer/chromium-1440x900/pointer-keyboard/1` · Browser 159.0.8154.6.

Clear all source in Monaco, then Save As a new .ldr. The intended document is empty. The served file contains the original red 3001.dat. The settled Firefox control reproduced the same result.

**Evidence.** Run `20261127T200338Z-77a2f820`, attempt `83e90f6bc42b43ebbf5418b7dd639bc7`. [Local harness evidence](reports/2026-11-27-local-harness-evidence.json)

**Close when** clearing the document either persists an empty scene that reopens empty or produces a clear validation message and preserves recoverable work.

**Integrated local retest.** Both immediate and settled Save As wrote zero bytes. Each saved file was listed in a fresh browser context and its reopened editor was empty. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-007 · An older scene response can replace the last selected document

**Closed** · 27 November 2026 · Candidate `local-d2f44f28-c701afde8c5c` · `candidate/reverse-load/viewer/chromium-1440x900/pointer-keyboard/1` · Browser 159.0.8154.6.

Hold the first read of equal-a.ldr, open equal-b.ldr, verify the blue 3003 source, release the first read and Save As. The served copy contains the red 3001 from A. Both inputs contain exactly one piece.

**Evidence.** Run `20261127T200338Z-77a2f820`, attempt `cea5e33f52ce41f193ff8846ec10e0ac`. [Local harness evidence](reports/2026-11-27-local-harness-evidence.json)

**Close when** reversing A and B response order keeps the last selected filename, source and saved bytes consistent in both engines.

**Integrated local retest.** Releasing the older request last kept the newer filename, editor and saved copy aligned. An attempted viewport edit while a read was held did not disappear. Two byte-identical files kept separate Undo histories, and same-file Undo/Redo survived Save. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-008 · A completed write clears the dirty indicator for a later edit

**Closed** · 27 November 2026 · Candidate `local-d2f44f28-c701afde8c5c` · `candidate/pending-save-edit/viewer/chromium-1440x900/pointer-keyboard/1` · Browser 159.0.8154.6.

Hold Save on a two-piece disposable document, enter a third piece and then release the write. The first write contains two pieces. The expected dirty marker for the later edit disappears.

**Evidence.** Run `20261127T200338Z-77a2f820`, attempt `b6cb47764cb64bdd92e9c3fc740fb808`. [Local harness evidence](reports/2026-11-27-local-harness-evidence.json)

**Close when** a later edit remains visibly unsaved and a second Save persists it. Reopen both stages and verify the ordered source.

**Integrated local retest.** A held two-piece write left the later third piece visibly dirty. The first fresh session reopened the two-piece file. The second write cleared the dirty marker and a second fresh session reopened all three pieces in order. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-009 · The installed CLI reports startup on an occupied port

**Closed** · 27 November 2026 · Candidate `local-d2f44f28-c701afde8c5c` · `installed/package-errors/installed/chromium-1440x900/pointer-keyboard/1` · Browser 159.0.8154.6.

Hold a listening socket, then start the packed CLI on that port. The CLI printed its server-running banner and exited 0. A launch on an available port and the save/reopen control succeeded.

**Evidence.** Run `20261127T200705Z-50612d5c`, attempt `35c7e634ffa54c199bb49d9be775728c`. [Local harness evidence](reports/2026-11-27-local-harness-evidence.json)

**Close when** a port conflict produces a nonzero exit and actionable diagnostic, then the same installed binary successfully starts and serves a saved document on a free port.

**Integrated local retest.** The same packed CLI exited 1 with the occupied port in its diagnostic, then started on an available port and served a saved document that reopened through the picker. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211812Z-fa11c612`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-010 · Rapid scene reconciliation can raise an uncaught browser exception

**Closed** · 27 November 2026 · Candidate `local-d2f44f28-c701afde8c5c` · `candidate/dirty-switch/viewer/chromium-1440x900/pointer-keyboard/1` · Browser 159.0.8154.6.

During dirty-switch, Chromium reported “r is not a function”. The trace points to the production bundle and its source map identifies the resolvePromise callback in src/three/reconcileScene.ts. Other attempts completed the same journey.

**Evidence.** Run `20261127T200338Z-77a2f820`, attempt `72b926035ba9403ca7da305445967e37`. [Local harness evidence](reports/2026-11-27-local-harness-evidence.json)

**Close when** repeated dirty switches and pending reconciliations finish without an uncaught exception, with the last selected document visible and saveable.

**Integrated local retest.** Three dirty Cancel/Discard cycles per configuration completed with zero uncaught browser errors, and the final scene could be saved and reopened. Interleaved reads also completed without a page error. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-011 · Shift-clicking a selected brick again leaves it selected

**Closed** · 27 November 2026 · Candidate `local-d2f44f28-c701afde8c5c` · Chromium and Firefox, each at 1440×900 and 768×900 · Run `20261127T202808Z-e1e9b7cd`, variant `selection-toggle`.

Open triad.ldr. Click inside the red brick, then Shift-click inside the blue brick twice at the same location. The visible selected counts were 1, 2 and 2 in all four configurations. The expected final count is 1. The attempt recorded the colour, coordinates, modifier and visible status for every click. [Four gesture records](reports/2026-11-27-local-harness-evidence.json)

**Close when** a modifier-click on an already selected brick removes only that brick, the editor highlights the remaining selection, and both widths and engines pass the complete selection journey.

**Integrated local retest.** After the red click and two Shift-clicks on blue, the visible selection count followed 1, 2, 1. The editor then highlighted only the red placement. Both widths and engines completed the remaining selection gestures. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-012 · Save can replace an unread starter with fallback source

**Closed** · 27 November 2026 · Chromium · Local disposable production server · Starter read fault.

**Observed.** Return HTTP 503 for the initial request for default.ldr while leaving the write endpoint available. The viewer labelled its fallback as a clean default.ldr. Ordinary Save returned HTTP 200 and replaced the 77-byte starter on disk with 58 bytes of fallback source. The original SHA-256 was `61ef25bad15fa9228862d4c1487511be177e574b0448d537c0d3fc73c0a670d0`. The saved fallback SHA-256 was `eb0b0a09343c77c462088a53c252c9eddcd1aa231ea14efb27df2bea0b5035b2`.

**Close when** ordinary Save after a failed initial read leaves the original file byte-for-byte intact, the user can recover by loading the real starter, and a subsequent intentional edit can be saved and reopened. Exercise the cold start in Chromium and Firefox at both widths.

**Integrated local retest.** The initial starter read returned HTTP 503. Ordinary Save made zero write requests and left the original bytes intact. Retry loaded those bytes. A later deliberate edit to the starter survived Save and reopening in a fresh browser context. Candidate `local-d2f44f28-fe2afcc36830`, run `20261127T211811Z-07906f4c`. [Reviewer notes and evidence](reports/2026-11-27-backlog-retest.md) · [Exact attempts and fingerprints](reports/2026-11-27-backlog-retest.json)

## UAT-013 · Orbiting a selected model clears its selection

**Closed** · 28 November 2026 · Candidate `local-d2f44f28-fe2afcc36830` · Run `20261128T044243Z-e9575b14`, attempt `95346aba2cf74deda3735080e5cc8a97`.

**Reproduce.** Select a visible part of CAR.ldr. Drag with the primary mouse button between two empty canvas points to orbit the car.

**Observed.** Selected changed from 1 to 0 and Top became disabled in Chromium and Firefox at 1440×900 and 768×900. This interrupts the select, orbit, zoom, Top, Reset journey. [Retained evidence](reports/2026-11-28-full-uat-evidence/orbit.json) · [Full UAT assessment](reports/2026-11-28-full-uat.md)

**Close when** A camera orbit preserves the selected part and leaves Top available. A simple background click must still clear selection. Repeat across both browsers and widths.

**28 November closure.** Codex verified `local-d2f44f28-bcbbd11896bc`. All four configurations retained the selected part through orbit and cleared it on a background click. [Passing attempts and evidence](reports/2026-11-28-backlog-closure.md#uat-013--orbit-and-background-click)

## UAT-014 · Scene switch can pass with the previous scene in its evidence frame

**Closed** · 28 November 2026 · Candidate `local-d2f44f28-fe2afcc36830` · Run `20261128T044243Z-a195d60a`, attempt `614ca3bf1fea48f8bafe365cefd22cfe`.

**Reproduce.** In Firefox, open the car, switch back to default.ldr, and inspect the returned-default screenshot captured by the scenes journey.

**Observed.** Both desktop candidate attempts recorded the car beside the one-piece starter source and counter. The same evidence mismatch appeared at both Firefox widths in the legacy matrix. A settled control shows the correct red starter. [Retained evidence](reports/2026-11-28-full-uat-evidence/firefox-return-captured.png) · [Full UAT assessment](reports/2026-11-28-full-uat.md)

**Close when** The return capture waits for the starter geometry to repaint and checks its identity before reporting success. Exercise both widths and engines, including a controlled slow repaint.

**28 November closure.** Codex verified `local-d2f44f28-bcbbd11896bc`. The returned starter matched the original silhouette in all four configurations, including a controlled 1.8-second delayed repaint. [Passing attempts and evidence](reports/2026-11-28-backlog-closure.md#uat-014--returned-starter-frame)

## UAT-015 · Closing Save As loses keyboard focus

**Closed** · 28 November 2026 · Candidate `local-d2f44f28-fe2afcc36830` · Run `20261128T044243Z-e9575b14`, attempt `c64a20f9ca814870abd5d8abc8287e4d`.

**Reproduce.** Reach Save As with the keyboard. Open it, press Escape, then repeat and submit a new filename with Enter. Inspect keyboard focus at each dismissal.

**Observed.** Chromium returned focus to the page body after both Escape and successful submission at actual 100% and 200% browser zoom. The edited document saved and reopened correctly. [Retained evidence](reports/2026-11-28-full-uat-evidence/keyboard-focus.json) · [Full UAT assessment](reports/2026-11-28-full-uat.md)

**Close when** Both cancellation and successful Save return visible focus to the invoking control. Verify the next Tab and Shift+Tab from that position at 100% and 200% zoom.

**28 November closure.** Codex verified `local-d2f44f28-bcbbd11896bc`. Escape and successful Enter restored visible Save As focus at actual 100% and 200% zoom. Forward and backward Tab reached the adjacent toolbar controls. [Passing attempts and evidence](reports/2026-11-28-backlog-closure.md#uat-015--save-as-keyboard-focus)

## UAT-016 · A quarter turn on the X rotation ring overshoots in the saved model

**Closed** · 28 November 2026 · Candidate `local-d2f44f28-fe2afcc36830` · Run `20261128T044243Z-a195d60a`, attempt `38d4b55fe8df40ed8d3a147b93481918`.

**Reproduce.** Open triad.ldr. Select red, or red and blue, use Rotate, orbit to look along the positive X axis, and drag through a quarter circle on the visible X ring. Save and reopen the result.

**Observed.** Across eight real pointer drags the measured screen arcs were about 86–90°. The X rotations derived from the saved placement matrices were about 115–121°. The unaffected placements and the fresh readback agreed with the saved file. The X+90° preset passed independently. [Retained evidence](reports/2026-11-28-full-uat-evidence/rotation-ring.json) · [Full UAT assessment](reports/2026-11-28-full-uat.md)

**Close when** An approximately 90° drag on the axial ring produces a corresponding quarter turn within an agreed pointer tolerance. Check one and two selected pieces, the pivot, controls and fresh-session readback in both browsers and widths.

**28 November closure.** Codex verified `local-d2f44f28-bcbbd11896bc`. All eight one- and two-piece drags passed the 5° pointer tolerance, pivot checks, control placements and fresh readback. [Passing attempts and evidence](reports/2026-11-28-backlog-closure.md#uat-016--axial-ring-quarter-turn)

## UAT-017 · Rotation preset can leave the editor unchanged after a rapid scene switch

**Closed** · 28 November 2026 · Chromium 1440×900 · Candidate `local-d2f44f28-fe2afcc36830` · Performance run `20261128T045848Z-7528c0d1`.

**Reproduce.** Save and reopen an edited model. Select all pieces and apply X+90°. Switch to the starter, discard the transform, switch back to the saved model, select all again and immediately click Rotate and X+90°.

**Observed.** Two of three starter-size trials and one of three large-model trials failed the editor-change assertion. The trace captured the actual click. Every subsequent source sample within the observation window equalled the pre-click source. All three car trials passed. A separate three-trial starter rerun reproduced the unchanged source twice. [Independent rerun](runs/20261128T050239Z-1e9200a0/verification.md) · [Per-attempt click sequences, source and trace hashes](reports/2026-11-28-full-uat-evidence/rotation-preset.json) · [Full UAT assessment](reports/2026-11-28-full-uat.md)

**Close when** the available rotation control applies exactly one quarter turn to the current selection even immediately after a switch. Check the refreshed matrix, dirty indicator, served and reopened file in repeated starter-size and large-model trials.

**28 November closure.** Codex verified `local-d2f44f28-bcbbd11896bc`. All 18 switch-back rotations produced exactly one quarter turn across the selected matrices and left the document dirty. All six final writes matched their fresh readbacks. [Passing attempts and evidence](reports/2026-11-28-backlog-closure.md#uat-017--preset-after-a-rapid-scene-switch)
