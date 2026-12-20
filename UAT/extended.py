"""Cold-start recovery, interleaved document actions and repeatable load measurements."""
from time import monotonic
from urllib.parse import urlsplit
from playwright.sync_api import expect

from catalogue import save, digest
from document_journeys import (append_placement, unique, disk, current_source, reopen, replace_source,
                              save_named, save_response, snapshot, compare, submit_name, record_write)
from journeys import Unexercised, button, capture, check, choose_scene, code_line, count, ready, rendered_brick, DEFAULT, SECOND
from undo_boundary import verify_undo_boundary


def until(page,predicate,message, *, trigger=False):
    deadline=monotonic()+8
    while not predicate() and monotonic()<deadline:
        page.wait_for_timeout(25)
    if not predicate():
        if trigger:
            raise Unexercised(message)
        raise AssertionError(message)


def transform_while_opening(page, folder, current_name):
    """A delayed read must never discard a later viewport edit to the active file."""
    original=disk(page,current_name)
    before=current_source(page)
    button(page,"Select All (1)").click()
    count(page,"Selected",1)
    button(page,"Rotate").click()
    rotate=button(page,"X+90°")
    expect(rotate).to_be_enabled()
    held=[]
    target="equal-a.ldr"
    page.route("**/scenes/"+target,lambda route:held.append(route),times=1)
    page.get_by_role("combobox").select_option(label=target)
    until(page,lambda:bool(held),"Pending viewport edit never reached the read barrier",trigger=True)
    guarded=(not rotate.is_visible() or not rotate.is_enabled()
             or rotate.evaluate("el => Boolean(el.closest('[inert]'))"))
    if not guarded:
        rotate.click()
        until(page,lambda:current_source(page)!=before,"Enabled rotation was silently dropped")
    edited=current_source(page)
    with page.expect_response(lambda response:response.url.endswith("/scenes/"+target)):
        held[0].continue_()
    page.wait_for_load_state("networkidle")
    check(disk(page,current_name)==original,"Opening another scene changed the saved file on disk")
    if guarded:
        expect(page.get_by_text(f"Current file: {target}",exact=True)).to_be_visible()
        check(compare(disk(page,target),current_source(page).encode())["matches"],"Guarded switch opened the wrong document")
    else:
        expect(page.get_by_text(f"Current file: {current_name} *",exact=True)).to_be_visible()
        check(current_source(page)==edited,"The delayed read replaced a viewport edit")
        with page.expect_response(save_response):
            button(page,"Save").click()
        check(compare(edited.encode(),disk(page,current_name),current_name)["matches"],"Retained viewport edit could not be saved")
    save(folder/"pending-read-transform.json",{"guarded":guarded,"file_before":current_name,
         "requested":target,"source_before":before,"source_after_click":edited,"final":snapshot(page)})


def overlap(page,folder,variant):
    mode=variant["params"]["mode"]
    stamps=[]
    begin=monotonic()
    def mark(event):
        stamps.append({"event":event,"seconds":monotonic()-begin})
        save(folder/"timeline.json",stamps)
    original=disk(page,"default.ldr")
    (folder/"before.ldr").write_bytes(original)
    if mode=="reverse-load":
        held=[]
        page.route("**/scenes/equal-a.ldr", lambda route: held.append(route),times=1)
        page.get_by_role("combobox").select_option(label="equal-a.ldr")
        until(page,lambda:bool(held),"First load never reached barrier",trigger=True)
        mark("A held")
        choose_scene(page,"equal-b.ldr")
        code_line(page,"3003.dat")
        mark("B visible")
        with page.expect_response(lambda r:r.url.endswith("/equal-a.ldr")):
            held[0].continue_()
        page.wait_for_load_state("networkidle")
        mark("A released last")
        expect(page.get_by_role("combobox")).to_have_value("scenes/equal-b.ldr")
        expect(page.get_by_text("Current file: equal-b.ldr",exact=True)).to_be_visible()
        expected=disk(page,"equal-b.ldr")
        visible=current_source(page)
        check(isinstance(visible,str) and compare(expected,visible.encode())["matches"],
              "A released last replaced the visible source of B")
        (folder/"source-after-release.ldr").write_text(visible)
        destination=unique()
        check(save_named(page,destination).ok,"Save after overlapping load failed")
        after=disk(page,destination)
    elif mode=="pending-save-edit":
        name=unique()
        check(save_named(page,name).ok,"Could not create writable copy")
        replace_source(page,DEFAULT+"\n"+SECOND)
        count(page,"Pieces",2)
        first=current_source(page)
        held=[]
        page.route("**/api/save",lambda route: held.append(route),times=1)
        button(page,"Save").click()
        until(page,lambda:bool(held),"Write barrier never fired",trigger=True)
        mark("first save held")
        second=DEFAULT+"\n"+SECOND+"\n"+SECOND
        replace_source(page,second)
        mark("second edit")
        with page.expect_response(save_response):
            held[0].continue_()
        mark("first save returned")
        first_bytes=disk(page,name)
        (folder/"first-write.ldr").write_bytes(first_bytes)
        check(compare(first.encode(),first_bytes,name)["matches"],"First write contains later edit")
        expect(page.get_by_text("Current file: "+name+" *",exact=True)).to_be_visible()
        def reopen_stage(stage, intended):
            evidence=folder/stage
            evidence.mkdir()
            check(reopen(page,name,evidence),f"{stage}: saved file missing from fresh picker")
            check(compare(intended,(evidence/"reopened-source.ldr").read_bytes(),name)["matches"],
                  f"{stage}: wrong source after reopening the saved file")
        reopen_stage("first-reopen",first.encode())
        check(current_source(page)==second,"First save completion replaced the later edit")
        with page.expect_response(save_response):
            button(page,"Save").click()
        destination=name
        expected=second.encode()
        after=disk(page,name)
        reopen_stage("second-reopen",expected)
        expect(page.get_by_text("Current file: "+name,exact=True)).to_be_visible()
    else:
        a=unique()
        check(save_named(page,a).ok,"First tab setup failed")
        with page.context.browser.new_context(base_url=page.url,viewport=page.viewport_size) as ctx:
            b=ctx.new_page()
            b.goto(page.url)
            ready(b)
            if mode=="tabs-collision":
                name=a
                choose_scene(b,a)
            else:
                name=unique()
                check(save_named(b,name).ok,"Second tab setup failed")
            replace_source(page,DEFAULT+"\n"+SECOND)
            count(page,"Pieces",2)
            replace_source(b,SECOND)
            code_line(b,SECOND)
            first=current_source(page).encode()
            expected=current_source(b).encode()
            with page.expect_response(save_response):
                button(page,"Save").click()
            first_bytes=disk(page,a)
            (folder/"first-write.ldr").write_bytes(first_bytes)
            check(compare(first,first_bytes,a)["matches"],"First tab wrote incorrect source")
            mark("first write")
            with b.expect_response(save_response):
                button(b,"Save").click()
            mark("second write")
            after=disk(b,name)
            destination=name
            if a!=name:
                check(first_bytes==disk(page,a),"Second tab changed the first destination")
    (folder/"after.ldr").write_bytes(after)
    capture(page,folder,"final")
    mark("read persisted bytes")
    check(compare(expected,after,destination)["matches"],"Unexpected contents after interleaved operations")
    if mode=="reverse-load":
        transform_while_opening(page,folder,destination)
        verify_undo_boundary(page,folder)


def fault(page,folder,variant):
    kind=variant["params"]["fault"]
    if kind=="starter":
        original=disk(page,"default.ldr")
    triggers=[]
    messages=[]
    paths={"listing":"**/api/scenes","starter":"**/scenes/default.ldr","ldconfig":"**/api/parts/ldconfig",
           "monaco":"**/monaco-editor@*/min/vs/loader.js"}
    def deny(route):
        triggers.append(urlsplit(route.request.url).path)
        route.fulfill(status=503,body="UAT dependency unavailable")
    observer=lambda msg: messages.append(msg.text[:300]) if msg.type=="error" else None
    page.on("console",observer)
    if kind=="webgl":
        page.add_init_script("""if (!sessionStorage.getItem('uat-restore-gl')) {
          const get = HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext = function(type, ...args) {
            if (type.includes('webgl')) { window.uatDeniedGL = true; return null; }
            return get.call(this, type, ...args);
          };
        }""")
    else:
        page.route(paths[kind],deny)
    page.goto(page.evaluate("location.origin"),wait_until="domcontentloaded")
    if kind=="webgl":
        page.wait_for_function("window.uatDeniedGL === true",timeout=8000)
        triggers.append("WebGL context request")
    else:
        until(page,lambda:bool(triggers),"Declared dependency fault never fired",trigger=True)
    if kind=="starter":
        page.wait_for_load_state("networkidle")
        writes=[]
        def block_unread_write(route):
            writes.append(route.request.post_data_json)
            route.fulfill(status=409,body="UAT caught a write after an unread starter")
        page.route("**/api/save",block_unread_write)
        ordinary_save=button(page,"Save")
        # Force the pointer event so a disabled button also receives an attempted click.
        ordinary_save.click(force=True)
        page.wait_for_load_state("networkidle")
        page.unroute("**/api/save",block_unread_write)
        after_attempt=disk(page,"default.ldr")
        evidence={"original":original.decode(),"ordinary_save_disabled":ordinary_save.is_disabled(),
                  "attempted_writes":writes,"after_ordinary_save":after_attempt.decode()}
        save(folder/"starter-save.json",evidence)
        check(not writes,"Ordinary Save attempted to write after a failed starter read")
        check(after_attempt==original,"Failed starter read changed the persisted original")
        expect(ordinary_save).to_be_disabled()
        expect(page.get_by_role("alert").filter(has_text="Failed to load scene")).to_be_visible()
        expect(page.get_by_role("combobox")).to_have_value("")
    else:
        page.wait_for_timeout(400)
    capture(page,folder,"fault")
    save(folder/"fault.json",{"trigger":triggers,"console":messages,"visible":page.locator("body").inner_text()[:2500]})
    if kind=="webgl":
        page.evaluate("sessionStorage.setItem('uat-restore-gl','1')")
    else:
        page.unroute(paths[kind],deny)
    if kind=="starter":
        with page.expect_response(lambda r:urlsplit(r.url).path=="/scenes/default.ldr") as retried:
            button(page,"Retry").click()
        check(retried.value.ok,"Retry did not successfully read the starter")
    else:
        page.reload()
    ready(page)
    rendered_brick(page)
    if kind=="starter":
        reopened=current_source(page)
        check(reopened.encode()==original,"Retry opened the wrong starter source")
        with page.expect_response(save_response) as saved:
            button(page,"Save").click()
        response=saved.value
        posted=response.request.post_data_json
        final=disk(page,"default.ldr")
        evidence.update(retry_status=retried.value.status,reopened=reopened,save_status=response.status,
                        recovered_write=posted,after_recovered_save=final.decode())
        save(folder/"starter-save.json",evidence)
        check(response.ok and posted.get("filename")=="scenes/default.ldr","Recovered Save did not target the starter")
        check(posted.get("content")==reopened and final==original,"Recovered Save changed the starter bytes")
        marker="0 UAT-012 intentional edit after Retry"
        intended=append_placement(page,original,marker)
        code_line(page,marker)
        with page.expect_response(save_response) as edited_save:
            button(page,"Save").click()
        edit=edited_save.value
        persisted=disk(page,"default.ldr")
        with page.context.browser.new_context(base_url=page.url,viewport=page.viewport_size) as context:
            fresh=context.new_page()
            fresh.goto(page.url)
            ready(fresh)
            reopened_edit=current_source(fresh)
        evidence.update(intended_edit=intended.decode(),edit_status=edit.status,
                        edit_write=edit.request.post_data_json,persisted_edit=persisted.decode(),
                        reopened_edit=reopened_edit)
        save(folder/"starter-save.json",evidence)
        check(edit.ok and edit.request.post_data_json=={"filename":"scenes/default.ldr","content":intended.decode()},
              "Save did not submit the intentional edit to the recovered starter")
        check(persisted==intended and reopened_edit==intended.decode(),"Fresh starter lost the intentional edit")
    capture(page,folder,"restored")


def check_quarter_turn(before, after):
    """Left-multiply every placement's matrix by the viewer's positive X quarter turn."""
    old = [line.split() for line in before.splitlines() if line.startswith("1 ")]
    new = [line.split() for line in after.splitlines() if line.startswith("1 ")]
    check(old and len(old) == len(new), "Rotation changed the placement count")
    for previous, current in zip(old, new):
        matrix = list(map(float, previous[5:14]))
        expected = matrix[:3] + matrix[6:9] + [-v for v in matrix[3:6]]
        check(previous[:2] == current[:2] and previous[14:] == current[14:] and
              all(abs(a - float(b)) < 1e-6 for a, b in zip(expected, current[5:14])),
              f"Expected one X quarter turn for {previous}, got {current}")


def performance(page,folder,variant):
    # Measure slow geometry and editor operations on the 256-piece workload.
    # The normal UI smoke timeout is not a performance acceptance threshold.
    page.set_default_timeout(90000)
    size=variant["params"]["size"]
    scene,total={"small":("default.ldr",1),"car":("CAR.ldr",64),"large":("large.ldr",256)}[size]
    times={}
    samples=[]
    def checkpoint():
        save(folder/"metrics.json",{"seconds":times,"switch_cycle_seconds":samples,"size":size,"pieces":total,
             "cache":"fresh browser context; system caches uncontrolled","budget":"awaiting owner baseline"})
    start=monotonic()
    page.goto(page.evaluate("location.origin"),wait_until="domcontentloaded")
    ready(page)
    rendered_brick(page)
    times["starter_usable"]=monotonic()-start
    checkpoint()
    if scene!="default.ldr":
        choose_scene(page,scene)
    count(page,"Pieces",total)
    page.wait_for_load_state("networkidle")
    capture(page,folder,"first-frame")
    times["first_complete_frame_observed"]=monotonic()-start
    checkpoint()
    original=disk(page,scene)
    start=monotonic()
    intended=append_placement(page,original,SECOND)
    count(page,"Pieces",total+1)
    times["edit_to_count"]=monotonic()-start
    checkpoint()
    name=unique()
    start=monotonic()
    check(save_named(page,name).ok,"Performance save failed")
    model=disk(page,name)
    check(sum(line.startswith(b"1 ") for line in model.splitlines())==total+1,"Saved count differs")
    page.reload()
    ready(page)
    choose_scene(page,name)
    count(page,"Pieces",total+1)
    times["save_to_reopen"]=monotonic()-start
    checkpoint()
    for index in range(3):
        start=monotonic()
        choose_scene(page,"default.ldr",discard_edits=index>0)
        count(page,"Pieces",1)
        choose_scene(page,name)
        count(page,"Pieces",total+1)
        code_line(page,"3001.dat" if size!="car" else "4315.DAT")
        button(page,f"Select All ({total+1})").click()
        count(page,"Selected",total+1)
        before=current_source(page)
        button(page,"Rotate").click()
        button(page,"X+90°").click()
        until(page,lambda:current_source(page)!=before,"Rotation did not update the editor")
        after = current_source(page)
        check_quarter_turn(before, after)
        expect(page.get_by_text(f"Current file: {name} *", exact=True)).to_be_visible()
        samples.append(monotonic()-start)
        checkpoint()
    rotated = folder / "quarter-turn"
    rotated.mkdir()
    destination = unique()
    record_write(page, rotated, name, model, after.encode(), destination, save_named(page, destination))
    check(model==disk(page,name),"Switching changed saved bytes")
    verdict=compare(intended,model,name)
    (folder/"expected.ldr").write_bytes(intended)
    (folder/"served.ldr").write_bytes(model)
    save(folder/"integrity.json",verdict)
    save(folder/"metrics.json",{"seconds":times,"switch_cycle_seconds":samples,"size":size,
                               "cache":"fresh browser context; system caches uncontrolled","pieces":total,"saved_sha256":digest(model),"budget":"awaiting owner baseline"})
    capture(page,folder,"final")
    check(verdict["matches"],f"Performance run lost document records: {verdict}")
