"""Operator instructions included in each portable worksheet."""
def steps(key):
    if key.startswith(("move-", "gizmo-rotate-")):
        pair = key.endswith("pair")
        axis = key.split("-")[1].upper()
        generic = [
            "Load triad.ldr. Save the original source and capture the whole canvas before selection.",
            "Click the red brick" + (" and Shift-click the blue brick. Expect Selected: 2." if pair else ". Expect Selected: 1."),
            "The red origin starts at (−90,0,0), blue at (60,0,0). Preserve the green 3003 at (0,0,100) with its original matrix.",
        ]
        if key.startswith("move-"):
            generic += [f"Select Move. Drag the {axis} axis handle toward its positive end. Record the before/after coordinates and movement direction.",
                        f"Only {axis} may change. X and Z increase along their positive world handles. Positive world Y decreases file Y. The selected displacement must be nonzero and the rotation matrices identical."]
        else:
            generic += ["Select Rotate. From an axial camera view drag the X ring a quarter turn. Record start/end handle positions, direction and measured angle. Compare the signed file angle with the measured pointer arc using a 5° tolerance.",
                        "For a positive X quarter turn the identity matrix becomes rows (1,0,0), (0,0,1), (0,−1,0). With a small pointer deviation, compare sine/cosine at the measured angle. Use the selection centre at file y=10 and preserve the distance of each origin to it."]
        generic += ["For a pair, compare the separation vector after moving, or its rotated value after rotation. For a single selection the blue control must also remain unchanged.",
                    "Capture the dirty indicator, actual editor records and whole after frame. Save under a unique name. Fetch the served file, reopen in a new browser session and compare ordered source, STEP and untouched control records. Attach both documents and worksheet.md."]
        return generic
    cards = {
        "deployed-save":["Record the designated writable origin, candidate label and expected build fingerprint.",
                         "Run the deployed profile with --url and --target-build. Record the resulting attempt, unique saved filename, actual fingerprint and the disposition of that copy."],
        "keyboard-focus":["Use the scene picker to open triad.ldr. Click a brick. Record the selected source line and Top availability.",
                          "With Monaco focused, type G and R, select text using Cmd/Ctrl+A and press Escape. Repeat inside the Save As filename field, then cancel. Record which text, mode and selection changed.",
                          "Focus the canvas and repeat the shortcuts. Verify G selects Move, R selects Rotate, and Escape clears selection. Record the documented W/E/R discrepancy separately."],
        "navigation":["Capture the whole triad. Orbit, pan and zoom separately. Record which scene features moved and which source lines remained unchanged.",
                      "Select one brick and choose Top, then repeat with two. Rotate a selected piece and Reset. Inspect all extremities and the selected identities.",
                      "Load empty.ldr, use Reset, then return to the starter and show the red brick."],
        "layout":["At 1440 px drag the divider both ways. At 768 px inspect the stacked panes. Keep the application window and the model extremities in both screenshots.",
                  "Edit one line, locate Save As, save under a new name and reopen through a fresh picker. Record lost focus, obscured controls, clipping or horizontal scrolling."],
        "guided-camera":["Open CAR.ldr and capture the entire window. Select a brick, orbit and zoom, choose Top then Reset. Check the front, rear, wheels and roof against the original view at the assigned width."],
        "missing-part":["Open missing.ldr. Record the missing reference, displayed placeholder or message, and whether the red brick remains selectable.",
                        "Save a uniquely named copy, compare both part records, replace the missing reference in the copy with 3003.dat and reopen. Record the recovered blue brick and the owner’s expected degraded behavior."],
        "restart":["Save equal-b.ldr under a unique name and copy its served bytes. Enter restart in guided.py, then open a fresh browser session at the same address.",
                   "Open the copy via the picker. Compare the previously served bytes, STEP, displayed part and the unchanged original."],
        "empty-reset":["Open empty.ldr. Record counts and error state before and after Reset. Open triad.ldr, select a visible brick and confirm the new scene responds."],
        "access-keyboard":["Using only the keyboard, reach the picker, load the car, navigate to Monaco, add a line and open Save As.",
                           "Cancel with Escape, repeat and submit with Enter. Reopen the copy using the keyboard. After each dismissal, verify visible focus on Save As, Tab to Reload, and Shift+Tab from Save As to Save. Repeat at actual 200% browser zoom."],
        "access-screenreader":["Record OS, product, screen reader and versions. Without a pointer, identify the picker, editor, Save As, dialog title and filename.",
                               "Describe spoken feedback for dirty state, error and retry. Record whether focus and context return after cancelling and saving."],
        "touch-device":["Record device, OS, installed browser and actual viewport. Using the touchscreen, open the car, orbit, zoom, pick a piece and save/reopen a copy."],
        "format-characterization":["Try direct.ldr and multipart.mpd through the picker. If a format is absent, record the options, then paste the fixture source into a disposable document to characterize parsing separately.",
                                   "Record which geometry is visible, ordered records after save/reopen, and the owner’s decision for each format."],
        "product-safari":["Record the installed Safari version and viewport. Open both shipped scenes, edit a disposable copy and exercise dirty Cancel and Discard.",
                          "Save another copy, reopen it in a new private window and attach the source and full WebGL frame."],
        "package-provision":["Use the exact .tgz retained by package-existing. Record its SHA-256 and the empty consumer path. Use a clean npm cache and allow the package postinstall script.",
                             "Start the installed binary with --port and --no-open using its default parts path. Record version, commands, provisioning output, library revision and served asset fingerprint.",
                             "Open the starter and car, then edit, save and reopen a disposable copy. Attach the listed files."],
    }
    return cards[key]
