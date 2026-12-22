# ByteTrack Command

[Open the public patrol console](https://bytetrack-command-patrol.kartik-n-s-7867.chatgpt.site) · [Read the engineering report](https://bytetrack-command-patrol.kartik-n-s-7867.chatgpt.site/ByteTrack-Report.pdf)

ByteTrack Command is an AI-assisted drone security simulation. No aircraft, operator service or flight API is connected. A visitor can run every public scenario without signing in, starting Docker or supplying a model key.

## Try it in a minute

1. Start **Dwell escalation**. A new sample arrives about every 0.9 seconds and represents one minute. After completion choose **Dwell** under Evidence search. Compare F8 with F12. Select **Latest frame** to approve or reject the current request and inspect the journal.
2. Pick **Delayed telemetry**. The map reframes for the new route. Start it and pick **Telemetry gaps** in the frame log. During F3–F5 the previous fix remains identified and the drone marker disappears. Five of eight frames have usable telemetry.
3. Start **Routine deliveries** twice. Search **Entries**, clear **This patrol**, then click **Entries** again. In a clean session the two runs yield four verified entries, each with its own citation. The IDs are synthetic, and the simulated day is shared across runs.
4. Compare **Sustained high wind** with **Daytime control**. The former records one simulated return request. The latter has no alert. Use **Full site** to keep both locations in context.

## What runs where

- **public-demo/** is the deployed website. It evaluates structured streams in JavaScript. It retains up to 24 patrols per tab when session storage is available. Closing a tab may lose its history. There is no shared database. Evidence search matches words, UTC times and a constrained set of intent templates. Use **Where?** after an event query. The default search scope is the entire indexed portion of the selected patrol, even while rewound. The timeline and incident card reflect the selected point. At most 24 citations display per answer.
- **public-build/** regenerates that website from the existing Python presets and dashboard. The synthetic stream contains captions, structured entities and pose data. Rules compute incidents and request revisions during the run. A checked-in PDF is preserved when rebuilding in place.
- **server/** and **command/** implement the local FastAPI and SQLite application. It additionally accepts custom streams. See [local API notes](COMMAND-README.md) and [local launch steps](START-HERE.md). Only use the service on loopback.
- **lab/** is an independent five-scenario experiment with simulated detections. **ByteTrack-Replay.html** is an earlier read-only standalone viewer. The full public simulation supports decisions and evidence searches.
- **web/** and the Studio service implement an optional local video workflow. Real footage, model quality, hardware throughput, vector databases, time-series storage and LangChain are outside the verified deployment. No weights or operational data are distributed.

## Reproduce the release checks

Use an environment provisioned with the project test and Lab requirements plus Node.js. The canvas harness uses @napi-rs/canvas. The static site can be served directly from public-demo without those build dependencies.

```sh
python -m http.server 8003 --bind 127.0.0.1 --directory public-demo
```

Run from the project root in a separate terminal. The benchmark overwrites evaluation/results.json with new timing samples. The release logs preserve the reported run.

```sh
python public-build/build.py
python -m unittest discover -s tests -p 'test_*.py' -v
python -m unittest discover -s lab/tests -p 'test_*.py' -v
python evaluation/benchmark.py
node tests/map_model.cjs
node tests/recordings.cjs
node tests/public.cjs
bash tests/check-dashboard.sh
```

[Current verification](RELEASE.md) describes the test data and limits. [V4 verification](V4-VERIFICATION.md) and the versioned logs describe earlier snapshots. The earlier Studio documentation below concerns the separate local video service. The combined Compose file uses loopback port 8001. Use 8001 instead of 8000 for all Compose URLs below.

## Local Studio reference

A local video intelligence and evidence-review prototype, built separately from Groundtrack. Contains a real-video service and an independent deterministic synthetic lab. The code and report are AI-assisted engineering materials; disclose assistance and follow the assignment's originality and submission rules.

## Start on macOS (Docker Desktop)

1. Extract the archive. Open the extracted project folder.
2. Open Docker Desktop and wait until its engine is running.
3. In Terminal, run these commands from the extracted folder:

```bash
chmod +x Start-ByteTrack.command run-native.sh
./Start-ByteTrack.command
```

Alternatively: `docker compose up --build`. It binds to localhost only.
Open http://localhost:8001. The first build may take several minutes and uses internet access for dependencies; the first analysis may download YOLO weights. CPU mode works in principle on Apple Silicon and Intel; the Docker build and real model have not been executed in the development environment. Browser service startup does not prove model readiness.

If model download fails, obtain the official COCO-pretrained YOLO11n weights from the Ultralytics release and place `yolo11n.pt` in `models/`. Restart using the launcher or set `BT_MODEL=/app/models/yolo11n.pt docker compose up -d`.
Check logs with `docker compose logs -f`; stop with `docker compose down`. The original uploads are discarded after processing. Extracted evidence and SQLite remain under `data/` until you delete the recordings.

## Native Python alternative

Install Python 3.11 and FFmpeg (e.g. `brew install python@3.11 ffmpeg`). Run `./run-native.sh`. Override Python with `PYTHON=python3.11`, device with `BT_DEVICE=cpu` (default), or use a supported device such as `mps` only after confirming the local PyTorch setup. Visit http://localhost:8000.

## Use the application

- Video workspace: upload an authorized MP4, MOV, MKV or WebM (150 MB limit), choose analysis length (1–60 s), normalized image region, dwell threshold and optional known-normal baseline.
- Real pipeline: FFmpeg uniformly samples four times per second; Ultralytics YOLO11n detects COCO people and road vehicles and its official ByteTrack integration tracks clip-local IDs. No mock detections in production. Up to 240 images per job.
- Inspect the timeline, bounding boxes, track IDs, image-region dwell and apparent image proximity. These signals require human review; they are not physical safety determinations.
- Isolation Forest: disabled unless known-normal baseline is selected and at least 25 valid person feature rows precede later observations. Features are image-plane center speed, nearest vehicle image-plane distance, and consecutive ROI dwell.
- Evidence search: deterministic TF-IDF over frame descriptions and rule evidence, optionally restricted by time and class. Not a generative agent; no claim of semantic question answering.
- Simulation Lab: five built-in synthetic scenarios, comparison of high-confidence-only vs two-stage association, camera compensation and telemetry coverage, deterministic evidence browsing. Its tracker is a separate educational approximation, not the official ByteTrack implementation. Open /lab/.
- Technical notes: /technical-notes.pdf. The original lab report is also included.

## Project structure
```
server/core.py         Video decode, real detector adapter, rules, anomaly logic
server/app.py          FastAPI endpoints, SQLite, job lifecycle, local files
web/                   Responsive browser UI and technical notes
lab/                   Standalone synthetic experiments and source
tests/                 Service integration and browser fixture tests
Dockerfile             Reproducible dependency build recipe
compose.yaml           Local port + data and model mounts
data/                  Generated local state, excluded from distribution
models/                Optional local pre-trained weights, not bundled
```

## Test the service

Install FFmpeg and `python -m pip install -r requirements-test.txt` in a virtual environment. Run:
```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```
The service tests deliberately use controlled detector predictions with actual video decoding, not an ML accuracy benchmark. For optional browser tests, install Playwright for Node and Chromium, and use `tests/browser_fixture.py` and `tests/browser.cjs` (see commands below).

```bash
export FIXTURE_ROOT="$(mktemp -d)" FIXTURE_PORT=48780
PYTHONPATH="$PWD:$PWD/tests" python tests/browser_fixture.py &
# After the test-only server starts:
node tests/browser.cjs http://127.0.0.1:48780/ "$FIXTURE_ROOT/fixture.mp4"
# Stop the fixture process afterward.
```

Use Chrome for the browser test or set CHROMIUM_EXECUTABLE to your local Chromium executable. If Playwright is not installed, install it in a separate development environment or run npm install --no-save playwright and npx playwright install chromium.

Run the synthetic lab tests separately with `python -m unittest discover -s lab/tests -p "test_*.py" -v` (install lab/requirements.txt). The lab can be regenerated using its own README.

## Real-model validation checklist (not yet performed)

Run on an authorized moving-camera clip with annotated human/vehicle identities and events. Verify detection and ID quality, missed detections, track interruptions, moving camera false alarms, CPU throughput, and model-download failure handling. Compare against human annotation using precision/recall, HOTA/IDF1 when appropriate, and separately report rule false positives. Record model version, resolution, runtime, and hardware. Real-model or Docker execution has not been verified here.

## Method boundaries

No georeferenced ground position or calibration in real-video mode; image proximity and speed have no physical units. Resampling can repeat video content at low source frame rates. Missing samples break dwell; missed detections do not establish absence. Track IDs are clip-local and can switch. The synthetic lab does not substitute for real-world measurements. Anomaly thresholds use the selected baseline, are exploratory, and are not validated for operational alarms. Do not infer identity or deploy for unreviewed safety-critical decisions.

Ultralytics and its weights have their own license terms; review them before distribution or commercial use. Official usage documentation: https://docs.ultralytics.com/modes/track/ . No source or model weights from Groundtrack are bundled.
