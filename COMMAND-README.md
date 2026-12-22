# ByteTrack Command V4

Begin with [START-HERE.md](START-HERE.md) for offline playback and the macOS launcher. [V4-VERIFICATION.md](V4-VERIFICATION.md) covers map behavior, controls, tests and limitations. The core simulation, Studio and Lab remain in the same project.

## Dashboard

Select a route for its plan or a run from history for recorded evidence. The complete matrix offers all eight legs and individual previews. Incoming samples appear in the running patrol view. Pausing holds the display while ingestion continues. Use Latest frame or Follow latest to resume. Click a pin, frame log or search result to jump to the underlying camera pose. Incident cards rewind to the selected transition. Decisions are available on the latest server view.

## Integrated replay
1. Select Complete threat matrix, or Dwell escalation, Sustained high wind, Delayed telemetry, Daytime negative control.
2. Frame capture and telemetry capture/arrival are separate streams. The simulator splits its preset inputs; /api/command/stream accepts independent lists. Frames are committed in capture order. Each join uses only poses at or before frame capture, at most 2 simulated seconds old, arriving by frame arrival + 2 simulated seconds. No future-pose extrapolation, conflicting duplicates excluded. If no pose qualifies: missing/stale/conflicting; location withheld and location-dependent dwell reset. Late telemetry cannot revise a committed frame. Replay is accelerated from preloaded events; not a real external broker. Archive all input telemetry arrivals after completion, never show future samples as live.
3. Structured entity parser accepts synthetic tokens, normalized class/state, authorization attribute, color/type/clothing/observed items. If structured entities are absent, controlled captions may contain explicit tags: `[entity kind=hazard key=smoke-A state=smoke]`. Untagged natural prose is not parsed into invented entities. Conflicts reject, exact repeats collapse.
4. Policy evaluates synthetic breach/smoke/fire/spill, after-hours gate dwell >5 min (escalate at 10 min), explicit unauthorized entry, after-hours open gate, verified repeat entry, low battery <25% or sustained high wind >12 m/s for two valid consecutive samples. UTC site schedule 22:00–06:00. 61s maximum continuity gap (simulated frames one minute apart); no location-dependent rule on stale pose. Visual breach/hazard still create evidence with unverified location. Counts are encoded observation episodes, not real detection.
5. Incidents persist open/cleared/unverified/end_of_recording/interrupted lifecycle, support counts, opening and escalation evidence and peak severity. Clearing means current signal unsupported, not established safety. Reappearance starts a new incident. Duplicate frame delivery is idempotent. Escalation invalidates earlier pending request; stale/duplicate decisions reject. Safety records one simulated return-to-dock request per episode; replay continues for evidence. No actuators or external dispatch. Other alert actions use human approval journal only, with pending cancellation on clearing.
6. SQLite persists frames, telemetry log, sightings, visits, incident histories and mock dispatch/audit. Entity keys are provided by the simulation; no facial/plate recognition or real cross-patrol identity matching. Daily repeat-visit threshold uses UTC; visit history persists across patrols. Max 100 patrols, max 120 custom frames, 500 telemetry records per batch.
7. Evidence investigator filters by patrol/zone/time; exact incident topic and entity type retrieval plus sparse hashed lexical fallback. Citations carry frame ID, timestamp, zone, structured entities and actual transition records. Follow-up topic is explicit context; uncertain, predictive, negated and identity questions abstain. Summaries count scoped evidence and label citations as examples. No generative LLM in default workflow.

## Independent stream inputs
- `POST /api/command/stream`: JSON `{"frames":[{"timestamp":"2026-12-22T00:00:00Z","caption":"[entity kind=hazard key=smoke-A state=smoke]"}],"telemetry":[],"rate":0.5}`. Separate telemetry records have timestamp, arrival, latitude, longitude, altitude, battery, wind, iso; see evaluation/fixtures.json. UTC timezone-aware timestamps required. Duplicate frame capture rejected. Inline legacy poses also supported by /custom.
- `POST /api/command/stream/srt`: same frames plus `start` absolute timestamp, `srt` string and `rate`. examples/mock-patrol.srt documents a synthetic three-line SRT subset (time offsets and explicit key=value attributes); not actual DJI SRT compatibility. 
- `GET /api/command/map`: synthetic site bounds, zones and explicitly planned routes.
- `GET /api/command/state?patrol=...`: frames, incidents, histories, decisions, memory, archive count.
- `POST /api/command/ask`: question plus optional patrol, zone, topic, start, end.
- `POST /api/command/alerts/{incident}/decision`: approve boolean and current request_id; stale revision rejected.

## Reproduce evidence

See [V4-VERIFICATION.md](V4-VERIFICATION.md). Run `bash tests/check-dashboard.sh` from this folder with the existing dependencies to exercise the HTTP service in isolation. The included browser check targets a fresh disposable server and requires an existing Chromium and Playwright setup.

## Optional advanced integrations (unverified; no calls made)
server/advanced.py remains an opt-in CLI for Chroma dense export/query, LangChain Runnable sequence, TimescaleDB export and explicit VLM single-image caption. Not part of the tested live pipeline. No new packages installed, no keys used, no provider calls. See requirements-advanced.txt and compose.timescale.yaml for future evaluation. The primary simulation uses SQLite and deterministic structured rules. No production message broker, real DJI/MAVLink, real time-series database verification or cloud deployment.

## Report and provenance

The dashboard links the prior V2 evaluation for reference. Current V4 evidence is in V4-VERIFICATION.md. The project uses AI-assisted code and analysis. Disclose the assistance and explain your own contributions accurately.
