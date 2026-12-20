"""Build once, then serve writable copies of the immutable build per attempt."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import socket
import signal
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen
from html.parser import HTMLParser

from catalogue import ROOT, digest, file_hash


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]


@contextmanager
def serving(command, cwd, env, log, url):
    with log.open("a") as output:
        proc = subprocess.Popen(command,cwd=cwd,env={**os.environ,**env},stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            deadline = monotonic()+20
            while monotonic()<deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"Server exited; inspect {log.name}")
                try:
                    with urlopen(url+"/api/scenes",timeout=1) as response:
                        if json.load(response)["type"] == "folder":
                            break
                except (OSError, ValueError, KeyError):
                    sleep(.1)
            else:
                raise RuntimeError("Server did not serve the scene catalogue")
            yield url
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths=set()

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="script" and a.get("src"):
            self.paths.add(a["src"])
        if tag=="link" and a.get("rel") in ("stylesheet","modulepreload") and a.get("href"):
            self.paths.add(a["href"])


def fingerprint(url):
    def fetch(path):
        target=urljoin(url+"/",path)
        if urlsplit(target).netloc != urlsplit(url).netloc:
            raise ValueError("Cross-origin application asset")
        with urlopen(target,timeout=10) as response:
            return response.read()
    index=fetch("/")
    parser=Assets()
    parser.feed(index.decode())
    if not parser.paths:
        raise ValueError("No application assets to fingerprint")
    assets={path:digest(fetch(path)) for path in sorted(parser.paths)}
    assets["index.html"]=digest(index)
    return {"assets":assets,"digest":digest(json.dumps(assets,sort_keys=True).encode())}


def git_value(*args):
    p=subprocess.run(["git",*args],cwd=ROOT,capture_output=True)
    return p.stdout.decode().strip() if p.returncode==0 else None


def parts_identity(library):
    # Include all geometry and texture dependencies for an unpacked official library.
    manifest={}
    for tree in ("parts","p"):
        for path in (library/tree).rglob("*"):
            if path.is_file():
                manifest[path.relative_to(library).as_posix()]=file_hash(path)
    for path in library.glob("*.ldr"):
        manifest[path.name]=file_hash(path)
    return {"files":len(manifest),"sha256":digest(json.dumps(manifest,sort_keys=True).encode())}


def environment():
    import platform
    from importlib.metadata import version
    library=Path(os.environ.get("LDRAW_DIR",ROOT/"ldraw")).resolve()
    lib_commit=git_value("-C",str(library),"rev-parse","HEAD") if (library/".git").exists() else None
    parts={name:file_hash(library/name) for name in ("LDConfig.ldr","parts/3001.dat","parts/3003.dat") if (library/name).is_file()}
    paths=["src","public","server.cjs","bin","scripts","package.json","package-lock.json","vite.config.ts","tsconfig*.json","index.html"]
    patch=subprocess.check_output(["git","diff","--binary","HEAD","--",*paths],cwd=ROOT)
    names=subprocess.check_output(["git","ls-files","--others","--exclude-standard","-z","--",*paths],cwd=ROOT)
    untracked={os.fsdecode(name):file_hash(ROOT/os.fsdecode(name)) for name in names.split(b"\0") if name}
    if untracked:
        patch+=b"\0untracked\0"+json.dumps(untracked,sort_keys=True).encode()
    return {"git":git_value("rev-parse","HEAD"),"source_patch_sha256":digest(patch),"untracked_source_files":untracked,
        "lock_sha256":file_hash(ROOT/"package-lock.json"),"os":platform.platform(),
        "node":subprocess.check_output(["node","--version"],text=True).strip(),"playwright":version("playwright"),
        "machine":platform.machine(),"host":platform.node(),"cpu":platform.processor(),"parts":parts,"parts_revision":lib_commit,"parts_manifest":parts_identity(library),"monaco_version":json.loads((ROOT/"node_modules/monaco-editor/package.json").read_text())["version"]}


@contextmanager
def build(log):
    with TemporaryDirectory(prefix="viewer-uat-build-") as tmp:
        path=Path(tmp)/"dist"
        with log.open("w") as output:
            subprocess.run(["npm","run","build","--","--outDir",str(path)],cwd=ROOT,stdout=output,stderr=subprocess.STDOUT,check=True)
        yield path


@contextmanager
def local_cell(dist,log, persistent_scenes=None, listen_port=None):
    library=Path(os.environ.get("LDRAW_DIR",ROOT/"ldraw")).resolve()
    if not (library/"parts/3001.dat").is_file():
        raise RuntimeError("Local LDraw parts library unavailable")
    with TemporaryDirectory(prefix="viewer-uat-cell-") as tmp:
        app=Path(tmp)
        shutil.copyfile(ROOT/"server.cjs",app/"server.cjs")
        (app/"node_modules").symlink_to(ROOT/"node_modules",target_is_directory=True)
        shutil.copytree(dist,app/"dist",ignore=shutil.ignore_patterns("assets"))
        (app/"dist/assets").symlink_to(dist/"assets",target_is_directory=True)
        scene_dir=app/"dist/scenes"
        if persistent_scenes is not None:
            if not persistent_scenes.exists():
                shutil.copytree(scene_dir,persistent_scenes)
            shutil.rmtree(scene_dir)
            scene_dir.symlink_to(persistent_scenes,target_is_directory=True)
        for path in (ROOT/"UAT/fixtures").iterdir():
            if path.suffix.lower() not in (".ldr",".mpd",".dat"):
                continue
            if not (scene_dir/path.name).exists():
                shutil.copyfile(path,scene_dir/path.name)
        n=listen_port or port()
        with serving(["node","server.cjs"],app,{"PORT":str(n),"LDRAW_DIR":str(library)},log,f"http://127.0.0.1:{n}") as url:
            yield url
