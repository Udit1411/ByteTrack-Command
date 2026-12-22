# ByteTrack Lab — independent learning prototype

This is an original AI-assisted research starter for a loading-apron monitoring problem, not a fork or rebrand of Groundtrack. It does not represent someone else's work, an official ByteTrack implementation, or a real-world validated monitoring product. The person developing it must choose their own requirements, extend it, verify it and describe their actual process.

## Run
Open `dist/index.html` directly, or serve locally:
```sh
python -m http.server 8080 --directory dist
```
To regenerate simulations and experiments:
```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/lab.py
python -m unittest discover -s tests -v
python src/report.py
```

## Design
- New synthetic loading-apron image render, three object classes, 5 scenarios, 28 samples each.
- Marker segmentation is a test-fixture detector; dim markers provide controlled low-confidence inputs. No YOLO weights or real video inference is included.
- The two-stage association pattern is inspired by Zhang et al., [ByteTrack, ECCV 2022](https://arxiv.org/abs/2110.06864): Hungarian matching by class and predicted box overlap, then association of unmatched tracks with low-score boxes. Constant-velocity prediction and simple expiry are not the official ByteTrack implementation.
- Independent synthetic normal data trains an Isolation Forest. Its decision score is advisory. Explicit occupancy and separation rules generate incidents.
- A pose must arrive within 2 seconds. Missing alignment leaves image detections searchable; ground tracking resets. No assertion of safe conditions.
- Translation-compensated frame differences prioritize review with periodic refresh. All frames still run through the test detector; no measured compute savings are claimed.
- SQLite stores a record per image. A TF-IDF index, exported into the dashboard, ranks frame descriptions; exact object and time filters restrict evidence. This is lexical search, not a generative LLM.
- `results.json` holds measured metrics. Track observations and ID changes are simple fixture metrics, not MOT17 IDF1/HOTA/MOTA.

## Learning exercises (not implemented)
Replace the color fixture detector with a separately validated detector and actual ByteTrack library; provide synchronized real camera calibration, genuine labeled detections and annotated trajectories. Choose a new hazard policy, quantify precision/recall on an independent scene, and document false alarms and latency. Run a walkthrough explaining your own decisions. Do not represent generated work as individually authored.

## Browser checks
Install Playwright in the project folder with `npm install --no-save playwright`, then `npx playwright install chromium`. Run `node tests/browser.cjs` (or set `CHROMIUM_EXECUTABLE` to your installed Chromium path). The automated check uses the static dashboard and does not require a server.
