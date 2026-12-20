"""Keep an isolated production build and writable fixtures available for manual UAT."""
from argparse import ArgumentParser
from tempfile import TemporaryDirectory
from pathlib import Path


from catalogue import catalogue, read
from targets import build, environment, fingerprint, local_cell, port


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("attempt")
    args = parser.parse_args()
    from catalogue import confined
    folder = confined(args.run, "attempts/"+args.attempt)
    record = read(folder/"result.json")
    case = catalogue()[record["variant"]]
    original = read(args.run/"plan.json")["environment"]
    current = environment()
    if case["executor"] != "guided" or any(current[k] != original[k] for k in ("git","source_patch_sha256","lock_sha256","parts")):
        parser.error("Select a guided attempt on the same candidate")
    with TemporaryDirectory() as tmp:
        log = Path(tmp)/"server.log"
        listen_port = port()
        scenes = Path(tmp)/"scenes"
        with build(log) as dist:
            while True:
                with local_cell(dist,log,scenes,listen_port) as url:
                    print((folder/"instructions.md").read_text(),flush=True)
                    print(url, "served asset digest", fingerprint(url)["digest"], flush=True)
                    print("Temporary scenes:",scenes,flush=True)
                    try:
                        command=input("Enter restart to restart with the same saved files, or done to finish: ")
                    except (EOFError,KeyboardInterrupt):
                        return
                if command.strip().lower()!="restart":
                    return


if __name__ == "__main__":
    main()
