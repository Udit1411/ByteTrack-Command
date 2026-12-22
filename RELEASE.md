# Patrol console verification

## Test data and reproducibility

The labels in evaluation/fixtures.json are authored in evaluation/generate_fixtures.py using seed 4126. They are separate from the engine output. The 30 small, intentionally constructed cases share the rules and vocabulary of this prototype. They are regression checks with known answers, with no held-out flight footage. They are distinct from the 12 dashboard presets. See README.md for commands.

| Check | Observed result | Log under evaluation/release/ |
| --- | --- | --- |
| Service, simulator and Lab | 25 Python service tests plus 8 Lab tests passed | service.log, lab.log |
| Local dashboard | HTTP via an isolated Uvicorn instance with a DOM harness. Approval, escalation, stale revisions, rejection, history, gaps and citations passed | http.log |
| Synthetic benchmark | 23/23 expected episodes matched by type, entity and opening frame. All peak severities matched. No extra predictions. Six breaches and seven hazard episodes. Zero warning-or-higher false alarms across eight negative controls, seven at night | benchmark.log |
| Retrieval | 22/22 expected frame references returned, resolved and relevant. 24/24 query sets, including three required abstentions | benchmark.log |
| Position and processing | 199/203 matched. Four stale. Local Python ingest through SQLite commit mean 0.793 ms, p95 1.700 ms. Five in-process HTTP polling observations mean 18.786 ms, p95 30.534 ms | benchmark.log |
| Recorded maps | 12 distinct previews and 12 distinct final maps at 720×390, plus 340×206 bounds checks. 19 route legs and six missing fixes in 157 frames including repeated matrix cases | map.log, replay.log |
| Public logic | Node ran the same browser engine used by the host against previously generated Python replay results. 157 frames and 18 histories agreed across the 12 presets. Additional checks covered same-tab restoration, isolated state, counting visits, unknown vehicle categories, stale approvals, reordered and conflicting telemetry | public.log |

Timing excludes the simulated waiting period, real ML inference, Internet delivery and browser painting. In-process HTTP checks use a 20 ms polling interval. Timing will vary. The benchmark's retrieval counts apply to the Python engine. Browser search is tested separately, with narrower vocabulary. The replay comparison tests consistency against a reference implementation and does not establish correctness against the world.

## UI and safety

Chrome preview checks verified the Dwell escalation route, warning at F8, critical at F12, approval journal and two citations. Rewinding to F8 hid the later severity. Switching to Delayed telemetry changed the preview, and selecting F4 after playback withheld position. Scenery is illustrative. An alert marker refers to camera position. It does not localize an entity on the ground.

No physical dispatch, uploads, model inference or external integrations run on the public site. No mobile device, production load test or uptime guarantee is implied. The test harness can run without the optional video model. The earlier V4 logs and local Studio notes preserve earlier scope and limitations.

## Changes following review

The public path now starts from the route library, computes events during playback and lets the reviewer inspect a past frame without modifying current incident state. Search distinguishes a visit from a repeated sighting. Unsupported model and body-type queries abstain instead of claiming every vehicle is a truck. The delayed-pose route uses a broken trace. The journal rejects expired approvals rather than acting on a previous revision.

## Published browser check

Chrome opened the public site and its three-page report. Two Routine deliveries runs yielded two verified entries per patrol. With the current-patrol filter cleared, Entries returned four references. Following the first entry of the older run opened its second frame. Sustained high wind opened at F6 and escalated at F8 with one return journal entry. In the separate Lab, selecting Restricted-lane dwell and searching for "lane dwell" returned the samples at 8 and 18 seconds. Final text-only changes corrected singular counts and map labels. The HTTP, map and simulation suites were repeated after the text change.
