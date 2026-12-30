# NexusOps AI — Enterprise Physical AI Operations Portal

A white-labeled, zero-Docker Enterprise wrapper UI around Rerun's WebGPU/WASM rendering engine (`rerun-sdk 0.47.0`).

## Why a Wrapper UI?

Raw Rerun is built for robotics/ML developers. Enterprise customers and operations leaders need:
- **Zero developer chrome by default** (*Customer View* hides Rerun's top bar, blueprint tree, and selection panels).
- **Executive KPIs & Incident Triage** (Acknowledge alerts, auto-generate Work Orders, export Markdown executive reports).
- **Interactive Scenario Controls** (Adjust simulation depth/cycles and regenerate recordings live).
- **Self-Service `.rrd` Upload** (Drag-and-drop customer robotics recordings directly into the white-labeled viewport).
- **Dual Persona Mode** (1-click switch from *Customer View* to *Engineer View* when deep debugging is needed).

## Run Locally (Zero Docker)

```powershell
.\.venv\Scripts\python.exe enterprise_portal\server.py --prewarm
```

Then open **http://127.0.0.1:8080** in your browser.
`server.py` automatically reuses (or starts) the embedded Rerun Web Engine on `http://127.0.0.1:9090`.

## API Endpoints

- `GET /api/health` — Portal & WebGPU engine status
- `GET /api/usecases` — Enterprise catalog, KPIs, alerts, and uploads
- `POST /api/usecases/<id>/run` — Regenerate `.rrd` live with `{ steps, engineer_mode }`
- `GET /api/recordings/<file>.rrd` — CORS-enabled `.rrd` streaming endpoint
- `POST /api/upload` — Upload custom `.rrd` file (`RRF2` validated)
- `POST /api/alerts/<id>/ack` — Acknowledge alert & create Work Order
- `GET /api/reports/<id>` — Download Executive Markdown report
