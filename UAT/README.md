# LDraw viewer user acceptance testing

The local harness builds the viewer, starts its production server with writable disposable scenes, and drives the public UI with Playwright. A fresh browser context reopens saved work through the scene picker. The default command still runs the original eight journeys. The candidate profile expands 86 variants into 344 browser/viewport cells. [Scenario cards](SCENARIOS.md) · [Implementation plan](uat-enhancement-implementation-plan.md) · [Findings backlog](backlog.md) · [Initial engineering results](reports/2026-11-27-local-harness.md) · [Backlog retest](reports/2026-11-27-backlog-retest.md) · [Full UAT assessment](reports/2026-11-28-full-uat.md)

## Set up and run

From the repository root, install the locked Node dependencies with `npm ci`. The installation script provisions the parts library. For local runs set `LDRAW_DIR` to an existing library with `LDConfig.ldr`, `parts/` and `p/`, or use the checkout’s `ldraw/`. Paste variants use native Copy and Paste with disposable fixture text. Headed browsers can use the desktop clipboard. The real viewer requests Monaco from jsDelivr, including during ordinary local tests. The runner uses Python 3.12 on macOS or Linux.

```sh
python3.12 -m venv UAT/.venv
UAT/.venv/bin/python -m pip install -r UAT/requirements.txt
UAT/.venv/bin/python -m playwright install chromium firefox
source UAT/.venv/bin/activate
python UAT/run.py --profile pr
```

| Profile | Required cells | What runs |
| --- | ---: | --- |
| `pr` | 11 | Original Chromium desktop journeys, source fidelity, .dat discovery and the dirty Save branch. Preflight runs harness controls, Vitest and the TypeScript production build. |
| `candidate` | 344 | 72 automated and 14 operator-led variants, each in Chromium and Firefox at 1440×900 and 768×900. |
| `commissioning` | 124 | Picker, first-count and held-response Save As, each repeated ten times per extension and browser at desktop width, plus four settled controls. Includes offline harness controls. |
| `installed` | 7 | Pack a tarball, install into an empty consumer, exercise CLI errors, compare Vite and production, and smoke-test installed Chrome and Edge. Safari and first-time parts provisioning have operator worksheets. |
| `deployed` | 1 | An explicitly named writable origin, including a uniquely named saved copy. Without an origin this row records BLOCKED. |
| `guided` | 5 | Camera, keyboard, screen reader, touch and format characterization worksheets. |
| `performance` | 9 | Three fresh-context repetitions each for the starter, shipped car and fixed 256-piece scene. Run serially on an idle, named machine for baseline measurements. The first-frame observation uses network idle and a captured frame. |

```sh
python UAT/run.py --profile candidate --plan-only
python UAT/run.py --profile candidate --jobs 2
python UAT/run.py --profile candidate --case fidelity-copy,name-dat,transition-count-ldr --browser chromium --width 1440
python UAT/run.py --profile commissioning
python UAT/run.py --profile installed
python UAT/run.py --profile performance
python UAT/run.py --matrix
python -m unittest discover -s UAT/tests -v
```

Every invocation prints a run directory under `UAT/runs/`. Plan-only writes the full obligation list without starting servers. `--case`/ `--subset` accept repeated keys or comma-separated names. `--headed` opens visible automated browsers. The original `--matrix` runs the eight baseline journeys at both widths and in both engines. Use `--retry RUN_DIR --case KEY` to append attempts on the same candidate and harness. For an externally supplied writable deployment, use `--profile deployed --url ORIGIN --target-build LABEL` and record the cleanup disposition for the generated filename.

A result of 0 means all selected automated work passed. Exit 1 signals a failed check. Exit 2 identifies a blocked or unexecuted obligation and can coexist with failures. Read the ledger for each verdict. Build or launch failures and interrupted processes can leave planned cells without completed attempts.

## Inspect and reproduce evidence

The plan records the exact catalogue, candidate, fixture hashes and harness snapshot. Every local automated cell gets its own writable scene directory. Each numbered repetition has an independent attempt ID. Traces on local browser failures, response status, screenshots and returned documents live under `attempts/ATTEMPT_ID/`. In document runs compare `source.ldr`, `expected.ldr`, `posted.ldr`, `served.ldr` and `reopened-source.ldr`. For interleaved saves, compare `first-reopen/` and `second-reopen/`. For reversed reads, inspect `source-after-release.ldr`, `pending-read-transform.json` and `undo-boundary.json`. The failed starter recovery records attempted writes, retry status and fresh readback in `starter-save.json`. A missing destination in `picker.json` explains why reopened source may be unavailable. Timing and comparison files expose the first differing record independently of the HTTP status.

```sh
python UAT/review.py RUN_DIR --report-markdown report.md --json report.json
python UAT/review.py RUN_DIR --require-profile candidate
python UAT/release.py PR_RUN CANDIDATE_RUN COMMISSIONING_RUN INSTALLED_RUN DEPLOYED_RUN GUIDED_RUN PERFORMANCE_RUN --json release.json
```

The first command verifies recorded hashes, decodes screenshots, replays file comparisons, and reports absent cells and unresolved reviews. Strict mode independently expands the requested profile and returns nonzero for a subset, missing obligation or unsuccessful outcome. A guided row begins as NOT RUN. An automated visual pass awaits operator review. Reports include prior attempts and fresh review records. The release command requires matching candidates, applicable profile results and closure of open backlog findings. An optional `--exceptions PATH` records a JSON list with `owner`, `reason` and affected `claim`.

To reproduce a verdict offline, copy the **whole run** to a clean directory. Use the trusted checkout’s verifier and independently retained matching catalogue. Install the pinned Pillow version before disconnecting. The verifier uses only local files and needs no viewer, parts library, CDN or running browser.

```sh
python /path/to/trusted/UAT/review.py /archive/RUN_ID \
  --catalogue /path/to/trusted/UAT/catalogue/scenarios.v2.json \
  --require-profile candidate
```

For a guided attempt, read its generated `instructions.md`. To exercise a local worksheet on the matching checkout, run `python UAT/guided.py RUN_DIR ATTEMPT_ID`. It prints a disposable origin, scene directory and actual served asset digest. Enter `restart` at the terminal to restart that server with the same files. Use the assigned product and viewport, then record the observation. Automated visual reviews use the same recorder with their captured frames. Keep the original failure or pending record.

```sh
python UAT/review.py record RUN_DIR ATTEMPT_ID PASS --reviewer "Reviewer name" \
  --build BUILD_LABEL --fingerprint SERVED_ASSET_SHA256 --note "Observed outcome" \
  --evidence before.png --evidence after.png --evidence worksheet.md
```

Supply all filenames listed on the worksheet. A transform card also requires the source and served scene. Add `--finding UAT-NNN` for a related result. Append the attempt, build, browser, viewport and evidence to the matching backlog entry. The initial eight-journey reports and their verifier remain available. [Original baseline](reports/2026-11-27.md) · [Remediation retest](reports/2026-11-27-remediation.md)
