#!/usr/bin/env python3
"""
Enterprise Physical AI Operations Portal Server.

Runs a self-contained, zero-Docker Enterprise wrapper UI on http://127.0.0.1:8080
that embeds the Rerun Web Viewer (http://127.0.0.1:9090) as a white-labeled rendering engine.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import socket
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import rerun as rr

from scenario_engine import CACHE_DIR, USE_CASES, build_kpis_and_alerts, generate_recording

PORTAL_DIR = Path(__file__).resolve().parent
STATIC_DIR = PORTAL_DIR / "static"
UPLOAD_DIR = CACHE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
WO_LEDGER_FILE = CACHE_DIR / "work_orders.json"


def _load_alert_state() -> dict[str, dict[str, Any]]:
    if WO_LEDGER_FILE.is_file():
        try:
            data = json.loads(WO_LEDGER_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {}


def _save_alert_state(state: dict[str, dict[str, Any]]) -> None:
    try:
        WO_LEDGER_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except OSError:
        pass


# Persistent alert acknowledgement & work order ledger
ALERT_STATE: dict[str, dict[str, Any]] = _load_alert_state()
CUSTOM_UPLOADS: list[dict[str, Any]] = []
RERUN_WEB_PORT = 9090


def _is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((host, port)) == 0


def ensure_rerun_web_engine(port: int = 9090) -> str:
    """Reuse an already-running Rerun Web Viewer or launch one in-process."""
    if not _is_port_open("127.0.0.1", port):
        print(f"[Portal] Starting embedded Rerun Web Engine on http://127.0.0.1:{port} ...", flush=True)
        rr.serve_web_viewer(bind_ip="127.0.0.1", web_port=port, open_browser=False)
        time.sleep(0.4)
    else:
        print(f"[Portal] Connected to existing Rerun Web Engine on http://127.0.0.1:{port}", flush=True)
    return f"http://127.0.0.1:{port}"


class EnterprisePortalHandler(BaseHTTPRequestHandler):
    server_version = "EnterprisePhysicalAIPortal/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output clean and readable
        print(f"[HTTP] {self.address_string()} - {format % args}", flush=True)

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, HEAD")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Filename")

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, data: bytes, content_type: str, status: int = HTTPStatus.OK, *, head_only: bool = False) -> None:
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def do_HEAD(self) -> None:
        self._handle_get(head_only=True)

    def do_GET(self) -> None:
        self._handle_get(head_only=False)

    def _handle_get(self, *, head_only: bool) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json(
                {
                    "status": "healthy",
                    "portal": "Enterprise Physical AI Operations Hub",
                    "rerun_engine_url": f"http://127.0.0.1:{RERUN_WEB_PORT}",
                    "rerun_engine_online": _is_port_open("127.0.0.1", RERUN_WEB_PORT),
                    "docker_required": False,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return

        if path == "/api/usecases":
            catalog = []
            for uc in USE_CASES.values():
                kpis, alerts = build_kpis_and_alerts(uc.id, uc.default_steps)
                enriched_alerts = []
                for alert in alerts:
                    state = ALERT_STATE.get(alert["id"], {})
                    enriched_alerts.append({**alert, **state})
                catalog.append(
                    {
                        "id": uc.id,
                        "code": uc.code,
                        "title": uc.title,
                        "subtitle": uc.subtitle,
                        "domain": uc.domain,
                        "site": uc.site,
                        "icon": uc.icon,
                        "default_steps": uc.default_steps,
                        "min_steps": uc.min_steps,
                        "max_steps": uc.max_steps,
                        "step_label": uc.step_label,
                        "capabilities": uc.capabilities,
                        "executive_pitch": uc.executive_pitch,
                        "presets": uc.presets,
                        "roi_model": uc.roi_model,
                        "tour": uc.tour,
                        "tech_integration": uc.tech_integration,
                        "kpis": kpis,
                        "alerts": enriched_alerts,
                    }
                )
            self._send_json(
                {
                    "rerun_engine_url": f"http://127.0.0.1:{RERUN_WEB_PORT}",
                    "usecases": catalog,
                    "uploads": CUSTOM_UPLOADS,
                }
            )
            return

        if path.startswith("/api/recordings/"):
            filename = path.removeprefix("/api/recordings/")
            if not re.fullmatch(r"[A-Za-z0-9._-]+", filename):
                self._send_json({"error": "Invalid recording filename"}, HTTPStatus.BAD_REQUEST)
                return
            candidate = CACHE_DIR / filename
            if not candidate.is_file():
                candidate = UPLOAD_DIR / filename
            if not candidate.is_file():
                self._send_json({"error": f"Recording not found: {filename}"}, HTTPStatus.NOT_FOUND)
                return
            data = candidate.read_bytes()
            self._send_bytes(data, "application/octet-stream", head_only=head_only)
            return

        if path.startswith("/api/reports/"):
            uc_id = path.removeprefix("/api/reports/")
            if uc_id not in USE_CASES:
                self._send_json({"error": f"Unknown use case: {uc_id}"}, HTTPStatus.NOT_FOUND)
                return
            uc = USE_CASES[uc_id]
            kpis, alerts = build_kpis_and_alerts(uc_id, uc.default_steps)
            roi = uc.roi_model
            annual_savings = roi["default_units"] * roi["savings_per_unit_usd"]
            lines = [
                f"# Executive Operations & ROI Report — {uc.title} ({uc.code})",
                "",
                f"- **Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                f"- **Enterprise Domain:** {uc.domain}",
                f"- **Facility / Site:** {uc.site}",
                "",
                "## Executive Summary",
                uc.executive_pitch,
                "",
                "## Quantified Business Impact (Baseline Rollout)",
                f"- **Rollout Scale:** {roi['default_units']} {roi['unit_label']}",
                f"- **Estimated Annualized Savings:** ${annual_savings:,.0f} / year",
                f"- **MTTR Improvement:** {roi['mttr_before']} -> {roi['mttr_after']}",
                f"- **Unplanned Downtime Avoided:** {roi['downtime_avoided_pct']}%",
                f"- **Estimated Payback Period:** {roi['payback_months']} months",
                "",
                "## Before vs. After Physical AI (NexusOps Hub)",
                "| Operational Metric | Traditional Siloed Tools | NexusOps Physical AI Hub |",
                "| :--- | :--- | :--- |",
                *[f"| {row['metric']} | {row['legacy']} | {row['nexusops']} |" for row in roi["before_after"]],
                "",
                "## Key Performance Indicators",
                *[f"- **{k['label']}:** {k['value']} ({k['delta']})" for k in kpis],
                "",
                "## Enterprise Integration Protocols",
                ", ".join(uc.tech_integration["protocols"]),
                "",
                "## Incident & Alert Ledger",
            ]
            for a in alerts:
                st = ALERT_STATE.get(a["id"], {})
                status_str = f"ACKNOWLEDGED (Work Order: {st.get('work_order', 'N/A')})" if st.get("acknowledged") else "OPEN"
                lines.append(
                    f"- **[{a['severity']}] {a['id']} ({a['timestamp']} — {a['asset']})** [{status_str}]: "
                    f"{a['message']} | *Action:* {a['recommended_action']}"
                )
            md_bytes = ("\n".join(lines) + "\n").encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self._send_cors_headers()
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{uc_id}_executive_report.md"')
            self.send_header("Content-Length", str(len(md_bytes)))
            self.end_headers()
            if not head_only:
                self.wfile.write(md_bytes)
            return

        # Static frontend assets
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        static_file = (STATIC_DIR / rel).resolve()
        if not str(static_file).startswith(str(STATIC_DIR.resolve())) or not static_file.is_file():
            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            return

        mime, _ = mimetypes.guess_type(str(static_file))
        self._send_bytes(static_file.read_bytes(), mime or "application/octet-stream", head_only=head_only)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/usecases/") and path.endswith("/run"):
            uc_id = path.removeprefix("/api/usecases/").removesuffix("/run")
            if uc_id not in USE_CASES:
                self._send_json({"error": f"Unknown use case: {uc_id}"}, HTTPStatus.NOT_FOUND)
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                body = {}
            preset = body.get("preset")
            steps = body.get("steps")
            if steps is None and preset in USE_CASES[uc_id].presets:
                steps = USE_CASES[uc_id].presets[preset]
            engineer_mode = bool(body.get("engineer_mode", False))
            result = generate_recording(uc_id, steps=steps, engineer_mode=engineer_mode)
            # Merge alert ack state
            for alert in result["alerts"]:
                alert.update(ALERT_STATE.get(alert["id"], {}))
            self._send_json(result)
            return

        if path.startswith("/api/alerts/") and path.endswith("/ack"):
            alert_id = path.removeprefix("/api/alerts/").removesuffix("/ack")
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                body = {}
            wo_num = f"WO-{abs(hash(alert_id)) % 9000 + 1000}"
            ALERT_STATE[alert_id] = {
                "acknowledged": True,
                "acknowledged_by": body.get("operator", "Enterprise Ops Lead"),
                "acknowledged_at": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
                "work_order": wo_num if body.get("create_work_order", True) else None,
            }
            _save_alert_state(ALERT_STATE)
            self._send_json({"id": alert_id, **ALERT_STATE[alert_id]})
            return

        if path == "/api/upload":
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 100 * 1024 * 1024:
                self._send_json({"error": "Upload size must be between 1 byte and 100 MB."}, HTTPStatus.BAD_REQUEST)
                return
            data = self.rfile.read(length)
            if not data.startswith(b"RRF2"):
                self._send_json({"error": "Invalid file: expected a Rerun .rrd recording (RRF2 header)."}, HTTPStatus.BAD_REQUEST)
                return
            orig_name = self.headers.get("X-Filename", f"upload_{int(time.time())}.rrd")
            safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(orig_name).name)
            if not safe_name.endswith(".rrd"):
                safe_name += ".rrd"
            dest = UPLOAD_DIR / safe_name
            dest.write_bytes(data)
            entry = {
                "filename": safe_name,
                "recording_url": f"/api/recordings/{safe_name}",
                "size_bytes": len(data),
                "uploaded_at": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
            }
            CUSTOM_UPLOADS[:] = [u for u in CUSTOM_UPLOADS if u["filename"] != safe_name]
            CUSTOM_UPLOADS.insert(0, entry)
            self._send_json(entry, HTTPStatus.CREATED)
            return

        self._send_json({"error": "Endpoint not found"}, HTTPStatus.NOT_FOUND)


def main() -> None:
    global RERUN_WEB_PORT

    parser = argparse.ArgumentParser(description="Enterprise Physical AI Operations Portal")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--rerun-port", type=int, default=9090)
    parser.add_argument("--prewarm", action="store_true", help="Pre-generate default Customer Mode recordings on startup.")
    args = parser.parse_args()

    RERUN_WEB_PORT = args.rerun_port
    ensure_rerun_web_engine(RERUN_WEB_PORT)

    if args.prewarm:
        print("[Portal] Pre-warming default Enterprise recordings...", flush=True)
        for uc_id in USE_CASES:
            info = generate_recording(uc_id, engineer_mode=False)
            print(f"  - {uc_id}: {info['filename']} ({info['size_bytes']:,} bytes in {info['generated_ms']} ms)", flush=True)

    server = ThreadingHTTPServer((args.host, args.port), EnterprisePortalHandler)
    print(f"[Portal] Enterprise Physical AI Operations Hub ready at http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Portal] Shutting down...", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
