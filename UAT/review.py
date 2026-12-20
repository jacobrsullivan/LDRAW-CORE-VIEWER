"""Offline verification, operator observations and release reports for viewer UAT."""
import argparse
from collections import Counter
import fnmatch
import re
import json
from math import ceil
from statistics import median
from pathlib import Path
import shutil
import sys
from uuid import uuid4
from PIL import Image

from catalogue import CATALOGUE, catalogue, confined, digest, expand, file_hash, read, save, utc
from document_oracle import compare
from legacy_review import verify as legacy_verify


def require(value,reason):
    if not value:
        raise ValueError(reason)


def verify_files(folder, manifest):
    for name, fingerprint in manifest.items():
        path=confined(folder,name)
        require(path.is_file() and file_hash(path)==fingerprint,f"Artifact missing or damaged: {name}")
        if path.suffix.lower()==".png":
            with Image.open(path) as image:
                require(image.format=="PNG" and min(image.size)>0,f"Invalid screenshot: {name}")
                image.verify()
            with Image.open(path) as decoded:
                decoded.load()


def roles_present(names,variant):
    for role in variant["roles"]:
        require(any(fnmatch.fnmatchcase(n,role) and n.count("/")==role.count("/") for n in names),f"{variant['key']}: missing evidence role {role}")


def verify_document(folder, variant=None, run=None):
    write=read(folder/"write.json")
    src=(folder/"source.ldr").read_bytes()
    expected=(folder/"expected.ldr").read_bytes()
    served=(folder/"served.ldr").read_bytes()
    require(digest(src)==write["original_sha256"],"Source digest mismatch")
    if variant and run:
        mode=variant["params"].get("mode")
        fixture=next((f for f in variant["fixtures"] if f.split("/")[-1]==write["source"]),None)
        if fixture:
            require((run/"snapshot"/fixture).read_bytes()==src,"Wrong original fixture in document evidence")
        if mode in ("copy","name","transition"):
            require(src==expected,"Unexpected change to intended source")
        if mode=="transition":
            car=(run/"snapshot/public/scenes/CAR.ldr").read_bytes()
            parts=lambda data: b"\n".join(line for line in data.splitlines() if line.startswith(b"1 "))
            require(compare(parts(car),parts(src))["matches"],"Wrong transition control document")
        if mode=="text":
            added=b"1 1 90 0 0 1 0 0 0 1 0 0 0 1 3001.dat"
            separator = b"" if not src or src.endswith((b"\r", b"\n")) else b"\n"
            require(expected==src+separator+added,"Wrong intended car edit")
    verdict=compare(expected,served,write["name"])
    require(verdict["matches"] and verdict==read(folder/"comparison.json"),"Ordered document comparison failed")
    require((folder/"posted.ldr").read_bytes()==served,"Posted and served bytes differ")
    require((folder/"original-after.ldr").read_bytes()==src,"Source overwritten")
    require(200<=write["status"]<300 and write["posted_to"].split("/")[-1]==write["name"],"Wrong write destination")
    picker=read(folder/"picker.json")
    require(picker["name"]==write["name"] and picker["name"] in picker["options"],"Fresh picker lacks destination")
    require(compare(expected,(folder/"reopened-source.ldr").read_bytes(),write["name"])["matches"],"Reopened content mismatch")


def verify_outcome(folder, variant, manifest):
    key=variant["key"]
    executor=variant["executor"]
    if executor=="guards":
        decision=read(folder/"decision.json")
        require(decision["case"]==variant["params"]["mode"] and decision["final"]["picker"],"Wrong modal decision")
        if key in ("cancel","blank","guard-cancel","guard-discard"):
            require((folder/"before.ldr").read_bytes()==(folder/"after.ldr").read_bytes(),"Guard changed original bytes")
        if key.endswith(("aborted","rejected")) or key=="guard-failed-save":
            require(decision.get("fault") and decision.get("error"),"Missing controlled write fault")
    if executor=="overlap":
        timeline=read(folder/"timeline.json")
        require(timeline and timeline[-1]["event"]=="read persisted bytes"
                and timeline==sorted(timeline,key=lambda step:step["seconds"]),"Missing or reordered overlap steps")
    if executor=="fault":
        require(read(folder/"fault.json").get("trigger"),"Declared dependency fault never fired")
    if "undo-boundary.json" in variant["roles"]:
        undo=read(folder/"undo-boundary.json")
        original=undo["b_before_undo"]
        require(undo["a_after_undo"]!=original and undo["a_after_redo"]==original,"Same-file Undo or Redo failed")
        require(undo["b_after_undo"]==undo["b_after_save"]==original,"Undo crossed a file boundary")
        require(undo["file_a"]!=undo["file_b"] and undo["b_save_request"]=={
            "filename":"scenes/"+undo["file_b"],"content":original},"Undo saved to the wrong file")
    if "first-reopen/reopened-source.ldr" in variant["roles"]:
        for stage, saved, count in (("first-reopen","first-write.ldr",2),("second-reopen","after.ldr",3)):
            reopened=(folder/stage/"reopened-source.ldr").read_bytes()
            require(compare((folder/saved).read_bytes(),reopened)["matches"],"Reopened stage differs from its saved source")
            require(sum(line.startswith(b"1 ") for line in reopened.splitlines())==count,"Wrong stage reopened")
    if "starter-save.json" in variant["roles"]:
        recovery=read(folder/"starter-save.json")
        original=recovery["original"]
        require(recovery["ordinary_save_disabled"] and not recovery["attempted_writes"],"Save attempted on unread starter")
        require(recovery["after_ordinary_save"]==recovery["reopened"]==original,"Unread starter was overwritten")
        require(200<=recovery["retry_status"]<300 and 200<=recovery["save_status"]<300,"Starter recovery failed")
        require(recovery["recovered_write"]=={"filename":"scenes/default.ldr","content":original}
                and recovery["after_recovered_save"]==original,"Recovered Save changed the starter")
        require(recovery["intended_edit"]!=original and recovery["reopened_edit"]==recovery["intended_edit"],
                "Recovered starter edit failed to persist")
    if executor=="interaction" and "transform.json" in manifest:
        def parts(name):
            return b"\n".join(line for line in (folder/name).read_bytes().splitlines() if line.startswith(b"1 "))
        result=compare(parts("expected.ldr"),parts("editor-after.ldr"))
        require(result["matches"] and result==read(folder/"transform.json"),"Wrong editor transform")
    if executor=="performance":
        metrics=read(folder/"metrics.json")
        require({"starter_usable","first_complete_frame_observed","edit_to_count","save_to_reopen"}<=metrics["seconds"].keys()
                and len(metrics["switch_cycle_seconds"])==3,"Incomplete performance measurements")
        require(metrics["saved_sha256"]==file_hash(folder/"served.ldr") and read(folder/"integrity.json")["matches"],
                "Performance run lost persisted data")
    if key=="persistence" or executor in ("deployed","product","package"):
        expected=[b"1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat",b"1 1 90 0 0 1 0 0 0 1 0 0 0 1 3001.dat"]
        for name in (n for n in manifest if fnmatch.fnmatchcase(Path(n).name,"uat-*.ldr")):
            lines=(folder/name).read_bytes().splitlines()
            require([line for line in lines if line.startswith(b"1 ")]==expected
                    and ("0 Name: "+Path(name).name).encode() in lines,"Persisted smoke model differs")
        if executor=="package" and key!="dev-parity":
            archive=next(n for n in manifest if n.endswith(".tgz"))
            require(read(folder/"environment.json")["tarball_sha256"]==manifest[archive],"Installed tarball identity differs")


def observe(run,attempt,variant,action):
    require(re.fullmatch(r"[0-9a-f]{32}",attempt),"Invalid attempt ID")
    folder=confined(run,"attempts/"+attempt)
    result=read(folder/"result.json")
    plan=read(run/"plan.json")
    require(result["cell"] in {c["id"] for c in plan["cells"]},"Unknown cell")
    require(action.reviewer.strip() and action.note.strip(),"Reviewer and observations required")
    require(action.build==result["target_build"],"Observation candidate differs from attempt")
    obsdir=run/"observations"/attempt
    dest=obsdir/uuid4().hex
    inputs=[Path(p).resolve(strict=True) for p in action.evidence]
    names=[p.name for p in inputs]
    require(len(set(names))==len(names) and "observation.json" not in names,"Duplicate or reserved evidence name")
    if action.verdict=="PASS" and variant["executor"]=="guided":
        roles_present(names,variant)
        require(re.fullmatch(r"[0-9a-f]{64}",action.fingerprint or ""),"Operator must identify actual tested candidate digest")
    elif action.verdict=="PASS":
        require(result["status"]=="PASS","Automated failure requires a new passing attempt")
    dest.mkdir(parents=True,exist_ok=False)
    for path in inputs:
        shutil.copyfile(path,dest/path.name)
    obs={"schema":2,"attempt":attempt,"cell":result["cell"],"target_build":action.build,
         "fingerprint":action.fingerprint or result.get("target",{}).get("digest"),
         "result_sha256":file_hash(folder/"result.json"),"utc":utc(),"reviewer":action.reviewer,
         "verdict":action.verdict,"note":action.note,"findings":action.finding,
         "artifacts":{name:file_hash(dest/name) for name in names}}
    save(dest/"observation.json",obs)
    print(dest)


def verify(run,strict=None,trusted=CATALOGUE):
    plan=read(run/"plan.json")
    summary=read(run/"summary.json")
    require(plan["schema"]==summary["schema"]==2 and summary["run"]==plan["run"],"Run identity mismatch")
    require(summary["plan_sha256"]==file_hash(run/"plan.json"),"Changed plan")
    require(file_hash(trusted)==plan["catalogue_sha256"]==file_hash(run/"scenarios.v2.json"),"Catalogue identity mismatch")
    variants=catalogue(trusted,validate_fixtures=False)
    selection=plan["selection"]
    expected=expand(variants,plan["profile"],**selection)
    require(expected==plan["cells"],"Planned cells differ from independent catalogue expansion")
    if strict:
        require(strict==plan["profile"],"Profile differs from requested release profile")
        require(expected==expand(variants,strict),"Subset cannot qualify the complete profile")
    preflight=summary.get("preflight",{})
    required_checks={"pr":{"product-tests","type-build","harness-tests"},"commissioning":{"harness-tests"}}.get(plan["profile"],set())
    checks_ok=required_checks<=preflight.keys()
    for check in preflight.values():
        require(file_hash(confined(run,check["log"]))==check["sha256"],"Damaged preflight log")
        checks_ok=checks_ok and check["exit"]==0
    required_fixtures={f for c in expected for f in variants[c["variant"]]["fixtures"]}
    require(required_fixtures==set(plan["fixtures"]),"Incomplete fixture provenance")
    require(all(read(trusted)["fixture_sha256"].get(f)==h for f,h in plan["fixtures"].items()),"Fixture differs from trusted catalogue")
    require({"UAT/catalogue.py","UAT/review.py","UAT/run.py","UAT/document_oracle.py"} <= plan["harness"].keys(),"Missing harness provenance")
    verify_files(run/"snapshot",plan["fixtures"]|plan["harness"])
    by_id={c["id"]:c for c in expected}
    latest={}
    ids=set()
    fingerprints=set()
    history=[]
    for item in summary["attempts"]:
        cell=item["cell"]
        require(cell in by_id and item["id"] not in ids,"Duplicate attempt or unknown cell")
        require(re.fullmatch(r"[0-9a-f]{32}",item["id"]),"Invalid attempt ID")
        ids.add(item["id"])
        folder=confined(run,"attempts/"+item["id"])
        require(file_hash(folder/"result.json")==item["result_sha256"],"Damaged result record")
        result=read(folder/"result.json")
        v=variants[by_id[cell]["variant"]]
        require(result["schema"]==2 and result["id"]==item["id"] and result["cell"]==cell and result["variant"]==v["key"],"Misattributed attempt")
        require(result["target_build"]==plan["target_build"],"Candidate label mismatch")
        require(result["fixtures"]=={f:plan["fixtures"][f] for f in v["fixtures"]},"Fixture identity mismatch")
        require(file_hash(folder/"manifest.json")==result["manifest_sha256"],"Manifest mismatch")
        manifest=read(folder/"manifest.json")
        verify_files(folder,manifest)
        status=result["status"]
        require(status in ("PASS","FAIL","BLOCKED","NOT RUN") and status==item["status"],"Invalid attempt status")
        if result.get("target"):
            target=result["target"]
            require(target["assets"] and all(re.fullmatch(r"[0-9a-f]{64}",h) for h in target["assets"].values())
                    and target["digest"]==digest(json.dumps(target["assets"],sort_keys=True).encode()),"Invalid target asset manifest")
            fingerprints.add(target["digest"])
        if status=="PASS":
            require(result.get("target",{}).get("digest"),"Passing attempt lacks candidate fingerprint")
            require(v["assertions"]==result["assertions"],"Missing named assertion")
            roles_present(manifest,v)
            verify_outcome(folder,v,manifest)
            if "comparison.json" in v["roles"]:
                verify_document(folder,v,run)
        review_state="PENDING REVIEW" if status=="PASS" and v["review"] else status
        obsfiles=list((run/"observations"/item["id"]).glob("*/observation.json"))
        observations=[]
        for p in obsfiles:
            ob=read(p)
            require(ob["result_sha256"]==item["result_sha256"] and ob["target_build"]==plan["target_build"]
                    and ob["cell"]==cell and ob["attempt"]==item["id"],"Stale operator observation")
            require(ob["reviewer"].strip() and ob["note"].strip() and ob["verdict"] in ("PASS","FAIL","BLOCKED"),"Invalid review")
            verify_files(p.parent,ob["artifacts"])
            if ob["verdict"]=="PASS":
                if v["executor"]=="guided":
                    roles_present(ob["artifacts"],v)
                    require(re.fullmatch(r"[0-9a-f]{64}",ob["fingerprint"] or ""),"Missing reviewed target")
                    fingerprints.add(ob["fingerprint"])
                else:
                    require(status=="PASS" and ob["fingerprint"]==result["target"]["digest"],"Reviewed build mismatch")
            observations.append(ob)
        if observations:
            review_state=max(observations,key=lambda o:o["utc"])["verdict"]
        entry={"cell":cell,"variant":v["key"],"attempt":item["id"],"execution":status,"outcome":review_state,
               "reason":result.get("reason",""),"findings":sorted(set(v["findings"]).union(*(o["findings"] for o in observations))),"observations":observations}
        history.append(entry)
        latest[cell]=entry
    require(len(fingerprints)<=1,"Multiple candidate asset fingerprints")
    rows=[latest.get(c["id"],{"cell":c["id"],"variant":c["variant"],"attempt":None,"execution":"NOT RUN",
                              "outcome":"NOT RUN","reason":"Missing attempt","findings":variants[c["variant"]]["findings"]})
          for c in expected]
    for row in rows:
        v=variants[row["variant"]]
        row.update(task=v["action"],acceptance=v["outcome"],target=by_id[row["cell"]]["target"],
                   browser=by_id[row["cell"]]["browser"],width=by_id[row["cell"]]["width"])
    if plan["profile"]=="commissioning":
        for row in rows:
            failures=[r for r in history if r["cell"]==row["cell"] and r["execution"]=="FAIL"]
            if failures:
                row["outcome"]="FAIL"
                row["reason"]="Commissioning recorded a failure in attempt "+failures[0]["attempt"]
    orphans={p.parent.name for p in (run/"attempts").glob("*/result.json")}-ids
    resolved=[]
    for ident in sorted(orphans):
        old=read(confined(run,"attempts/"+ident+"/result.json"))
        later=latest.get(old.get("cell"))
        if old.get("status")=="INCOMPLETE" and later:
            replacement=read(run/"attempts"/later["attempt"]/"result.json")
            if replacement["started"]>=old["started"]:
                resolved.append(ident)
    orphans-=set(resolved)
    metrics={}
    for row in rows:
        if plan["profile"]=="performance" and row["attempt"] and (run/"attempts"/row["attempt"]/"metrics.json").is_file():
            samples=read(run/"attempts"/row["attempt"]/"metrics.json")
            if samples["switch_cycle_seconds"]:
                metrics.setdefault(row["variant"]+"/switch_transform_cycle",[]).extend(samples["switch_cycle_seconds"])
            for label,seconds in samples["seconds"].items():
                metrics.setdefault(row["variant"]+"/"+label,[]).append(seconds)
    stats={k:{"n":len(vals),"median":median(vals),"p95_nearest_rank":sorted(vals)[ceil(.95*len(vals))-1]}
           for k,vals in metrics.items()}
    statuses=("PASS","FAIL","BLOCKED","NOT RUN","PENDING REVIEW")
    return {"schema":2,"integrity":"verified","preflight_satisfied":checks_ok,"metrics_seconds":stats,"recovered_interruptions":resolved,"run":plan["run"],"target_build":plan["target_build"],"fingerprints":sorted(fingerprints),"profile":plan["profile"],
            "required":len(rows),"counts":{s:sum(r["outcome"]==s for r in rows) for s in statuses},
            "execution_counts":{s:sum(r["execution"]==s for r in rows) for s in statuses[:-1]},"rows":rows,
            "interrupted":sorted(orphans),"history":history,"satisfied":all(r["outcome"]=="PASS" for r in rows) and not orphans and checks_ok}


def report_md(report,path):
    rows=["# Viewer acceptance results","",f"Candidate `{report['target_build']}` · Run `{report['run']}`","",
          f"Profile **{report['profile']}** · {report['required']} required cells · {report['counts']}","",
          "| Cell | Attempt | Execution | Review outcome | Findings |","| --- | --- | --- | --- | --- |"]
    for r in report["rows"]:
        rows.append(f"| {r['cell']} | {r['attempt'] or '—'} | {r['execution']} | {r['outcome']} | {', '.join(r['findings'])} |")
    if report["metrics_seconds"]:
        rows+=["","## Performance samples","", "| Task | Samples | Median seconds | p95 seconds |","| --- | ---: | ---: | ---: |"]
        for task,stat in sorted(report["metrics_seconds"].items()):
            rows.append(f"| {task} | {stat['n']} | {stat['median']:.3f} | {stat['p95_nearest_rank']:.3f} |")
    rows+=["","## Retest history",""]
    for r in report["history"]:
        rows.append(f"- `{r['attempt']}` {r['cell']} · {r['outcome']}")
    path.write_text("\n".join(rows)+"\n")


def main():
    if len(sys.argv)>1 and sys.argv[1]=="record":
        parser=argparse.ArgumentParser()
        parser.add_argument("run",type=Path)
        parser.add_argument("attempt")
        parser.add_argument("verdict",choices=["PASS","FAIL","BLOCKED"])
        for key in ("reviewer","build","note"):
            parser.add_argument("--"+key,required=True)
        parser.add_argument("--fingerprint")
        parser.add_argument("--finding",action="append",default=[])
        parser.add_argument("--evidence",action="append",default=[])
        args=parser.parse_args(sys.argv[2:])
        result=read(confined(args.run,"attempts/"+args.attempt)/"result.json")
        observe(args.run,args.attempt,catalogue()[result["variant"]],args)
        return 0
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("--require-profile")
    parser.add_argument("--catalogue",type=Path,default=CATALOGUE,help="Independent trusted catalogue")
    parser.add_argument("--report-markdown",type=Path)
    parser.add_argument("--json",type=Path)
    args=parser.parse_args()
    if read(args.run/"summary.json").get("schema")!=2:
        require(not args.require_profile,"Legacy evidence cannot qualify a v2 profile")
        print("Legacy evidence")
        legacy_verify(args.run.resolve())
        return 0
    report=verify(args.run,args.require_profile,args.catalogue)
    if args.report_markdown:
        report_md(report,args.report_markdown)
    if args.json:
        save(args.json,report)
    print(report["profile"],report["required"],"required",report["counts"],"interrupted:",len(report["interrupted"]))
    if args.require_profile and not report["satisfied"]:
        for row in report["rows"]:
            if row["outcome"]!="PASS":
                print(row["cell"],row["outcome"],row["reason"].split("\n")[0])
        return 1
    return 0


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (ValueError,OSError,KeyError,TypeError) as exc:
        sys.exit(f"Invalid evidence: {exc}")
