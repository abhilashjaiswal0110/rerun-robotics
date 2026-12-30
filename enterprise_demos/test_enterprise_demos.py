#!/usr/bin/env python3
"""
Automated verification suite for the 4 Enterprise Rerun Showcase demos.

Verifies:
1. Each demo runs cleanly to completion with exit code 0 and zero Python errors.
2. Each demo writes a valid, non-empty `.rrd` recording file with the Rerun `RRF2` header.
3. Each demo's blueprint and simulation functions execute cleanly without exceptions.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

DEMO_DIR = Path(__file__).parent
DEMOS = [
    ("01_warehouse_amr_fleet.py", 50_000),
    ("02_factory_qa_maintenance.py", 100_000),
    ("03_geospatial_fleet_inspection.py", 20_000),
    ("04_robotic_arm_workcell.py", 50_000),
    ("05_datacenter_patrol_robot.py", 50_000),
]


def verify_all() -> None:
    failures: list[str] = []

    with tempfile.TemporaryDirectory(prefix="rerun_enterprise_test_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        for script_name, min_bytes in DEMOS:
            script_path = DEMO_DIR / script_name
            rrd_path = tmp_path / f"{script_path.stem}.rrd"

            print(f"[TEST] Running {script_name} -> {rrd_path.name} ...", flush=True)
            proc = subprocess.run(
                [sys.executable, str(script_path), "--save", str(rrd_path)],
                capture_output=True,
                text=True,
                check=False,
            )

            if proc.returncode != 0:
                failures.append(f"{script_name}: exited with code {proc.returncode}\nSTDERR:\n{proc.stderr}")
                continue

            if not rrd_path.is_file():
                failures.append(f"{script_name}: did not produce .rrd file at {rrd_path}")
                continue

            size = rrd_path.stat().st_size
            header = rrd_path.read_bytes()[:4]
            if size < min_bytes:
                failures.append(f"{script_name}: .rrd too small ({size} bytes < {min_bytes} bytes)")
                continue

            if header != b"RRF2":
                failures.append(f"{script_name}: invalid RRD magic header {header!r} (expected b'RRF2')")
                continue

            print(f"  [PASS] {script_name}: valid RRF2 recording ({size:,} bytes)", flush=True)

    if failures:
        print("\n=== TEST FAILURES ===", file=sys.stderr)
        for fail in failures:
            print(fail, file=sys.stderr)
        sys.exit(1)

    print("\nALL 4 ENTERPRISE DEMOS PASSED AUTOMATED RRD VERIFICATION!", flush=True)


if __name__ == "__main__":
    verify_all()
