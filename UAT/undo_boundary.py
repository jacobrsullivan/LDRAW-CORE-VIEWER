"""Exercise native Undo across two files with identical saved source."""
from playwright.sync_api import expect

from catalogue import save
from document_journeys import current_source, disk, replace_source, save_response, unique
from journeys import DEFAULT, SECOND, button, check, choose_scene, code_line, ready


def save_current(page, name):
    with page.expect_response(save_response) as saving:
        button(page, "Save").click()
    response = saving.value
    check(response.ok, f"Save for {name} returned HTTP {response.status}")
    expect(page.get_by_text(f"Current file: {name}", exact=True)).to_be_visible()
    return response.request.post_data_json


def verify_undo_boundary(page, folder):
    a, b = unique(), unique()
    private = "0 Private history of scene A\n" + DEFAULT
    shared = SECOND
    for name, source in ((a, private), (b, shared)):
        fixture = page.request.post("/api/save", data={"filename": "scenes/" + name, "content": source})
        check(fixture.ok, f"Could not create Undo fixture {name}")
    page.reload()
    ready(page)
    choose_scene(page, a)
    code_line(page, "Private history of scene A")
    replace_source(page, shared, paste=True)
    save_current(page, a)

    # A normal Save must preserve this document's own edit history.
    page.locator(".monaco-editor .view-lines").click()
    page.keyboard.press("ControlOrMeta+z")
    code_line(page, "Private history of scene A")
    check(current_source(page) == private, "Undo after saving A lost its own previous source")
    page.keyboard.press("ControlOrMeta+Shift+z")
    code_line(page, shared)
    check(current_source(page) == shared, "Redo on A did not restore its saved source")
    save_current(page, a)
    check(disk(page, a) == disk(page, b) == shared.encode(), "A and B must have identical saved bytes")

    choose_scene(page, b)
    code_line(page, shared)
    page.locator(".monaco-editor .view-lines").click()
    page.keyboard.press("ControlOrMeta+z")
    after_undo = current_source(page)
    posted = save_current(page, b)
    served = disk(page, b)
    save(folder / "undo-boundary.json", {
        "file_a": a, "file_b": b, "a_after_undo": private, "a_after_redo": shared,
        "b_before_undo": shared, "b_after_undo": after_undo, "b_save_request": posted,
        "b_after_save": served.decode(),
    })
    check(after_undo == shared, "Undo in B restored history from A")
    check(posted == {"filename": "scenes/" + b, "content": shared}, "Save in B sent the wrong file or source")
    check(served == shared.encode(), "B's saved bytes changed after Undo")
    check(disk(page, a) == shared.encode(), "Saving B changed A on disk")
