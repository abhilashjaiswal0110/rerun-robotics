#!/usr/bin/env python3
"""Stream all 4 Enterprise Rerun use cases into a running Rerun Viewer."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

DEMOS = [
    "01_warehouse_amr_fleet.py",
    "02_factory_qa_maintenance.py",
    "03_geospatial_fleet_inspection.py",
    "04_robotic_arm_workcell.py",
    "05_datacenter_patrol_robot.py",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run all 4 Enterprise Rerun showcase demos.")
    parser.add_argument(
        "--mode",
        choices=["connect", "headless"],
        default="connect",
        help="Stream to an already-running Rerun Viewer (--connect) or validate headless (--headless).",
    )
    parser.add_argument(
        "--only",
        type=int,
        choices=[1, 2, 3, 4, 5],
        default=None,
        help="Run only a single demo (1..5) instead of all five.",
    )
    args = parser.parse_args()

    demo_dir = Path(__file__).parent
    flag = "--connect" if args.mode == "connect" else "--headless"
    selected = [DEMOS[args.only - 1]] if args.only is not None else DEMOS

    for script in selected:
        script_path = demo_dir / script
        print(f"=== Running {script} ({flag}) ===", flush=True)
        res = subprocess.run([sys.executable, str(script_path), flag], check=False)
        if res.returncode != 0:
            print(f"FAILED: {script} (exit code {res.returncode})", file=sys.stderr)
            sys.exit(res.returncode)

    print("ALL 4 ENTERPRISE DEMOS COMPLETED SUCCESSFULLY", flush=True)


if __name__ == "__main__":
    main()
