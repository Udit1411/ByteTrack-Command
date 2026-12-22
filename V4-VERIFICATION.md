# ByteTrack Command V4 | Engineering verification

## Why the map looked stuck

The earlier position fix gave scenarios separate coordinates. V3 still drew every plan on two fixed rectangles, started with no route on a fresh database, and could show measurements from a previous patrol under a new route preview. It also drew spurious links between consecutive legs of the eight-part matrix. A historical frame could be paired with the incident's final severity.

V4 adds a north-up illustration, a default dwell preview, a route chooser, route-specific framing and a full-site view. The property and official simulation zone bounds stay consistent. The streets, buildings, trees, vehicles and loading bays are illustrative scenery. They are never ingested as observations. Positions and pins represent synthetic camera poses. No target localization, flight control or real-world site survey is implied.

The plan and the evidence view now have separate controls and panels. Every new preset frame carries its leg in the stored payload. Adjacent matched samples within the same leg and at most 60 seconds apart form a straight segment. No trajectory is inferred across gaps. Mixed and old recordings without leg tags fall back to site context. Fresh runs use the new tags. Switching route focus never rewrites stored positions.

Playback can pause the view while the server keeps indexing. Historical incident cards use the most recent transition at or before that frame. Their text is the transition detail and does not estimate intermediate dwell. Full-patrol metrics, timeline ticks, search, frame log and the journal cover the complete available recording. The operator can decide only from the latest online view. The server still checks the request revision.

## Results from this build

| Check | Outcome | Evidence |
| --- | --- | --- |
| Python service, command, geographic fixtures | 25 passed | evaluation/v4-service.log |
| Original Lab | 8 passed | evaluation/v4-lab.log |
| Embedded viewer | 12 distinct initial plan images and 12 distinct final maps. All 157 frames across 19 legs checked. Six missing fixes, three each in the standalone outage and matrix. Zero network calls | evaluation/v4-recordings.log and tests/recordings.cjs |
| Projection, joins and visibility | Off-map, stale, conflicting, time gap, segment discontinuity, and later evidence suppression passed | evaluation/v4-map.log |
| Server dashboard interaction | Live pause and follow, switching during a run, approval, escalation and rejection, saved history, citations across patrols, abstention, telemetry outage and custom empty-pose input passed | evaluation/v4-http.log |
| Independent rule fixtures | 30 scripted cases, 203 frames. 23 of 23 expected incident opens matched, including 13 breach or hazard events. Zero unmatched predictions. Seven short negative night controls. 24 of 24 query checks passed and all 22 expected frame references matched | evaluation/results.json and evaluation/v4-benchmark.log |

The geographic tests compare generated data and server output. The replay checks execute the delivered scripts and render their Canvas 2D drawing code at 720×390 and 340×206 using the existing Node canvas runtime. The contact sheet is made from those maps. It excludes the surrounding HTML. Images are compared within one run so differences in font rendering between platforms do not matter.

The benchmark uses seeded, explicitly labeled observations. The measured mean and p95 for local ingest through SQLite commit were 0.577 ms and 1.169 ms. A separate in-process HTTP polling check across five events averaged 21.074 ms. These timings exclude external telemetry waiting, inference, browser layout and network transport. They do not measure operator alert latency. No field accuracy or false alarms per real patrol night can be inferred from this test data.

## Reproduce using existing tools

Run in the project directory, with Python dependencies and Node available. The recording and HTTP harnesses use @napi-rs/canvas for test rendering only. The runtime dashboard uses built-in browser Canvas 2D. The HTTP test starts and stops its own loopback server with an isolated data directory.

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
python -m unittest discover -s lab/tests -p 'test_*.py' -v
python evaluation/benchmark.py
python evaluation/offline.py
node tests/map_model.cjs
node tests/recordings.cjs
bash tests/check-dashboard.sh
```

The recording generator uses the existing Engine and a separate temporary SQLite database for each scenario. This makes the standalone examples repeatable in any order. The actual runtime timings, journal metadata and request IDs in a regenerated file can vary. Online repeat visits accumulate across patrols, which may change incident totals compared with the isolated viewer.

## Verification boundary

The JavaScript tests use a small DOM harness with actual HTTP and canvas drawing. A separate cloud browser could not reach the loopback server, and the local Chromium launcher lacked its binary. Desktop and mobile CSS layout, Safari interaction, and browser focus behavior remain unverified. An optional browser test is included for an existing Playwright/Chromium setup. Docker was unavailable. The cached-image launcher and other shell scripts passed syntax checks only.

The existing video workspace, optional VLM, Chroma, TimescaleDB, LangChain and external telemetry integrations were outside this UI test. The V2 engineering PDF and older logs are historical. No packages were installed, credentials used, drone commands sent, repositories pushed or services deployed. This is AI-assisted work and should be described as such.
