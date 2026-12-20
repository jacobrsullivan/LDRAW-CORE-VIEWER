"""Browser document journeys and evidence for transitions and file integrity."""
import re
from time import monotonic
from tempfile import gettempdir
from pathlib import Path
import fcntl
import os
from uuid import uuid4
from urllib.parse import quote
from playwright.sync_api import expect

from catalogue import ROOT, digest, save
from document_oracle import compare, listed, records
from journeys import DEFAULT, SECOND, Unexercised, add_second, button, capture, check, choose_scene, code_line, count, ready


def unique(ext=".ldr"):
    return "uat-"+uuid4().hex[:12]+ext


def disk(page,name):
    response=page.request.get("/scenes/"+quote(name))
    check(response.ok, f"Read {name} returned HTTP {response.status}")
    return response.body()


def current_source(page):
    # Public Monaco document API. Visible filename, source lines and geometry are checked separately.
    return page.evaluate("() => window.monaco?.editor.getEditors()[0]?.getModel()?.getValue() ?? null")


def append_placement(page, original, placement):
    """Append one record at document end, reusing the last line if it is empty."""
    editor = current_source(page)
    check(isinstance(editor, str), "Expected an open editor before appending a placement")
    page.locator(".monaco-editor .view-lines").click()
    page.keyboard.press("Meta+ArrowDown" if page.evaluate("navigator.platform.includes('Mac')") else "Control+End")
    if editor and not editor.endswith(("\n", "\r")):
        page.keyboard.press("Enter")
    page.keyboard.insert_text(placement)
    separator = b"" if not original or original.endswith((b"\n", b"\r")) else b"\n"
    return original + separator + placement.encode()


def snapshot(page):
    return {"picker":page.get_by_role("combobox").input_value(timeout=2500),
            "filename":page.get_by_text(re.compile("^Current file:")).first.inner_text(timeout=2500),
            "counts":page.locator(".status-display").inner_text(timeout=2500),
            "editor_sha256":digest((current_source(page) or "").encode())}


def replace_source(page,text, *, paste=False):
    page.locator(".monaco-editor .view-lines").click()
    page.keyboard.press("ControlOrMeta+a")
    if paste:
        # Serialize the copy/paste pair for headed browsers that share an OS clipboard.
        with (Path(gettempdir())/f"viewer-uat-clipboard-{os.getuid()}.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            clipboard=page.context.new_page()
            try:
                clipboard.set_content('<textarea aria-label="Fixture clipboard"></textarea>')
                field=clipboard.get_by_role("textbox")
                field.fill(text)
                field.focus()
                clipboard.keyboard.press("ControlOrMeta+a")
                clipboard.keyboard.press("ControlOrMeta+c")
                page.bring_to_front()
                page.locator(".monaco-editor .view-lines").click()
                page.keyboard.press("ControlOrMeta+a")
                page.keyboard.press("ControlOrMeta+v")
                page.wait_for_function("text => monaco.editor.getEditors()[0]?.getModel()?.getValue() === text",arg=text,timeout=3000)
            finally:
                clipboard.close()
        return
    page.keyboard.press("Backspace")
    for index,line in enumerate(text.split("\n")):
        if index:
            page.keyboard.press("Enter")
        if line:
            page.keyboard.insert_text(line)


def fill_name(page,name):
    field=page.get_by_placeholder("Enter filename (e.g., my_model.ldr)")
    label=page.get_by_text(re.compile("^Current file:")).first.inner_text()
    suggested=label.removeprefix("Current file:").strip().removesuffix(" *")
    expect(field).to_have_value(suggested)
    field.clear()
    expect(field).to_have_value("")
    field.fill(name)
    expect(field).to_have_value(name)


def submit_name(page,name):
    fill_name(page,name)
    button(page,"OK").click()


def save_response(response):
    return response.url.endswith("/api/save") and response.request.method=="POST"


def confirm_save(page,name):
    fill_name(page,name)
    # Observe the request triggered by confirmation. Preparing the name is a
    # separate user action and must not consume the response timeout.
    with page.expect_response(save_response, timeout=60000) as response:
        button(page,"OK").click()
    return response.value


def save_named(page,name):
    button(page,"Save As").click()
    return confirm_save(page,name)


def reopen(page,name,evidence):
    with page.context.browser.new_context(base_url=page.url,viewport=page.viewport_size) as context:
        new=context.new_page()
        new.goto(page.url)
        ready(new)
        options=new.get_by_role("combobox").locator("option").all_text_contents()
        save(evidence/"picker.json",{"name":name,"options":options,"listed":listed(name,options)})
        if name in options:
            choose_scene(new,name)
            new.wait_for_load_state("networkidle")
            # Wait for the selected file to reach Monaco even when the network is idle.
            # Keep the actual editor contents if the deadline expires.
            deadline=monotonic()+5
            actual_file=disk(new,name)
            source=current_source(new)
            while monotonic()<deadline and (source is None or not compare(actual_file,source.encode())["matches"]):
                new.wait_for_timeout(60)
                source=current_source(new)
            check(isinstance(source,str),"The reopened document has no editor model")
            (evidence/"reopened-source.ldr").write_bytes(source.encode())
        capture(new,evidence,"reopened")
        return name in options


def record_write(page,folder,source_name,original,expected,destination,response):
    (folder/"source.ldr").write_bytes(original)
    (folder/"expected.ldr").write_bytes(expected)
    post=response.request.post_data_json
    posted=post["content"].encode()
    (folder/"posted.ldr").write_bytes(posted)
    save(folder/"write.json",{"status":response.status,"name":destination,"posted_to":post["filename"],
                              "source":source_name,"original_sha256":digest(original)})
    check(response.ok, f"Write returned {response.status}")
    served=disk(page,destination)
    (folder/"served.ldr").write_bytes(served)
    after=disk(page,source_name)
    (folder/"original-after.ldr").write_bytes(after)
    verdict=compare(expected,served,destination)
    save(folder/"comparison.json",verdict)
    discoverable=reopen(page,destination,folder)
    check(post["filename"].split("/")[-1]==destination,"Wrong write destination")
    check(posted==served,"Server bytes differ from posted content")
    check(after==original,"Source was overwritten by Save As")
    check(discoverable,f"{destination} absent from fresh picker")
    check(verdict["matches"],f"Ordered file difference: {verdict}")
    reopened=(folder/"reopened-source.ldr").read_bytes()
    reopened_verdict=compare(expected,reopened,destination)
    # The editor can normalize a filename on Save As. Compare the document Name from disk.
    check(reopened_verdict["matches"],f"Reopened source differs: {reopened_verdict}")


def rotate_x_expected(source, actual):
    """One selected part can move about its geometry pivot. Validate rotation separately."""
    a,b=records(source),records(actual)
    old=[s for s in a if s.startswith("1 ")]
    new=[s for s in b if s.startswith("1 ")]
    check(len(old)==len(new),"Viewport edit changed piece count")
    changes=[i for i,(x,y) in enumerate(zip(old,new)) if x.split()!=y.split()]
    check(len(changes)==1,"Expected exactly one rotated part")
    index=changes[0]
    x,y=old[index],new[index]
    left,right=x.split(),y.split()
    check(left[:2]==right[:2] and left[14:]==right[14:],"Rotated wrong part or colour")
    # Positive X in the viewer corresponds to -90 degrees about the LDraw X axis.
    m=list(map(float,left[5:14]))
    target=m[:3]+m[6:9]+[-v for v in m[3:6]]
    check(all(abs(float(v)-t)<1e-5 for v,t in zip(right[5:14],target)), "Unexpected rotation axis")
    source_indices=[i for i,line in enumerate(a) if line.startswith("1 ")]
    a[source_indices[index]] = y
    return "\n".join(a).encode()


def document(page,folder,variant):
    params=variant["params"]
    mode=params["mode"]
    src="default.ldr" if mode=="name" else "CAR.ldr"
    original=disk(page,src)
    expected=original
    suffix=params.get("ext",".ldr")
    typed=unique(suffix)
    if params.get("space"):
        typed="test copy "+typed
    dest=typed if suffix else typed+".ldr"
    times={}
    start=monotonic()
    if mode=="transition":
        # Reproduce opening a *previously saved* copy before switching to it from starter.
        choose_scene(page,src)
        count(page,"Pieces",64)
        code_line(page,"4315.DAT")
        page.wait_for_load_state("networkidle")
        src=unique()
        check(save_named(page,src).ok,"Setup car copy failed")
        original=expected=disk(page,src)
        page.reload()
        ready(page)
        check(compare(b"\n".join(r for r in disk(page,"CAR.ldr").splitlines() if r.startswith(b"1 ")),
                      b"\n".join(r for r in original.splitlines() if r.startswith(b"1 ")))["matches"],
              "Setup copy does not contain the reference car")
        timing=params["timing"]
        # Capture UI state inside the event that actually opens the naming dialog.
        page.evaluate("""() => {
          window.uatSaveClick=null;
          window.uatTransition=[];
          const mark=(action, value)=>window.uatTransition.push({action,time:performance.now(),value});
          const status=document.querySelector('.status-display');
          new MutationObserver(()=>mark('counts',status.innerText)).observe(status,{subtree:true,childList:true,characterData:true});
          const observeEditor=editor=>{
            const changed=()=>{
              const model=editor.getModel();
              if(model) mark('source',{length:model.getValueLength(),firstPart:model.getValue().split('\\n').find(x=>x.startsWith('1 '))});
            };
            editor.onDidChangeModel(changed);
            editor.onDidChangeModelContent(changed);
          };
          window.monaco.editor.getEditors().forEach(observeEditor);
          window.monaco.editor.onDidCreateEditor(observeEditor);
          document.querySelector('select').addEventListener('change',e=>mark('picker',e.target.value),true);
          document.addEventListener('click', e=>{
          if(e.target.closest('button')?.textContent.trim() === 'Save As') {
            window.uatSaveClick={time:performance.now(),picker:document.querySelector('select')?.value,
              counts:document.querySelector('.status-display')?.innerText,
              source:window.monaco?.editor.getEditors()[0]?.getModel()?.getValue()};
          }},true); }""")
        held=[]
        if timing=="barrier":
            page.route("**/scenes/"+src,lambda route: held.append(route),times=1)
        page.get_by_role("combobox").select_option(label=src)
        times["picker_changed"]=monotonic()-start
        if timing=="barrier":
            deadline=monotonic()+5
            while not held and monotonic()<deadline:
                page.wait_for_timeout(20)
            if not held:
                raise Unexercised("Required scene-read barrier never fired")
            times["held"]=monotonic()-start
            enabled=button(page,"Save As").is_enabled()
            times["save_enabled_while_held"]=enabled
            if enabled:
                button(page,"Save As").click()
            if not enabled:
                held[0].continue_()
                times["released"]=monotonic()-start
        if timing in ("count","settled"):
            count(page,"Pieces",64)
            times["first_count"]=monotonic()-start
        if timing=="settled":
            code_line(page,"4315.DAT")
            page.wait_for_load_state("networkidle")
        times["save_click"]=monotonic()-start
        save(folder/"timing.json",times)
        if timing=="barrier" and enabled:
            response=confirm_save(page,typed)
            held[0].continue_()
            times["released"]=monotonic()-start
            save(folder/"timing.json",times)
        else:
            response=save_named(page,typed)
        click=page.evaluate("window.uatSaveClick")
        check(click,"Save As never became actionable")
        (folder/"source-at-click.ldr").write_text(click.pop("source") or "")
        times["page_events"]=page.evaluate("window.uatTransition")
        times["save_event"]=click
        times["write_returned"]=monotonic()-start
        save(folder/"timing.json",times)
    else:
        if src!="default.ldr":
            choose_scene(page,src)
            count(page,"Pieces",64)
            code_line(page,"4315.DAT")
            page.wait_for_load_state("networkidle")
        if mode=="text":
            expected=append_placement(page,original,SECOND)
            count(page,"Pieces",65)
        elif mode=="viewport":
            page.locator(".canvas3d-container canvas").click()
            count(page,"Selected",1)
            button(page,"Rotate").click()
            button(page,"X+90°").click()
            expect(page.get_by_text("Current file: CAR.ldr *",exact=True)).to_be_visible()
            expected=rotate_x_expected(original,current_source(page).encode())
        response=save_named(page,typed)
    record_write(page,folder,src,original,expected,dest,response)


def guards(page,folder,variant):
    mode=variant["params"]["mode"]
    src=unique()
    check(save_named(page,src).ok,"Setup copy failed")
    original=disk(page,src)
    (folder/"before.ldr").write_bytes(original)
    decision={"case":mode}
    if mode in ("blank","cancel"):
        original_listing=page.request.get("/api/scenes").json()
        initial=page.get_by_role("combobox").locator("option").all_text_contents()
        button(page,"Save As").click()
        if mode=="blank":
            page.get_by_placeholder("Enter filename (e.g., my_model.ldr)").clear()
            expect(button(page,"OK")).to_be_disabled()
        button(page,"Cancel").click()
        check(initial==page.get_by_role("combobox").locator("option").all_text_contents(),"Cancel changed scene list")
        check(original_listing==page.request.get("/api/scenes").json(),"Naming dialog changed the disk listing")
    else:
        if mode=="switch-immediate":
            replace_source(page,DEFAULT+"\n"+SECOND)
        else:
            add_second(page)
        editor=current_source(page)
        capture(page,folder,"dirty-before")
        destination=unique()
        target_original=disk(page,"CAR.ldr")
        inject=mode in ("guard-failed-save","save-rejected","saveas-rejected","save-aborted","saveas-aborted")
        incidents=[]
        def fail_write(route):
            incidents.append(route.request.post_data_json["filename"])
            if mode.endswith("aborted"):
                route.abort()
            else:
                route.fulfill(status=503,body="Unavailable")
        if inject:
            page.route("**/api/save",fail_write,times=1)
            alerts=[]
            def alert(dialog):
                alerts.append(dialog.message)
                dialog.accept()
            page.on("dialog",alert)
        switch=mode.startswith(("guard","switch"))
        if switch:
            page.get_by_role("combobox").select_option(label="CAR.ldr")
            modal=page.locator(".modal-content").filter(has_text="Unsaved Changes")
            expect(modal).to_be_visible()
            choice="Cancel" if mode in ("guard-cancel","switch-immediate","switch-settled") else "Don't Save" if mode=="guard-discard" else "Save"
            modal.get_by_role("button",name=choice,exact=True).click()
        else:
            if mode.startswith("saveas"):
                button(page,"Save As").click()
                submit_name(page,destination)
            else:
                button(page,"Save").click()
        if inject:
            deadline=monotonic()+5
            while not alerts and monotonic()<deadline:
                page.wait_for_timeout(20)
            decision.update(fault=incidents,error=alerts)
            save(folder/"decision.json",decision)
            if not incidents:
                raise Unexercised("The selected write never reached the injected fault")
            check(bool(alerts),"Expected observed write error")
            check(disk(page,src)==original and current_source(page)==editor,"Failed write lost or changed work")
            expect(page.get_by_text(f"Current file: {src} *",exact=True)).to_be_visible()
            if mode.startswith("saveas"):
                dest=destination
                check(save_named(page,dest).ok,"Retry failed")
                check(compare(editor.encode(),disk(page,dest),dest)["matches"],"Retry wrote wrong document")
            else:
                check(target_original==disk(page,"CAR.ldr"),"Failed write changed target car")
                if mode=="guard-failed-save":
                    page.get_by_role("combobox").select_option(label="CAR.ldr")
                    retry_button=page.locator(".modal-content").get_by_role("button",name="Save",exact=True)
                else:
                    retry_button=button(page,"Save")
                with page.expect_response(save_response) as resp:
                    retry_button.click()
                if mode=="guard-failed-save":
                    count(page,"Pieces",64)
                check(resp.value.ok and compare(editor.encode(),disk(page,src),src)["matches"],"Retry wrote wrong document")
        elif mode in ("guard-save","guard-discard"):
            count(page,"Pieces",64)
            expected=editor.encode() if mode=="guard-save" else original
            check(compare(expected,disk(page,src),src)["matches"],"Wrong contents after scene switch")
        else:
            check(current_source(page)==editor and disk(page,src)==original,"Cancel lost unsaved source")
    after=disk(page,src)
    if mode in ("blank","cancel"):
        check(after==original,"Name dialog changed original")
    (folder/"after.ldr").write_bytes(after)
    decision["final"]=snapshot(page)
    save(folder/"decision.json",decision)
    capture(page,folder,"final")


def edit(page,folder,variant):
    params=variant["params"]
    mode=params["mode"]
    original=disk(page,"default.ldr")
    second=DEFAULT+"\n"+SECOND
    expected={"empty":"","delete":DEFAULT,"paste":second,"correct-malformed":second,"rapid":second,"undo-redo":second}[mode]
    if mode in ("delete","rapid","correct-malformed"):
        replace_source(page,"1 4 broken" if mode=="correct-malformed" else second+"\n"+SECOND)
    replace_source(page,expected,paste=mode=="paste")
    if mode=="undo-redo":
        page.keyboard.press("ControlOrMeta+z")
        page.keyboard.press("ControlOrMeta+Shift+z")
    if params["timing"]=="settled":
        page.wait_for_timeout(2150)
    (folder/"intended-edit.ldr").write_text(expected)
    (folder/"editor-at-save.ldr").write_text(current_source(page) or "")
    check(current_source(page)==expected,"Visible editor differs from intended edit")
    name=unique()
    response=save_named(page,name)
    record_write(page,folder,"default.ldr",original,expected.encode(),name,response)
