#!/usr/bin/env python3
"""
Enterprise Use Case 5: AI Data Center Autonomous Thermal Patrol Robot.

Demonstrates Rerun capabilities for Enterprise IT, Hyperscale AI Data Centers, and Sustainability:
- Spatial3DView: Server rack hot/cold aisles (Boxes3D), autonomous patrol robot (Boxes3D +
  Arrows3D + LineStrips3D trail), 3D LiDAR point cloud scan, and onboard thermal Pinhole camera.
- TensorView: 2D Thermal IR rack scan matrix capturing a cooling-fan failure hotspot on Rack B-04.
- TimeSeriesView: Facility PUE (Power Usage Effectiveness), Rack B-04 inlet temp (C), and airflow CFM.
- StateTimelineView: Rack thermal compliance lane (Optimal, Elevated, Hot-Spot, Thermal-Alert).
- TextLogView & TextDocumentView: DCIM alert stream and Executive Sustainability Overview.
"""

from __future__ import annotations

import argparse
from math import pi, sin

import numpy as np

import rerun as rr
import rerun.blueprint as rrb

OVERVIEW_MD = """
# Enterprise Use Case 5: AI Data Center Autonomous Thermal Patrol Robot

**Domain:** Mission-Critical IT, AI GPU Data Centers, Energy & Sustainability (DCIM)

### Capabilities Explored
- **3D Data Center Digital Twin (`Spatial3DView`):** Hot/cold server rack aisles, autonomous thermal patrol robot, 3D LiDAR navigation scan, and onboard IR camera frustum.
- **Rack Thermal IR Matrix (`TensorView`):** Live 32x24 thermal sensor tensor pinpointing an active GPU rack cooling-fan failure on Rack B-04.
- **Energy & Cooling Telemetry (`TimeSeriesView`):** Real-time PUE (Power Usage Effectiveness), Rack B-04 inlet temperature (C), and CRAC airflow (CFM).
- **Thermal Compliance Timeline (`StateTimelineView`):** Synchronized ASHRAE thermal state transitions (`Optimal -> Elevated -> Hot-Spot -> Thermal-Alert`).
- **DCIM Incident Stream (`TextLogView`):** Automated cooling-loop boost and maintenance ticket creation before GPU thermal throttling occurs.
""".strip()


def make_rack_thermal_tensor(step: int, max_temp_c: float) -> np.ndarray:
    """Synthesize a 24x32 thermal IR image of a GPU server rack face."""
    yy, xx = np.mgrid[0:24, 0:32]
    base = 24.0 + 3.0 * np.sin(yy * 0.25)
    # Hotspot on Upper-Right GPU blade (U34-U38)
    dist2 = (xx - 21.0) ** 2 + (yy - 8.0) ** 2
    hotspot = max(0.0, max_temp_c - 26.0) * np.exp(-dist2 / 22.0)
    # Secondary warm exhaust band
    exhaust = 8.0 * np.exp(-((yy - 16.0) ** 2) / 14.0)
    return (base + hotspot + exhaust + 0.4 * sin(step * 0.35)).astype(np.float32)


def log_static() -> list[tuple[float, float, str]]:
    rr.log("overview", rr.TextDocument(OVERVIEW_MD, media_type=rr.MediaType.MARKDOWN), static=True)
    rr.log("datacenter", rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)

    # Raised floor slab
    rr.log(
        "datacenter/floor",
        rr.Boxes3D(
            centers=[[0.0, 0.0, -0.05]],
            half_sizes=[[11.0, 7.0, 0.05]],
            colors=[[215, 222, 232]],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )

    # Two rows of high-density GPU server racks (Row A north, Row B south)
    racks: list[tuple[float, float, str]] = []
    for idx in range(6):
        x = -7.5 + idx * 3.0
        racks.append((x, 3.2, f"Rack A-0{idx + 1}"))
        racks.append((x, -3.2, f"Rack B-0{idx + 1}"))

    rack_colors = []
    for _, _, label in racks:
        if label == "Rack B-04":
            rack_colors.append([220, 70, 60])  # Highlight monitored GPU rack
        else:
            rack_colors.append([55, 72, 96])

    rr.log(
        "datacenter/racks",
        rr.Boxes3D(
            centers=[[x, y, 1.2] for x, y, _ in racks],
            half_sizes=[[0.95, 0.65, 1.2] for _ in racks],
            colors=rack_colors,
            labels=[lbl for _, _, lbl in racks],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )

    # CRAC Cooling Units at East & West ends
    rr.log(
        "datacenter/cooling_units",
        rr.Boxes3D(
            centers=[[-9.8, 0.0, 1.3], [9.8, 0.0, 1.3]],
            half_sizes=[[0.8, 2.2, 1.3], [0.8, 2.2, 1.3]],
            colors=[[34, 166, 219], [34, 166, 219]],
            labels=["CRAC-West", "CRAC-East"],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )

    # Patrol robot onboard thermal camera intrinsics
    rr.log(
        "datacenter/patrol_bot/thermal_cam",
        rr.Pinhole(focal_length=[160.0, 160.0], resolution=[240, 180], image_plane_distance=0.9),
        static=True,
    )

    # Thermal compliance state lane
    rr.log(
        "dcim/states/rack_b04_thermal",
        rr.StateConfiguration(
            values=["optimal", "elevated", "hotspot", "alert"],
            labels=["ASHRAE Optimal", "Elevated", "Hot-Spot Detected", "CRAC Boost Active"],
            colors=np.array([0x22C55EFF, 0x38BDF8FF, 0xF59E0BFF, 0xEF4444FF], dtype=np.uint32),
        ),
        static=True,
    )

    # Telemetry series styling
    rr.log("telemetry/thermal/rack_b04_inlet_c", rr.SeriesLines(names="Rack B-04 Temp (C)", colors=[239, 68, 68], widths=2.5), static=True)
    rr.log("telemetry/thermal/cold_aisle_avg_c", rr.SeriesLines(names="Cold Aisle Avg (C)", colors=[56, 189, 248], widths=2.0), static=True)
    rr.log("telemetry/energy/pue", rr.SeriesLines(names="Facility PUE", colors=[34, 197, 94], widths=2.5), static=True)

    return racks


def run_simulation(steps: int = 120) -> None:
    rng = np.random.default_rng(55)
    trail: list[list[float]] = []
    prev_state = ""

    for step in range(steps):
        t = step * 0.4
        rr.set_time("patrol_time", duration=t)

        # Patrol robot sweeps down the central cold aisle (-8.5m -> +8.5m -> back)
        phase = (step / max(1, steps - 1)) * 2.0
        bot_x = -8.5 + phase * 17.0 if phase <= 1.0 else 8.5 - (phase - 1.0) * 17.0
        bot_y = 0.45 * sin(t * 0.35)
        vx = 1.1 if phase <= 1.0 else -1.1

        # Rack B-04 is at x = +1.5, y = -3.2; hotspot peaks around step 55..85 then cools after CRAC boost
        if step < 35:
            rack_temp = 26.5 + 0.08 * step + float(rng.normal(0, 0.25))
            state = "optimal"
        elif step < 58:
            rack_temp = 29.5 + 0.35 * (step - 35) + float(rng.normal(0, 0.3))
            state = "elevated"
        elif step < 86:
            rack_temp = 37.5 + 0.32 * (step - 58) + float(rng.normal(0, 0.35))
            state = "hotspot"
        else:
            rack_temp = max(27.5, 46.2 - 0.52 * (step - 86) + float(rng.normal(0, 0.25)))
            state = "alert"

        cold_avg = 22.4 + 0.6 * sin(t * 0.15)
        pue = 1.18 + max(0.0, (rack_temp - 30.0) * 0.008)

        # Robot 3D pose + body + LiDAR
        rr.log("datacenter/patrol_bot", rr.Transform3D(translation=[bot_x, bot_y, 0.42]))
        rr.log(
            "datacenter/patrol_bot/chassis",
            rr.Boxes3D(
                centers=[[0.0, 0.0, 0.0]],
                half_sizes=[[0.55, 0.35, 0.38]],
                colors=[[239, 68, 68] if state in ("hotspot", "alert") else [56, 189, 248]],
                labels=["PatrolBot-DC01"],
                fill_mode=rr.components.FillMode.Solid,
            ),
        )
        rr.log(
            "datacenter/patrol_velocity",
            rr.Arrows3D(origins=[[bot_x, bot_y, 0.9]], vectors=[[vx, 0.0, 0.0]], colors=[[56, 189, 248]]),
        )

        trail.append([bot_x, bot_y, 0.06])
        if len(trail) > 60:
            trail.pop(0)
        rr.log("datacenter/patrol_trail", rr.LineStrips3D([trail], colors=[[56, 189, 248]], radii=0.05))

        # 3D LiDAR aisle scan
        angles = np.linspace(0.0, 2.0 * pi, 120, endpoint=False)
        ranges = np.clip(2.4 + 0.7 * np.cos(angles * 2.0) + rng.normal(0, 0.06, 120), 1.0, 3.6)
        pts = np.column_stack(
            [
                bot_x + ranges * np.cos(angles),
                bot_y + ranges * np.sin(angles),
                0.55 + 0.45 * np.sin(angles * 4.0),
            ]
        )
        rr.log("datacenter/lidar_scan", rr.Points3D(pts, colors=[[56, 189, 248]] * 120, radii=0.06))

        # Thermal IR matrix tensor
        thermal_img = make_rack_thermal_tensor(step, rack_temp)
        rr.log("sensors/rack_thermal_ir", rr.Tensor(thermal_img, dim_names=["rack_u", "width"]))

        # Telemetry
        rr.log("telemetry/thermal/rack_b04_inlet_c", rr.Scalars(rack_temp))
        rr.log("telemetry/thermal/cold_aisle_avg_c", rr.Scalars(cold_avg))
        rr.log("telemetry/energy/pue", rr.Scalars(pue))

        # State transitions & DCIM logs
        if state != prev_state:
            rr.log("dcim/states/rack_b04_thermal", rr.StateChange(state=state))
            prev_state = state
            if state == "optimal":
                rr.log("logs/dcim", rr.TextLog("PatrolBot-DC01 started autonomous thermal sweep of GPU Hall 2.", level=rr.TextLogLevel.INFO))
            elif state == "elevated":
                rr.log(
                    "logs/dcim",
                    rr.TextLog(f"Rack B-04 upper blade exhaust rising ({rack_temp:.1f}C). Narrowing IR scan.", level=rr.TextLogLevel.INFO),
                )
            elif state == "hotspot":
                rr.log(
                    "logs/dcim",
                    rr.TextLog(
                        f"WARN: Hot-spot detected on Rack B-04 U36 ({rack_temp:.1f}C). Fan tray #2 RPM drop suspected.",
                        level=rr.TextLogLevel.WARN,
                    ),
                )
            elif state == "alert":
                rr.log(
                    "logs/dcim",
                    rr.TextLog(
                        f"CRITICAL: Auto-triggered CRAC-East airflow boost (+30% CFM) & created DCIM ticket DC-5512 to prevent GPU throttling.",
                        level=rr.TextLogLevel.CRITICAL,
                    ),
                )


def build_blueprint() -> rrb.Blueprint:
    return rrb.Blueprint(
        rrb.Horizontal(
            rrb.Vertical(
                rrb.Spatial3DView(name="3D AI Data Center Digital Twin", origin="/datacenter"),
                rrb.Horizontal(
                    rrb.StateTimelineView(name="Rack B-04 ASHRAE Compliance", origin="/dcim/states"),
                    rrb.TextLogView(name="DCIM Operations Log", origin="/logs/dcim"),
                    column_shares=[3, 2],
                ),
                row_shares=[3, 1],
            ),
            rrb.Vertical(
                rrb.TensorView(name="Rack B-04 Thermal IR Scan (C)", origin="/sensors/rack_thermal_ir"),
                rrb.Tabs(
                    rrb.TimeSeriesView(name="Rack vs Cold Aisle Temp (C)", origin="/telemetry/thermal"),
                    rrb.TimeSeriesView(name="Facility PUE (Energy Efficiency)", origin="/telemetry/energy"),
                    rrb.TextDocumentView(name="Use Case Overview", origin="/overview"),
                ),
                row_shares=[1, 1],
            ),
            column_shares=[3, 2],
        ),
        collapse_panels=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Enterprise Use Case 5: AI Data Center Autonomous Thermal Patrol Robot.")
    rr.script_add_args(parser)
    args = parser.parse_args()

    blueprint = build_blueprint()
    rr.script_setup(args, "enterprise_05_datacenter_patrol_robot", default_blueprint=blueprint)
    log_static()
    run_simulation()
    rr.send_blueprint(blueprint)
    rr.script_teardown(args)


if __name__ == "__main__":
    main()
