# Viewer scenario cards

Each original automated journey starts in a new browser context at the normal viewer URL. The baseline uses the shipped one-piece red 2×4 brick in `default.ldr` and the shipped 64-piece `CAR.ldr`. The editor uses a two-second debounce. Wait for the **Pieces** count to change after typing. Keep the first camera view before using Reset or Top.

| Case | Actions | Acceptance and evidence |
| --- | --- | --- |
| `startup` | Open the viewer, leave the camera untouched, then choose CAR.ldr without editing. | The selector and filename identify default.ldr, the editor shows red 3001.dat at the origin, Pieces is 1, Selected is 0 and Top is disabled. The canvas contains a red region and the untouched file has no dirty asterisk. Review the first frame for eight studs, the whole brick and its colour. The car opens directly with a clean filename. |
| `scenes` | Select CAR.ldr while the starter is clean. An unexpected prompt fails this check. Return to default.ldr. | The car name, 64 pieces and its 4315.DAT source line agree. Review the first car frame for a whole vehicle, wheels and gaps. Returning restores the original one-piece source and red brick. Keep both views. |
| `camera-reset` | Open CAR.ldr, select the brick at the center of the canvas, choose Top, then Reset. | Top changes the visible shape. Reset restores the selected car’s initial perspective and size. Check the initial and reset screenshots for the whole car, with the selection retained and the file still clean. |
| `transform` | Select the starter brick with Select All. Choose Rotate and X+90°. | Selected becomes 1, the status identifies 3001.dat and Top becomes available. The editor retains the colour and part ID and shows the LDraw matrix for a positive X quarter-turn about the selection pivot. Review the screenshot showing brick and source together. |
| `dirty-switch` | Append the blue brick record below. Select CAR.ldr, cancel the prompt, then select CAR.ldr again and choose Don’t Save. Return to default.ldr. Repeat the cycle three times, then save and reopen a copy of the last scene. | Cancel keeps both pieces, the appended line and the current scene. Discard loads the 64-piece car. Returning gives one piece and removes the appended line. Keep each prompt and returned model, the saved file and the fresh-context readback. |
| `reload` | Append the blue brick, choose Select All (2), then Reload. | Two pieces are selected and Top is available. Reload restores the saved one-piece source, clears selection and renders the starter brick. Keep the selected group and the reloaded view. |
| `persistence` | Save As with a fresh basename and omit the extension. Add the blue brick to the copy, Save, and select the saved scene in a fresh browser context. | The scene list contains the new .ldr file. The served file has the new Name and exactly both expected part records. The starter bytes stay identical. Both records and the two-piece count survive reopening. Retain the saved .ldr and reopened frame. |
| `recovery` | Inject one HTTP 503 into the browser’s request for CAR.ldr. Select it, inspect the visible error, reselect default.ldr and then choose CAR.ldr again. | The failed read leaves the starter source and one piece visible. The retry reads the real file, displays 64 pieces and clears the error. Keep the failed and recovered views. This exercises a controlled read failure. |

Append this second type-1 record on its own line when following a card manually.

```text
1 1 90 0 0 1 0 0 0 1 0 0 0 1 3001.dat
```

## Guided camera and layout check

On a writable test instance, open CAR.ldr at each target width. Orbit with a pointer, zoom, select a visible brick and choose Top, then Reset. At 1440 pixels, drag the divider to make room for the source and drag it back. At 768 pixels, check the stacked viewport and editor. Capture the untouched car, top view and restored perspective. Record whether the camera responds, the selected part remains identifiable, Reset brings the whole vehicle back into view, both panes redraw, and the scene picker and file buttons are reachable. At 768 pixels, record any horizontal scrolling needed. Run on a touch device separately if that input is being qualified.

## Expanded scenario coverage

The versioned catalogue enumerates 102 distinct actions. Use the key to run one variant, then read the target, browser, viewport, attempt and related findings from its report. [Catalogue](catalogue/scenarios.v2.json) · [Profile and review commands](README.md)

| User task | Variant keys | Independent observation |
| --- | --- | --- |
| Preserve instructions while copying or editing | `fidelity-copy`, `fidelity-text`, `fidelity-viewport` | Whole ordered car document, source and destination, fresh picker and reopened file. UAT-003. |
| Discover saved names | `name-basename`, `name-ldr`, `name-dat`, `name-upper-ldr`, `name-upper-dat`, `name-space`, `blank`, `cancel` | Write destination, served source, fresh options, cancellation and disk state. UAT-004. |
| Save while switching files | `transition-{picker,count,barrier,settled}-{ldr,dat}` | Previously saved 64-piece input, source at click, returned records and discovery. UAT-005. |
| Protect an unsaved edit | `guard-*`, `save-rejected`, `save-aborted`, `saveas-rejected`, `saveas-aborted` | Explicit branch, dialog, actual fault, affected disk bytes and retry. |
| Keep interleaved work | `pending-save-edit`, `reverse-load`, `tabs-distinct`, `tabs-collision` | Hold a write across an edit and reopen both saved stages. Release equal-size reads out of order, try a viewport edit during a held read, and exercise Undo across byte-identical files. Check the active filename, editor, write target and persisted content. Same-name tabs check the last acknowledged sequential write. |
| Edit with Monaco | `editor-{paste,delete,empty,correct-malformed,undo-redo,rapid,switch}-{immediate,settled}` | Text at the action boundary and persisted or retained document. |
| Select, transform and navigate | `selection-toggle`, `rotate-*`, `scale-*`, `move-*`, `gizmo-rotate-*`, `keyboard-focus`, `navigation`, `layout`, `empty-reset` | Remaining editor highlight after the second Shift-click, selected colour and part identity, pivot, relative offsets, all nine matrix values, unchanged third brick and saved content. Pointer drags and visual judgement have explicit worksheets. |
| Render and recover | `geometry`, `missing-part`, `fault-*`, `restart`, `guided-camera`, `format-characterization` | Full frames, colour features, injected trigger, degraded UI, restoration and persisted scenes. |
| Protect an unread starter | `fault-starter` | A startup HTTP 503 leaves the file picker empty and Save disabled. An attempted Save produces zero writes. Retry opens the real starter, Save persists the original bytes, and a subsequent intentional edit survives in a fresh browser context. This case writes to the disposable local starter. Compare the requests and file contents in `starter-save.json`. UAT-012. |
| Install and use supported environments | `package-*`, `dev-parity`, `product-*`, `deployed-save`, `access-*`, `touch-device` | Tarball, CLI, actual browser or device, real installation or origin, task completion and reviewer evidence. |
| Measure sustained use | `performance-{small,car,large}` | Timed startup, frame, edit, save/reopen and transform cycles, returned bytes and sample distribution. |

Each guided attempt includes instructions, expected outcome and required attachments. Local manual runs use the generated disposable origin. Keep the actual device, version and viewport in the worksheet. [Operator steps](cards.py) · [Fixture expectations](fixtures/README.md)

## Record an operator verdict

For v2, submit observations with `review.py record` as described in the harness README. For historical v1 runs, copy this worksheet into the run directory as `review.md`. Add a row for each reviewed browser, viewport and case, including the guided case when exercised. Preserve the automated summary with its original results.

| Run ID and target build | Browser and viewport | Case | Evidence filenames | What the operator observed | Backlog ID(s) | PASS / FAIL / BLOCKED | Reviewer and UTC date |
| --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | |

A clipped model, missing brick, misleading filename or inaccessible action fails the corresponding visual check. Record the failed step and its finding ID from the [UAT backlog](backlog.md). Append this attempt to that finding when recording a repeat or retest. Leave unreviewed rows pending.
