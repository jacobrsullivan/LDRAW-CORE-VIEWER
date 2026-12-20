"""Check the packed CLI and development server using disposable installations."""
import json
from itertools import product
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess
import tarfile
from urllib.parse import quote
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
from catalogue import ROOT, digest, file_hash, save
from journeys import check, choose_scene, code_line, count, persistence, ready
from targets import fingerprint, local_cell, port, serving


def scene_roundtrips(request):
    # Distinct basenames keep the case permutations independent on macOS.
    documents = {}
    for suffix in ("ldr", "dat"):
        for case in product(*[(letter, letter.upper()) for letter in suffix]):
            extension = "".join(case)
            name = f"uat copy #{len(documents)}%.{extension}"
            path = f"scenes/{name}"
            source = f"0 Name: {name}\n0 STEP\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat\n"
            documents[path] = source
    documents["scenes/uat-empty.dat"] = ""
    for path, source in documents.items():
        response = request.post("/api/save", data={"filename": path, "content": source})
        check(response.ok, f"Save of {path} returned HTTP {response.status}")

    listing = request.get("/api/scenes")
    check(listing.ok, f"Scene listing returned HTTP {listing.status}")
    scene_folder = next(folder for folder in listing.json()["children"] if folder["name"] == "scenes")
    listed = {item["path"] for item in scene_folder["children"]}
    fingerprints = {}
    for path, source in documents.items():
        check(path in listed, f"Scene listing omitted {path} or changed its spelling")
        reopened = request.get("/" + quote(path))
        check(reopened.ok and reopened.body() == source.encode(), f"Saved bytes differ for {path}")
        fingerprints[path] = digest(reopened.body())
    return fingerprints


def smoke(url, folder, cell, result, name=None):
    with sync_playwright() as pw, pw.chromium.launch() as browser:
        result["diagnostics"]["browser_version"] = browser.version
        with browser.new_context(base_url=url,viewport={"width":cell["width"],"height":cell["height"]}) as context:
            page = context.new_page()
            page.goto(url)
            ready(page)
            choose_scene(page,"CAR.ldr")
            count(page,"Pieces",64)
            code_line(page,"4315.DAT")
            page.wait_for_load_state("networkidle")
            choose_scene(page,"default.ldr")
            ready(page)
            persistence(page,folder,name)
            if name is not None:
                return scene_roundtrips(context.request)


def package_case(cell, variant, folder, dist, plan, result):
    library = Path(os.environ.get("LDRAW_DIR",ROOT/"ldraw")).resolve()
    log = folder/"server.log"
    def command(args, cwd, check_exit=True, timeout=90):
        with (folder/"commands.txt").open("a") as transcript:
            transcript.write(shlex.join(map(str,args))+"\n")
        p = subprocess.run(args,cwd=cwd,capture_output=True,text=True,timeout=timeout)
        with log.open("a") as stream:
            stream.write(p.stdout+p.stderr+f"\nExit {p.returncode}\n")
        if check_exit:
            p.check_returncode()
        return p
    with TemporaryDirectory(prefix="viewer-uat-install-") as tmp:
        root = Path(tmp)
        stage = root/"stage"
        stage.mkdir()
        if variant["key"] == "dev-parity":
            name = "uat-parity.ldr"
            with local_cell(dist,log) as url:
                result["target"] = fingerprint(url)
                prod = folder/"production"
                prod.mkdir()
                prod_roundtrips = smoke(url,prod,cell,result,name)
            for filename in ("package.json","vite.config.ts","tsconfig.json","tsconfig.app.json","tsconfig.node.json","index.html"):
                shutil.copyfile(ROOT/filename,stage/filename)
            for directory in ("src","public"):
                shutil.copytree(ROOT/directory,stage/directory)
            (stage/"node_modules").symlink_to(ROOT/"node_modules")
            (stage/"ldraw").symlink_to(library)
            n = port()
            args = ["npm","run","dev","--","--host","127.0.0.1","--port",str(n),"--strictPort"]
            (folder/"commands.txt").write_text(shlex.join(args)+"\n")
            with serving(args,stage,{"BROWSER":"none"},log,f"http://127.0.0.1:{n}") as url:
                dev_build = fingerprint(url)
                dev_roundtrips = smoke(url,folder,cell,result,name)
                check(prod_roundtrips == dev_roundtrips, "Scene round trips differ between servers")
                save(folder/"environment.json",{"production":result["target"],"dev":dev_build,"entry":"npm run dev",
                                               "scene_roundtrips":dev_roundtrips})
                check((folder/name).read_bytes()==(prod/name).read_bytes(),"Dev and production saved different bytes")
            return
        for name in ("package.json","server.cjs","Readme.MD","LICENSE"):
            shutil.copyfile(ROOT/name,stage/name)
        for name in ("scripts","bin"):
            shutil.copytree(ROOT/name,stage/name)
        shutil.copytree(dist,stage/"dist")
        packed = json.loads(command(["npm","pack","--json","--ignore-scripts","--pack-destination",str(folder)],stage).stdout)[0]
        archive = folder/packed["filename"]
        with tarfile.open(archive) as tar:
            contents = tar.getnames()
        consumer = root/"consumer"
        consumer.mkdir()
        (consumer/"package.json").write_text('{"name":"viewer-uat-consumer","version":"1.0.0","private":true}')
        command(["npm","install","--ignore-scripts","--prefer-offline","--no-audit","--no-fund",str(archive)],consumer)
        cli = consumer/"node_modules/.bin/ldraw-core-viewer"
        help_text = command([cli,"--help"],consumer).stdout
        for flag in ("--no-open","--ldraw","--port"):
            check(flag in help_text, f"Missing documented CLI flag {flag}")
        version = command([cli,"--version"],consumer).stdout.strip()
        check(version==packed["version"],"Installed CLI version differs from tarball")
        n = port()
        args = [str(cli),"--ldraw",str(library),"--port",str(n),"--no-open"]
        save(folder/"environment.json",{"tarball_sha256":file_hash(archive),"contents":contents,
             "version":version,"library":plan["environment"]["parts"],"node":plan["environment"]["node"]})
        busy_error = None
        if variant["key"] == "package-errors":
            missing = command([cli,"--no-open","--ldraw",root/"absent"],consumer,False)
            check(missing.returncode!=0 and "--ldraw" in missing.stderr,"Missing library lacked actionable diagnostic")
            with socket.socket(socket.AF_INET6,socket.SOCK_STREAM) as occupied:
                occupied.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,0)
                occupied.bind(("::",n))
                occupied.listen()
                try:
                    busy = command(args,consumer,False,timeout=5)
                    if busy.returncode == 0 or "Server running at:" in busy.stdout:
                        busy_error = "CLI reported successful startup on an occupied port"
                    elif "EADDRINUSE" not in busy.stderr+busy.stdout and "in use" not in (busy.stderr+busy.stdout).lower():
                        busy_error = "Occupied port produced no actionable diagnostic"
                except subprocess.TimeoutExpired:
                    busy_error = "CLI remained active on an occupied port without a usable server"
        with (folder/"commands.txt").open("a") as stream:
            stream.write(shlex.join(args)+"\n")
        with serving(args,consumer,{},log,f"http://127.0.0.1:{n}") as url:
            result["target"] = fingerprint(url)
            result["entry_point"] = "installed node_modules/.bin/ldraw-core-viewer"
            smoke(url,folder,cell,result)
        check(busy_error is None,busy_error)
