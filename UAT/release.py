"""Aggregate complete profile bundles against a single candidate and the findings backlog."""
from argparse import ArgumentParser
from pathlib import Path
import re

from catalogue import CATALOGUE, ROOT, read, save
from review import require, verify


def aggregate(paths, trusted, backlog):
    profiles = set(read(trusted)["profiles"])-{"legacy"}
    reports = {}
    builds, assets = set(), set()
    for path in paths:
        profile = read(path/"plan.json")["profile"]
        require(profile in profiles and profile not in reports,"Unexpected or duplicate profile: "+profile)
        result = verify(path,profile,trusted)
        reports[profile] = result
        builds.add(result["target_build"])
        assets.update(result["fingerprints"])
    require(len(builds)==1 and len(assets)<=1,"Different candidates supplied")
    entries = re.findall(r"(?m)^## (UAT-\d+) · ([^\n]+)\n\n\*\*([^*]+)\*\*",backlog.read_text())
    require({"UAT-003","UAT-004","UAT-005"} <= {k for k,_,_ in entries},"Incomplete findings backlog")
    unresolved = {k:status for k,_,status in entries if status!="Closed"}
    return {"candidate":builds.pop(),"fingerprints":sorted(assets),"missing_profiles":sorted(profiles-reports.keys()),
            "open_findings":unresolved,"profiles":reports,
            "qualified":bool(assets) and set(reports)==profiles and not unresolved and all(r["satisfied"] for r in reports.values())}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path,nargs="+")
    parser.add_argument("--catalogue",type=Path,default=CATALOGUE)
    parser.add_argument("--backlog",type=Path,default=ROOT/"UAT/backlog.md")
    parser.add_argument("--json",type=Path,required=True)
    parser.add_argument("--exceptions",type=Path,help="JSON list of scoped claims, owners and reasons")
    args = parser.parse_args()
    report = aggregate(args.runs,args.catalogue,args.backlog)
    exceptions=read(args.exceptions) if args.exceptions else []
    require(isinstance(exceptions,list) and all(isinstance(e,dict) and all(isinstance(e.get(k),str) and e[k].strip() for k in ("owner","reason","claim")) for e in exceptions),"Each scope exception needs an owner, reason and affected claim")
    report["scope_exceptions"]=exceptions
    save(args.json,report)
    print("Qualified:",report["qualified"],"Missing profiles:",report["missing_profiles"],"Open findings:",report["open_findings"])
    raise SystemExit(0 if report["qualified"] else 1)
