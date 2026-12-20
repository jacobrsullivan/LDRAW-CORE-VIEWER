"""Plan and execute viewer acceptance profiles. Run from the repository root."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack, nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from cards import steps
from catalogue import CATALOGUE, ROOT, RUNS, catalogue, digest, expand, file_hash, read, save, utc
from document_journeys import document, edit, guards
from extended import fault, overlap, performance
from installed import package_case
from interaction import interact
from journeys import CASES, Unexercised, capture, dirty_switch, persistence, ready
from targets import build, environment, fingerprint, local_cell


def worksheet(folder,cell,variant,build_label):
    lines=[f"# {cell['variant']}", "",f"Candidate `{build_label}`", "",f"Cell `{cell['id']}`","",
           "## Setup","",variant["setup"],"", "## Task","",variant["action"],"",
           *(f"{i}. {step}" for i,step in enumerate(steps(variant["key"]),1)), "",
           "## Acceptance","",variant["outcome"],"", "## Evidence","",", ".join(variant["roles"]),"",
           "Record the actual browser product, viewport, input, candidate fingerprint, steps and observations. "
           "Attach the named evidence roles using review.py record. Include any finding IDs.",""]
    (folder/"instructions.md").write_text("\n".join(lines))


def renderer(page):
    return page.evaluate("""() => { const canvas=document.querySelector('.canvas3d-container canvas');
        const gl=canvas?.getContext('webgl2'); if (!gl) return null;
        const info=gl.getExtension('WEBGL_debug_renderer_info');
        return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER); }""")


def browser_case(pw,cell,variant,folder,url,headed,local,diagnostics):
    engine=cell["browser"]
    launcher=pw.firefox if engine=="firefox" else pw.chromium
    options={"headless":not headed}
    if engine in ("msedge","chrome"):
        options["channel"]=engine
    with launcher.launch(**options) as browser:
        diagnostics["browser_version"]=browser.version
        with browser.new_context(base_url=url,viewport={"width":cell["width"],"height":cell["height"]}) as context:
            if local:
                context.tracing.start(screenshots=True,snapshots=True,sources=False)
            page=context.new_page()
            page.set_default_timeout(12000)
            page.set_default_navigation_timeout(20000)
            errors=[]
            responses=[]
            start=monotonic()
            def response_event(response):
                path=urlsplit(response.url).path
                if urlsplit(response.url).netloc==urlsplit(url).netloc and path.startswith(("/api/","/scenes/")):
                    responses.append({"seconds":round(monotonic()-start,4),"method":response.request.method,
                                      "path":path,"status":response.status})
                elif "monaco-editor@" in path and path.endswith("loader.js"):
                    diagnostics["monaco_loader"]=urlsplit(response.url).hostname+path
            page.on("response",response_event)
            page.on("pageerror",lambda error:errors.append(str(error)[:500]))
            expect.set_options(timeout=10000)
            def action_event(source, action):
                with (folder/"steps.jsonl").open("a") as stream:
                    print(json.dumps({"seconds":round(monotonic()-start,4),**action}),file=stream)
            page.expose_binding("uatRecordAction",action_event)
            page.add_init_script("""document.addEventListener('click', event=>{
              const el=event.target.closest('button, select, canvas');
              if(el) window.uatRecordAction({action:'click',control:el.tagName==='BUTTON'?el.innerText:el.tagName});
            },true);""")
            try:
                executor=variant["executor"]
                if executor not in ("fault","performance"):
                    page.goto(url,wait_until="domcontentloaded")
                    ready(page)
                else:
                    # Supply the origin without booting the healthy app before fault injection.
                    origin_path="/api/scenes" if variant["key"]=="fault-starter" else "/scenes/default.ldr"
                    page.goto(url+origin_path,wait_until="commit")
                diagnostics["ready_seconds"]=round(monotonic()-start,4)
                if executor not in ("fault","performance"):
                    diagnostics["renderer"]=renderer(page)
                if executor=="legacy":
                    CASES[variant["key"]](page,folder)
                elif executor=="product":
                    dirty_switch(page,folder)
                    persistence(page,folder)
                elif executor=="deployed":
                    persistence(page,folder)
                else:
                    handlers={"document":document,"guards":guards,"edit":edit,"overlap":overlap,
                              "performance":performance,"fault":fault,"interaction":interact}
                    handlers[executor](page,folder,variant)
                if errors and executor!="fault":
                    raise AssertionError(f"Uncaught browser error: {errors[0]}")
            except Exception:
                if not page.is_closed():
                    try:
                        capture(page,folder,"failure")
                    except Exception as exc:
                        diagnostics["capture_error"]=str(exc)
                if local:
                    context.tracing.stop(path=folder/"failure-trace.zip")
                raise
            finally:
                if not diagnostics.get("renderer") and not page.is_closed():
                    try:
                        diagnostics["renderer"]=renderer(page)
                    except Exception:
                        diagnostics["renderer"]=None
                save(folder/"network.json",responses)
                diagnostics["page_errors"]=errors


def execute(cell,variant,run,dist,args,plan,setup_error=None):
    ident=uuid4().hex
    folder=run/"attempts"/ident
    folder.mkdir(parents=True,exist_ok=False)
    result={"schema":2,"id":ident,"cell":cell["id"],"variant":variant["key"],"started":utc(),
            "target_build":plan["target_build"],"fixtures":{f:plan["fixtures"][f] for f in variant["fixtures"]},
            "assertions":[],"status":"INCOMPLETE","diagnostics":{}}
    save(folder/"result.json",result)
    start=monotonic()
    try:
        if variant["executor"]=="guided":
            worksheet(folder,cell,variant,plan["target_build"])
            result.update(status="NOT RUN",reason="Operator worksheet issued")
        elif setup_error:
            result.update(status="BLOCKED",reason=setup_error)
        elif cell["profile"]=="deployed" and not args.url:
            worksheet(folder,cell,variant,plan["target_build"])
            result.update(status="BLOCKED",reason="Designated writable origin required")
        elif cell["variant"]=="fault-starter" and args.url:
            result.update(status="BLOCKED",reason="Starter overwrite regression requires a disposable local scene directory")
        else:
            if variant["executor"]=="package":
                package_case(cell,variant,folder,dist,plan,result)
            else:
                target=nullcontext(args.url.rstrip("/")) if args.url else local_cell(dist,folder/"server.log")
                with target as url:
                    result["target"]=fingerprint(url)
                    result["entry_point"]=url if args.url else "disposable local production server"
                    with sync_playwright() as pw:
                        browser_case(pw,cell,variant,folder,url,args.headed,not args.url,result["diagnostics"])
            for role in variant["roles"]:
                if not list(folder.glob(role)):
                    raise RuntimeError("Missing required evidence role: "+role)
            result.update(status="PASS",assertions=variant["assertions"])
    except Exception as exc:
        result["status"]="FAIL" if result.get("target") and not isinstance(exc,Unexercised) else "BLOCKED"
        if isinstance(exc,Unexercised):
            result["diagnostics"]["trigger_exercised"]=False
        result["reason"]=str(exc)
        if "Executable doesn't exist" in str(exc) or "distribution" in str(exc) and "not found" in str(exc):
            result["status"]="BLOCKED"
    result.update(finished=utc(),seconds=round(monotonic()-start,3))
    artifacts={p.relative_to(folder).as_posix():file_hash(p) for p in sorted(folder.rglob("*")) if p.is_file() and p!=folder/"result.json"}
    save(folder/"manifest.json",artifacts)
    result["manifest_sha256"]=file_hash(folder/"manifest.json")
    save(folder/"result.json",result)
    return {"id":ident,"cell":cell["id"],"status":result["status"],"result_sha256":file_hash(folder/"result.json")}


def parse_args():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",choices=read(CATALOGUE)["profiles"])
    parser.add_argument("--case","--subset",action="append",default=[],help="Repeat or comma-separate scenario keys")
    parser.add_argument("--matrix",action="store_true")
    parser.add_argument("--browser",choices=["chromium","firefox","chrome","msedge","safari"])
    parser.add_argument("--width",type=int,choices=[1440,768])
    parser.add_argument("--url")
    parser.add_argument("--target-build")
    parser.add_argument("--headed",action="store_true")
    parser.add_argument("--plan-only",action="store_true")
    parser.add_argument("--jobs",type=int,default=1,choices=range(1,9))
    parser.add_argument("--retry",type=Path,help="Append attempts for selected cells to an existing run")
    args=parser.parse_args()
    args.case=list(dict.fromkeys(k for entry in args.case for k in entry.split(",")))
    if args.url:
        parsed=urlsplit(args.url)
        if parsed.scheme not in ("http","https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("","/") or not args.target_build:
            parser.error("--url requires a bare HTTP(S) origin and --target-build")
    return args


def preflight(run,profile):
    if profile not in ("pr","commissioning"):
        return {}
    with TemporaryDirectory() as out:
        checks={"harness-tests":[sys.executable,"-m","unittest","discover","-s","UAT/tests","-v"]}
        if profile=="pr":
            checks.update({"product-tests":["npm","test"],"type-build":["npm","run","build:full","--","--outDir",out]})
        results={}
        for name,command in checks.items():
            path=run/(name+".log")
            with path.open("w") as log:
                code=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT).returncode
            results[name]={"exit":code,"log":path.name,"sha256":file_hash(path)}
        return results


def main():
    args=parse_args()
    variants=catalogue()
    for key in CASES:
        if variants[key]["executor"]!="legacy":
            raise ValueError(f"Legacy executor mapping missing: {key}")
    env=environment()
    profile=args.profile or "legacy"
    requested={"subset":args.case,"browser":args.browser,"width":args.width,"matrix":args.matrix}
    if args.retry:
        run=args.retry.resolve()
        plan=read(run/"plan.json")
        if file_hash(CATALOGUE)!=plan["catalogue_sha256"] or any(file_hash(ROOT/f)!=h for f,h in plan["harness"].items()):
            raise ValueError("Harness or catalogue changed. Start a fresh run.")
        if args.target_build and args.target_build!=plan["target_build"] or env["source_patch_sha256"]!=plan["environment"]["source_patch_sha256"] or env["git"]!=plan["environment"]["git"]:
            raise ValueError("Candidate changed. Start a fresh run.")
        if (args.url or "").rstrip("/")!=plan.get("origin",""):
            raise ValueError("Retry must use the original origin")
        selected=[c for c in plan["cells"] if (not args.case or c["variant"] in args.case)
                  and (not args.browser or c["browser"]==args.browser) and (not args.width or c["width"]==args.width)]
        if not selected or set(args.case)-{c["variant"] for c in selected}:
            raise ValueError("Unknown retry cells")
        for field in ("lock_sha256","parts_manifest"):
            if env.get(field)!=plan["environment"].get(field):
                raise ValueError(f"Retry environment changed: {field}")
        summary=read(run/"summary.json")
    else:
        selected=expand(variants,profile,**requested)
        run=RUNS/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:8])
        run.mkdir(parents=True)
        fixtures=sorted({f for c in selected for f in variants[c["variant"]]["fixtures"]})
        sources=[*(ROOT/"UAT").glob("*.py"),*(ROOT/"UAT/tests").glob("*.py"),ROOT/"UAT/requirements.txt"]
        harness={str(p.relative_to(ROOT)):file_hash(p) for p in sorted(sources)}
        target=args.target_build or f"local-{env['git'][:8]}-{env['source_patch_sha256'][:12]}"
        plan={"schema":2,"run":run.name,"profile":profile,"selection":requested,"origin":(args.url or "").rstrip("/"),
              "target_build":target,"environment":env,"created":utc(),"catalogue_sha256":file_hash(CATALOGUE),
              "fixtures":{f:file_hash(ROOT/f) for f in fixtures},"harness":harness,"cells":selected}
        shutil.copyfile(CATALOGUE,run/"scenarios.v2.json")
        for f in [*fixtures,*harness]:
            dest=run/"snapshot"/f
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/f,dest)
        save(run/"plan.json",plan)
        summary={"schema":2,"run":run.name,"plan_sha256":file_hash(run/"plan.json"),"attempts":[]}
        save(run/"summary.json",summary)
    print(run,flush=True)
    if args.plan_only:
        for c in selected:
            print(c["id"],variants[c["variant"]]["executor"])
        print(f"{len(selected)} required cells")
        return 0
    import fcntl
    with (run/"run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        summary=read(run/"summary.json")
        if "preflight" not in summary:
            summary["preflight"]=preflight(run,plan["profile"])
            save(run/"summary.json",summary)
        needs_build=any(variants[c["variant"]]["executor"]!="guided" and c["profile"]!="deployed" for c in selected)
        builder=build(run/"build.log") if needs_build and not args.url else nullcontext(None)
        with ExitStack() as stack, ThreadPoolExecutor(max_workers=args.jobs) as pool:
            setup_error=None
            try:
                dist=stack.enter_context(builder)
            except (OSError,subprocess.SubprocessError) as exc:
                dist=None
                setup_error=f"Production build unavailable: {exc}"
            futures={pool.submit(execute,c,variants[c["variant"]],run,dist,args,plan,setup_error):c for c in selected}
            for f in as_completed(futures):
                row=f.result()
                summary["attempts"].append(row)
                save(run/"summary.json",summary)
                print(row["cell"],row["status"],flush=True)
    states={r["status"] for r in summary["attempts"][-len(selected):]}
    if "BLOCKED" in states or "NOT RUN" in states:
        return 2
    return int("FAIL" in states or any(r["exit"] for r in summary["preflight"].values()))


if __name__=="__main__":
    raise SystemExit(main())
