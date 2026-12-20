"""Viewer acceptance journeys. Interact through the published UI and scene files."""

from io import BytesIO
import re
from time import monotonic
from uuid import uuid4
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageChops
from frame_oracle import clipped_edges, starter_mask
from playwright.sync_api import expect


DEFAULT = "1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat"
SECOND = "1 1 90 0 0 1 0 0 0 1 0 0 0 1 3001.dat"


class Unexercised(RuntimeError):
    """The declared response barrier or fault did not fire during this attempt."""


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def check(value, message):
    if not value:
        raise AssertionError(message)


def count(page, kind, number):
    expect(page.get_by_text(f"{kind}: {number}", exact=True)).to_be_visible()


def lines(page):
    return page.locator(".monaco-editor .view-lines")


def code_line(page, text):
    expect(lines(page)).to_contain_text(text)


def capture(page, evidence, name):
    page.screenshot(path=evidence / f"{name}.png")


def ready(page):
    expect(page.get_by_role("combobox")).to_have_value("scenes/default.ldr")
    count(page, "Pieces", 1)
    code_line(page, DEFAULT)
    expect(page.locator(".canvas3d-container canvas")).to_be_visible()


def rendered_brick(page):
    viewport = page.get_by_role("region", name="3D viewport", exact=True)
    expect(viewport).to_have_attribute("aria-busy", "false", timeout=30000)
    canvas = viewport.locator("canvas")
    deadline = monotonic() + 12
    while monotonic() < deadline:
        with Image.open(BytesIO(canvas.screenshot(scale="css"))) as image:
            mask = starter_mask(image)
            if mask.histogram()[255] >= 55:
                return mask
        page.wait_for_timeout(100)
    raise AssertionError("No visible red brick in the starter viewport")


def capture_returned_starter(page, evidence, reference):
    viewport = page.get_by_role("region", name="3D viewport", exact=True)
    expect(viewport).to_have_attribute("aria-busy", "false", timeout=30000)
    box = viewport.locator("canvas").bounding_box()
    bounds = tuple(round(v) for v in (box["x"], box["y"], box["x"] + box["width"], box["y"] + box["height"]))
    deadline = monotonic() + 15
    while monotonic() < deadline:
        frame = page.screenshot(scale="css")
        with Image.open(BytesIO(frame)) as image:
            overlap = mask_overlap(reference, starter_mask(image.crop(bounds)))
        if overlap >= 0.95:
            (evidence / "returned-default.png").write_bytes(frame)
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"Returned geometry differs from the initial starter ({overlap:.1%} silhouette overlap)")


def check_clean_switch(prompt_visible, name):
    check(not prompt_visible, f"Unexpected unsaved changes prompt while opening {name}")


def choose_scene(page, name, *, discard_edits=False):
    with page.expect_response(lambda r: unquote(urlsplit(r.url).path)=="/scenes/" + name) as loading:
        page.get_by_role("combobox").select_option(label=name)
        discard = button(page, "Don't Save")
        if discard_edits:
            discard.click()
        else:
            check_clean_switch(discard.is_visible(),name)
    response = loading.value
    # Firefox exposes the HTTP 304 when a previously opened scene is revalidated.
    check(response.ok or response.status == 304, f"Scene read failed for {name}: HTTP {response.status}")
    label = re.compile(r"^Current file: " + re.escape(name) + r"\s*\*?\s*$")
    expect(page.get_by_text(label)).to_be_visible()


def add_second(page):
    # Monaco implements the document-end shortcut for the browser platform.
    page.locator(".monaco-editor .view-lines").click()
    mac = page.evaluate("navigator.platform.includes('Mac')")
    page.keyboard.press("Meta+ArrowDown" if mac else "Control+End")
    page.keyboard.press("Enter")
    page.keyboard.insert_text(SECOND)
    count(page, "Pieces", 2)
    code_line(page, SECOND)


def startup(page, evidence):
    rendered_brick(page)
    count(page, "Selected", 0)
    expect(button(page, "Top")).to_be_disabled()
    capture(page, evidence, "untouched-default")
    expect(page.get_by_text("Current file: default.ldr", exact=True)).to_be_visible()
    # Switching an untouched document must succeed without dismissing a save prompt.
    page.get_by_role("combobox").select_option(label="CAR.ldr")
    count(page, "Pieces", 64)
    expect(page.get_by_text("Unsaved Changes", exact=True)).to_be_hidden()
    expect(page.get_by_text("Current file: CAR.ldr", exact=True)).to_be_visible()
    wait_for_painted_car(page)
    capture(page, evidence, "clean-scene-switch")


def scenes(page, evidence):
    reference = rendered_brick(page)
    choose_scene(page, "CAR.ldr")
    count(page, "Pieces", 64)
    code_line(page, "4315.DAT")
    wait_for_painted_car(page)
    capture(page, evidence, "car-first-view")
    choose_scene(page, "default.ldr")
    count(page, "Pieces", 1)
    code_line(page, DEFAULT)
    capture_returned_starter(page, evidence, reference)


def car_mask(canvas):
    # The status overlay can extend into the crop after picking a part. Compare
    # only the WebGL frame, independently of mouse-position text or toolbars.
    frame = canvas.screenshot(style=".canvas3d-container > [class] {visibility:hidden!important}")
    with Image.open(BytesIO(frame)) as image:
        w, h = image.size
        interior = image.crop((w // 10, h // 6, 9 * w // 10, 5 * h // 6))
        return interior.convert("L").resize((160, 120)).point(lambda gray: 255 if gray < 150 else 0)


def wait_for_painted_car(page):
    # Parsing, geometry reconciliation and painting finish at different times.
    viewport = page.get_by_role("region", name="3D viewport", exact=True)
    expect(viewport).to_have_attribute("aria-busy", "false", timeout=30000)
    canvas = viewport.locator("canvas")
    previous = car_mask(canvas)
    # Under concurrent software rendering one screenshot may itself take seconds.
    # Always compare a pair, allowing edge antialiasing to change a few pixels.
    for _ in range(5):
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        current = car_mask(canvas)
        dark_pixels = current.histogram()[255]
        overlap = mask_overlap(previous, current)
        if dark_pixels > 100 and overlap >= 0.99:
            return canvas
        previous = current
    raise AssertionError(f"Reconciled car did not settle ({dark_pixels} dark pixels, {overlap:.1%} frame overlap)")


def mask_overlap(first, second):
    intersection = ImageChops.darker(first, second).histogram()[255]
    union = ImageChops.lighter(first, second).histogram()[255]
    return intersection / union if union else 0


def camera_reset(page, evidence):
    choose_scene(page, "CAR.ldr")
    count(page, "Pieces", 64)
    canvas = wait_for_painted_car(page)
    capture(page, evidence, "initial-car")
    canvas.click()
    count(page, "Selected", 1)
    page.mouse.move(0, 0)
    reference = car_mask(canvas)
    check(reference.histogram()[255] > 100, "Expected a visible car before using Top")

    box = canvas.bounding_box()
    x, y = box["x"] + box["width"] * 0.30, box["y"] + box["height"] * 0.70
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + box["width"] * 0.08, y + box["height"] * 0.01, steps=15)
    page.mouse.up()
    count(page, "Selected", 1)
    expect(button(page, "Top")).to_be_enabled()
    check(mask_overlap(reference, car_mask(canvas)) < 0.98, "Orbit left the camera frame unchanged")

    for control in ("Top", "Reset"):
        button(page, control).click()
        deadline = monotonic() + 10
        while monotonic() < deadline:
            current = car_mask(canvas)
            overlap = mask_overlap(reference, current)
            if (control == "Top" and overlap < 0.80) or (control == "Reset" and overlap > 0.93):
                break
            page.wait_for_timeout(100)
        else:
            raise AssertionError(f"{control} did not reach the expected framing (mask overlap {overlap:.1%})")
        capture(page, evidence, control.lower() + "-car")
        if control == "Reset":
            path = evidence / "reset-full-canvas.png"
            canvas.screenshot(path=path, style=".canvas3d-container > [class] {visibility:hidden!important}")
            with Image.open(path) as image:
                edges = clipped_edges(image)
                check(not edges, f"Reset clipped car geometry at {edges}")
    count(page, "Selected", 1)
    expect(page.get_by_text("Current file: CAR.ldr", exact=True)).to_be_visible()

    canvas.click(position={"x": box["width"] * 0.12, "y": box["height"] * 0.72})
    count(page, "Selected", 0)
    expect(button(page, "Top")).to_be_disabled()


def transform(page, evidence):
    rendered_brick(page)
    button(page, "Select All (1)").click()
    count(page, "Selected", 1)
    expect(page.get_by_text("Part: 3001.dat", exact=True)).to_be_visible()
    expect(button(page, "Top")).to_be_enabled()
    button(page, "Rotate").click()
    button(page, "X+90°").click()
    # The brick rotates about the selection pivot. Its file origin may move.
    position = r"(?:-?\d+(?:\.\d+)?\s+){3}"
    quarter_turn = r"1\s+0\s+0\s+0\s+0\s+1\s+0\s+-1\s+0"
    rotated_part = re.compile(r"1\s+4\s+" + position + quarter_turn + r"\s+3001\.dat")
    expect(lines(page)).to_contain_text(rotated_part)
    expect(page.get_by_text("Current file: default.ldr *", exact=True)).to_be_visible()
    expect(page.get_by_text("X: 0.00 Y: 10.00 Z: 10.00", exact=True)).to_be_visible()
    expect(page.get_by_text("RX: -90.0° RY: 0.0° RZ: 0.0°", exact=True)).to_be_visible()
    capture(page, evidence, "rotated-source-and-brick")


def dirty_switch(page, evidence):
    from interaction import locate_colours

    add_second(page)
    page.get_by_role("combobox").select_option(label="CAR.ldr")
    expect(page.get_by_text("Unsaved Changes", exact=True)).to_be_visible()
    capture(page, evidence, "dirty-switch")
    button(page, "Cancel").click()
    count(page, "Pieces", 2)
    code_line(page, SECOND)
    expect(page.get_by_role("combobox")).to_have_value("scenes/default.ldr")
    choose_scene(page, "CAR.ldr", discard_edits=True)
    count(page, "Pieces", 64)
    choose_scene(page, "default.ldr")
    count(page, "Pieces", 1)
    expect(lines(page)).not_to_contain_text(SECOND)
    expect(page.get_by_text("Current file: default.ldr", exact=True)).to_be_visible()
    viewport = page.get_by_role("region", name="3D viewport", exact=True)
    expect(viewport).to_have_attribute("aria-busy", "false", timeout=30000)
    canvas = viewport.locator("canvas")
    deadline = monotonic() + 12
    while monotonic() < deadline:
        with Image.open(BytesIO(canvas.screenshot())) as frame:
            present = set()
            for colour in ("red", "blue"):
                try:
                    locate_colours(frame, [colour])
                    present.add(colour)
                except AssertionError:
                    pass
        if present == {"red"}:
            break
        page.wait_for_timeout(100)
    else:
        raise AssertionError(f"Discarded scene did not repaint as one red starter; visible colours {present}")
    capture(page, evidence, "discarded-edit")


def reload_scene(page, evidence):
    add_second(page)
    button(page, "Select All (2)").click()
    count(page, "Selected", 2)
    expect(button(page, "Top")).to_be_enabled()
    capture(page, evidence, "selected-two-bricks")
    button(page, "Reload").click()
    count(page, "Pieces", 1)
    count(page, "Selected", 0)
    code_line(page, DEFAULT)
    expect(lines(page)).not_to_contain_text(SECOND)
    rendered_brick(page)
    capture(page, evidence, "reloaded-starter")


def scene_bytes(page, name):
    response = page.request.get(f"/scenes/{name}")
    check(response.ok, f"Could not read saved scene {name}: HTTP {response.status}")
    return response.body()


def persistence(page, evidence, name=None):
    original = scene_bytes(page, "default.ldr")
    name = name or f"uat-{uuid4().hex}.ldr"
    button(page, "Save As").click()
    field = page.get_by_placeholder("Enter filename (e.g., my_model.ldr)")
    expect(field).to_have_value("default.ldr")
    field.clear()
    expect(field).to_have_value("")
    field.fill(name[:-4])
    expect(field).to_have_value(name[:-4])
    button(page, "OK").click()
    expect(page.get_by_role("combobox")).to_have_value(f"scenes/{name}")
    add_second(page)
    with page.expect_response(lambda r: r.url.endswith("/api/save") and r.request.method == "POST") as saved:
        button(page, "Save").click()
    check(saved.value.ok, "Save endpoint rejected the edit")
    data = scene_bytes(page, name)
    (evidence / name).write_bytes(data)
    records = data.decode().splitlines()
    check([line for line in records if line.startswith("1 ")] == [DEFAULT, SECOND], "Saved part records differ")
    check(f"0 Name: {name}" in records, "Saved model metadata has the wrong filename")
    check(scene_bytes(page, "default.ldr") == original, "Save changed the starter file")
    # A new page and context force the viewer to read the persisted file again.
    browser = page.context.browser
    with browser.new_context(viewport=page.viewport_size, base_url=page.url) as fresh:
        errors = []
        reopened = fresh.new_page()
        reopened.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            reopened.goto(page.url)
            ready(reopened)
            choose_scene(reopened, name)
            count(reopened, "Pieces", 2)
            code_line(reopened, DEFAULT)
            code_line(reopened, SECOND)
            reopened.wait_for_load_state("networkidle")
            capture(reopened, evidence, "reopened-copy")
            check(not errors, f"Uncaught error reopening saved file: {errors}")
        except Exception:
            capture(reopened, evidence, "reopen-failure")
            raise


def recovery(page, evidence):
    # One controlled read failure at the browser boundary, then the real server.
    page.route("**/scenes/CAR.ldr", lambda route: route.fulfill(status=503, body="Unavailable"), times=1)
    page.get_by_role("combobox").select_option(label="CAR.ldr")
    discard = button(page, "Don't Save")
    error = page.get_by_text(re.compile("Parse error: Failed to load scene"))
    expect(discard.or_(error).first).to_be_visible()
    check_clean_switch(discard.is_visible(),"CAR.ldr")
    expect(error).to_be_visible()
    count(page, "Pieces", 1)
    code_line(page, DEFAULT)
    capture(page, evidence, "scene-read-error")
    choose_scene(page, "default.ldr")
    choose_scene(page, "CAR.ldr")
    count(page, "Pieces", 64)
    code_line(page, "4315.DAT")
    expect(error).to_have_count(0)
    page.wait_for_load_state("networkidle")
    capture(page, evidence, "recovered-car")


def dirty_switch_cycles(page, evidence):
    """Stress outstanding geometry reads, then save and reopen the last active scene."""
    dirty_switch(page, evidence)
    for number in (2, 3):
        stage = evidence / f"switch-{number}"
        stage.mkdir()
        dirty_switch(page, stage)
    saved = evidence / "last-document"
    saved.mkdir()
    persistence(page, saved)


CASES = {
    "startup": startup,
    "scenes": scenes,
    "camera-reset": camera_reset,
    "transform": transform,
    "dirty-switch": dirty_switch_cycles,
    "reload": reload_scene,
    "persistence": persistence,
    "recovery": recovery,
}
