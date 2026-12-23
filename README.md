# RigRelay

[Open the interactive demo](https://anhads3ngh.github.io/RigRelay/) · [Browse the Python collector](server.py)

The GitHub Pages demo runs entirely in your browser. Pick a rig, select a measurement card to change the chart, then trigger a pressure spike or a sensor outage. Drag the timeline back and press Play for 2× replay. Reset restores both simulated rigs. The demo uses synthetic signals generated in JavaScript, independent of the Python API and SQLite database.

A local rig telemetry simulator and edge monitoring dashboard. What happens when a device resends an old reading after reconnecting? RigRelay keeps the first value, counts identical retries and saves conflicting messages for review.

## Try it

Python 3.10+ with SQLite. No packages, cloud services or credentials required.

    python3 server.py --demo

Open http://127.0.0.1:8080 in a modern browser. Switch between R01 (kPa) and R02 (bar). Each sends one synthetic sample per second. The chart shows both in kPa. Hover over a point for its time and value. Pause the display for ten seconds, then resume to see the collector catch you up. Stop with Ctrl+C.

The demo seeds two minutes of history and generates a short pressure excursion every minute. The 18,000 kPa marker is arbitrary. All signals are fictional. This is a read-only simulation of rig measurements with no control interface or field validation. Never use it to monitor real equipment.

## Send your own test data

Run a separate collector without the simulator:

    python3 server.py --port 8081 --db replay.db

In another terminal, run this twice:

    curl -H 'Content-Type: application/json' http://127.0.0.1:8081/api/events -d '[{"rig":"R01","ts":1700000000,"pressure":181,"unit":"bar","rpm":118,"flow":32},{}]'

The first request saves one reading and rejects the empty object. The second counts one replay and one more rejection. Visit http://127.0.0.1:8081/api/R01 to inspect the normalized 18,100 kPa reading. The dashboard marks it stale because the timestamp is historical.

## Data contract and trade-offs

- POST /api/events accepts a JSON array of 1–500 events up to 256 KiB. Top-level format errors return 400, incorrect media type returns 415. Valid batches return counts for saved, replayed and rejected rows in one transaction.
- Use R01 or R02, positive Unix seconds (at most five seconds ahead of the collector), pressure in bar or kPa, speed in rpm and flow in L/s. Measurements must be numeric and between 0 and 10 million inclusive. These bounds catch malformed input only.
- SQLite indexes readings by (rig, ts). Pressure rounds to 0.01 kPa. Late packets are sorted by event time. This assumes one reading per rig per second. Faster sensors would need a sequence number or finer timestamps.
- GET /api/R01 and /api/R02 return the latest 120 samples in chronological order plus global reject counts. The browser polls every second. Gaps over five seconds break the line. A stale reading, a paused display and a lost connection have distinct labels.
- The rejects table stores the rejected JSON and reason. Inspect locally with SELECT reason, COUNT(*) FROM rejects GROUP BY reason. The loopback server has no authentication, encryption or retention policy. Use synthetic data only and a fresh database for independent runs.

## Verify

    python3 -m unittest discover -s tests
    python3 replay.py
    node tests/display.js
    node tests/simulation.js

The Python suite covers conversion, threshold equality, partial batches, isolation, replay conflicts, chronological windows and a live HTTP round trip. The in-memory replay exercises the ingestion function directly with 10,600 events (10,000 saved, 500 retries, 100 rejected). This is a correctness check, not a throughput measurement. The optional Node 20+ check runs the dashboard script with simulated browser objects. The simulation test verifies the duration of both scenarios, chart gaps and reproducible history. CI runs all four commands.
