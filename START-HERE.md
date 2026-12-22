[Launch the interactive patrol console](https://bytetrack-command-patrol.kartik-n-s-7867.chatgpt.site) or see [the latest release notes](RELEASE.md). The following instructions apply to the archived replay and local service.

# ByteTrack Command V4

Open **ByteTrack-Replay.html** in a desktop browser to explore the recordings without Docker. The file contains its own code, site plan and recorded simulations. Pick a scenario and click **Play recording**. You can pause, change review speed or click any evidence point.

## Quick visual checks

- Compare **Smoke hazard** at frame 4 with **Perimeter breach** at frame 4. The first looks over the loading docks and the second along the north fence. The drone symbol is the observation point.
- In **Dwell escalation**, compare frames 8 and 12. The warning appears first and the later escalation adds a critical pin. Click either event to see the supporting frame.
- In **Delayed telemetry**, scrub to frames 3–5. The current position disappears. A dashed last fix remains and the path resumes without a connecting line. Five of eight frames have matched telemetry.
- Select **Complete threat matrix**. The initial overview shows all eight legs. Select a numbered segment for its preview. **Play full matrix** starts from the beginning. The full recording ends on a combined trace with the missing section left open.

## Full local dashboard on macOS

For creating patrols, evidence search, operator decisions and cross-patrol memory, use the server project. The replay file is read-only. Extract the ZIP into a fresh folder and open a terminal inside it.

If you already built a ByteTrack Command Compose image, start Docker Desktop and run the following.

```sh
bash Start-Cached-Mac.command
```

This launcher looks for the standard local V4, V3, V2 or original Command image names. It mounts the extracted V4 source, uses the new folder's data directory and listens on **http://127.0.0.1:8002/command/**. The previous app on 8001 can stay running. Keep Terminal open until you finish, then press Control-C. Run one server per V4 data folder. This script will not pull an image, build dependencies or modify an earlier project. An image built in a renamed folder may have a different name.

If you already have the Python dependencies from requirements-core.txt, you can also run the following from the extracted project.

```sh
python -m uvicorn server.app:app --host 127.0.0.1 --port 8002
```

The previous Compose launchers use 8001 and may fetch dependencies when building. The simulator needs neither ML weights nor cloud credentials. This version was tested with a temporary local Python server. The macOS launch and browser layout still need visual confirmation on the target machine.

See **V4-VERIFICATION.md** for test evidence, **COMMAND-README.md** for API notes, and **evaluation/map-previews.webp** for all 12 map renders. All flight and dispatch actions are simulated.
