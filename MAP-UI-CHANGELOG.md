# ByteTrack Command v3 — map & interaction update

## What was wrong
The v2 map was two fixed decorative boxes with a drone icon inside the gate.
All built-in fixture frames used the same drone pose (20.0005, 85.0005), so
drawing a real path from those inputs would likewise produce a fixed point.

## What changed
- One shared synthetic site contract defines bounding box and two mapped zones
  (server/command_map.py), returned by GET /api/command/map.
- Eleven single-scenario route fixtures (eight frames each except thirteen-frame
  dwell escalation) and the complete eight-part matrix have distinct moving
  coordinates. Routine moves from gate to yard and back; breach follows the
  northern side; smoke monitors the yard; dwell loops within the gate; telemetry
  outage crosses the site. A route preview is always marked PLANNED / NOT OBSERVED.
- Recorded paths project actual matched camera poses. No interpolation across
  an unverified, off-map, skipped frame or capture-time gap above 60 seconds.
  No current drone marker when its location is unverified or outside the map.
  During a telemetry outage a separately identified last confirmed on-map marker
  may remain. Incident opening/escalation markers cite only their verified camera
  viewpoints and never infer object coordinates.
- A timeline, previous/next and Follow latest control link map, pose and structured
  evidence. Selecting an incident, observation or investigator citation scrubs
  to its frame; selecting a different historical patrol resets the selected frame.
- Larger schematic (same site layout), clearer legends, visible zone highlighting,
  responsive map-first layout, compact incident cards and bounded scrolling feeds.
  The incident lifecycle and approval controls still reflect the full current
  patrol, even when reviewing an older frame.
- Historical records are not rewritten. Older v2 records may still show a fixed
  pose. Start a new patrol after upgrading. The map is schematic and does not use
  real satellite imagery or georeference objects.

## Verification (v3)
- 23 passing service/command unittest cases (includes two new geographic fixture
  tests), 8 passing Lab unittest cases.
- Pure Node map test passes north-up projection, historical coordinate selection,
  stale and future incident suppression, interrupted traces, off-map withholding.
- Minimal DOM contract test against a real fresh local FastAPI server passes:
  preview changes between escalation and hazard, moving recorded coordinates,
  historical selection, no future evidence markers, return to latest, sequential
  patrol start, three stale frames in outage (5/8 matched, rounded 63%),
  no false current marker, no path stitching over missing samples, incident
  approval/escalation, citation navigation, follow-up retrieval and abstention.
- Reran 30 independent synthetic fixture cases / 203 frames: 23/23 expected incident
  episodes, zero false positives, 24/24 exact query results, 22/22 exact expected
  citations. New timing measurements in evaluation/results.json; these are NOT
  evidence of real-world detector accuracy or real-time flight performance.
- JS syntax checks passed. Actual browser layout and Docker execution were not
  verified: Chromium wrapper exists but executable is missing, Docker CLI is
  absent. No installation attempted. Existing full-video ML pipeline, VLM, vector
  database, time-series database, LangChain and actual flight remain unverified.
  No credentials, pushing, deployment or real drone commands were used.

## Reproduction
Start a fresh server using existing dependencies (see COMMAND-README.md), run
node tests/command_dom.cjs http://127.0.0.1:8001 and node tests/map_model.cjs.
See evaluation/v3-*.log for output. For a visual check on a Mac, start smoke and
dwell separately, inspect the different map paths, run Delayed telemetry and scrub
to frames 3–5, then select Follow latest. The old notes PDF describes v2.
