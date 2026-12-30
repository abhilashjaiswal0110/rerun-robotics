#!/usr/bin/env python3
"""
Enterprise Use Case 3: Geospatial Field Fleet & Drone Asset Inspection.

Demonstrates Rerun capabilities for Utilities, Energy, Telecom, and Last-Mile Logistics:
- MapView: Real-world OpenStreetMap tiles with live GPS fleet routes (GeoLineStrings) and
  moving inspection drone + field service van + infrastructure assets (GeoPoints).
- Spatial3DView: 3D wind turbine / telecom tower digital twin (Cylinders3D + Boxes3D),
  orbiting inspection drone with Transform3D + Pinhole camera frustum, and 3D LiDAR point cloud scan.
- TimeSeriesView: Drone altitude (m), wind speed (m/s), RF signal strength (dBm), and battery (%).
- TextLogView & TextDocumentView: Waypoint inspection findings and Enterprise field summary.
"""

from __future__ import annotations

import argparse
from math import cos, pi, sin

import numpy as np

import rerun as rr
import rerun.blueprint as rrb

OVERVIEW_MD = """
# Enterprise Use Case 3: Geospatial Field Fleet & Drone Asset Inspection

**Domain:** Energy & Utilities, Telecom Infrastructure, Field Service & Last-Mile Logistics

### Capabilities Explored
- **Geospatial Map (`MapView`):** Real OpenStreetMap tiles with `GeoLineStrings` flight/delivery corridors and live `GeoPoints` for field vans, drone telemetry, and utility assets.
- **3D Infrastructure Inspection (`Spatial3DView`):** 3D turbine/tower geometry (`Cylinders3D`, `Boxes3D`), orbiting UAV (`Transform3D` + `Pinhole` camera frustum), and incremental 3D LiDAR structural scan (`Points3D`).
- **Flight & RF Telemetry (`TimeSeriesView`):** Synchronized altitude, wind gust speed, LTE/5G link RSSI (dBm), and battery state-of-charge.
- **Automated Field Findings (`TextLogView`):** Time-stamped anomaly detections linked to the exact GPS waypoint and 3D scan pose.
""".strip()

# Base GPS coordinates (San Francisco Bay / industrial waterfront area)
BASE_LAT = 37.7685
BASE_LON = -122.3880

ASSETS = [
    ("Turbine-A1 (Target)", 37.7685, -122.3880, [239, 68, 68]),
    ("Substation-North", 37.7720, -122.3920, [59, 130, 246]),
    ("Tower-East-04", 37.7662, -122.3832, [34, 197, 94]),
    ("Depot-Hub", 37.7645, -122.3945, [168, 85, 247]),
]


def log_static() -> None:
    rr.log("overview", rr.TextDocument(OVERVIEW_MD, media_type=rr.MediaType.MARKDOWN), static=True)
    rr.log("inspection_3d", rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)

    # Static infrastructure assets on the geospatial map
    rr.log(
        "map/assets",
        rr.GeoPoints(
            lat_lon=[[lat, lon] for _, lat, lon, _ in ASSETS],
            colors=[c for _, _, _, c in ASSETS],
            radii=rr.components.Radius.ui_points(8.0),
        ),
        static=True,
    )

    # Planned service van corridor on the map
    van_route = [
        (37.7645, -122.3945),
        (37.7668, -122.3925),
        (37.7692, -122.3910),
        (37.7720, -122.3920),
        (37.7700, -122.3888),
        (37.7685, -122.3880),
        (37.7662, -122.3832),
    ]
    rr.log(
        "map/planned_van_corridor",
        rr.GeoLineStrings(
            lat_lon=[van_route],
            colors=[[59, 130, 246]],
            radii=rr.components.Radius.ui_points(3.0),
        ),
        static=True,
    )

    # 3D Wind Turbine / Tower geometry
    rr.log(
        "inspection_3d/ground",
        rr.Boxes3D(
            centers=[[0.0, 0.0, -0.25]],
            half_sizes=[[18.0, 18.0, 0.25]],
            colors=[[190, 205, 190]],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    # Tower mast
    rr.log(
        "inspection_3d/turbine/mast",
        rr.Cylinders3D(
            centers=[[0.0, 0.0, 14.0]],
            lengths=[28.0],
            radii=[1.1],
            colors=[[220, 225, 232]],
            labels=["Turbine-A1 Mast"],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    # Nacelle housing
    rr.log(
        "inspection_3d/turbine/nacelle",
        rr.Boxes3D(
            centers=[[0.0, 0.8, 28.5]],
            half_sizes=[[1.6, 3.2, 1.4]],
            colors=[[205, 212, 222]],
            labels=["Nacelle"],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    # 3 static blades
    blade_lines = []
    for k in range(3):
        ang = k * (2.0 * pi / 3.0) + 0.35
        bx = 11.5 * cos(ang)
        bz = 28.5 + 11.5 * sin(ang)
        blade_lines.append([[0.0, 4.1, 28.5], [bx, 4.1, bz]])
    rr.log(
        "inspection_3d/turbine/blades",
        rr.LineStrips3D(blade_lines, colors=[[240, 244, 248]] * 3, radii=0.38),
        static=True,
    )

    # Drone camera intrinsics
    rr.log(
        "inspection_3d/drone/camera",
        rr.Pinhole(focal_length=[240.0, 240.0], resolution=[320, 240], image_plane_distance=1.8),
        static=True,
    )

    # Telemetry series styling
    rr.log("telemetry/flight/altitude_m", rr.SeriesLines(names="UAV Altitude (m)", colors=[59, 130, 246], widths=2.0), static=True)
    rr.log("telemetry/flight/wind_mps", rr.SeriesLines(names="Wind Speed (m/s)", colors=[245, 158, 11], widths=2.0), static=True)
    rr.log("telemetry/link/rssi_dbm", rr.SeriesLines(names="5G Link RSSI (dBm)", colors=[34, 197, 94], widths=2.0), static=True)
    rr.log("telemetry/flight/battery_pct", rr.SeriesLines(names="UAV Battery (%)", colors=[168, 85, 247], widths=2.0), static=True)


def run_simulation(steps: int = 120) -> None:
    rng = np.random.default_rng(19)
    drone_gps_track: list[tuple[float, float]] = []
    drone_3d_track: list[list[float]] = []
    accumulated_scan_pts: list[np.ndarray] = []
    accumulated_scan_cols: list[np.ndarray] = []

    van_waypoints = np.array(
        [
            [37.7645, -122.3945],
            [37.7668, -122.3925],
            [37.7692, -122.3910],
            [37.7720, -122.3920],
            [37.7700, -122.3888],
            [37.7685, -122.3880],
            [37.7662, -122.3832],
        ]
    )

    for step in range(steps):
        t = step * 0.5
        rr.set_time("mission_time", duration=t)

        # Spiral drone orbit around Turbine-A1
        theta = (step / steps) * 4.0 * pi
        radius_m = 10.5 + 1.5 * sin(theta * 0.5)
        alt_m = 6.0 + (step / steps) * 26.0
        dx = radius_m * cos(theta)
        dy = radius_m * sin(theta)

        # Convert local meter offset to GPS lat/lon around BASE_LAT/BASE_LON
        d_lat = BASE_LAT + (dy * 0.000018)
        d_lon = BASE_LON + (dx * 0.000022)
        drone_gps_track.append((d_lat, d_lon))
        drone_3d_track.append([dx, dy, alt_m])

        # Interpolate field service van along waypoints
        frac = (step / max(1, steps - 1)) * (len(van_waypoints) - 1)
        seg_i = min(int(frac), len(van_waypoints) - 2)
        alpha = frac - seg_i
        van_pos = van_waypoints[seg_i] * (1.0 - alpha) + van_waypoints[seg_i + 1] * alpha

        # Update geospatial map
        rr.log(
            "map/live_vehicles",
            rr.GeoPoints(
                lat_lon=[[d_lat, d_lon], [float(van_pos[0]), float(van_pos[1])]],
                colors=[[245, 158, 11], [14, 165, 233]],
                radii=rr.components.Radius.ui_points(7.5),
            ),
        )
        rr.log(
            "map/drone_orbit_track",
            rr.GeoLineStrings(
                lat_lon=[drone_gps_track],
                colors=[[245, 158, 11]],
                radii=rr.components.Radius.ui_points(2.5),
            ),
        )

        # Update 3D drone pose pointing inward toward turbine mast
        forward = np.array([-dx, -dy, 0.0])
        forward /= np.linalg.norm(forward) + 1e-6
        up = np.array([0.0, 0.0, 1.0])
        right = np.cross(forward, up)
        right /= np.linalg.norm(right) + 1e-6
        # Camera frame: +Z forward, +X right, +Y down
        rot = np.column_stack([right, -up, forward])

        rr.log("inspection_3d/drone", rr.Transform3D(translation=[dx, dy, alt_m], mat3x3=rot))
        rr.log(
            "inspection_3d/drone/body",
            rr.Boxes3D(
                centers=[[0.0, 0.0, 0.0]],
                half_sizes=[[0.55, 0.25, 0.55]],
                colors=[[245, 158, 11]],
                labels=["UAV-Inspector-02"],
                fill_mode=rr.components.FillMode.Solid,
            ),
        )
        rr.log("inspection_3d/drone_path", rr.LineStrips3D([drone_3d_track], colors=[[245, 158, 11]], radii=0.08))

        # Incremental LiDAR scan slice on the turbine surface
        n_slice = 30
        ang_slice = theta + rng.uniform(-0.35, 0.35, n_slice)
        z_slice = np.clip(alt_m + rng.uniform(-0.9, 0.9, n_slice), 0.5, 29.5)
        r_slice = 1.15 + rng.normal(0.0, 0.04, n_slice)
        pts = np.column_stack([r_slice * np.cos(ang_slice), r_slice * np.sin(ang_slice), z_slice])

        # Highlight synthetic corrosion/delamination hotspot around z=22..25m
        is_anomaly = (z_slice > 22.0) & (z_slice < 25.0) & (np.cos(ang_slice) > 0.3)
        cols = np.where(is_anomaly[:, None], np.array([239, 68, 68], dtype=np.uint8), np.array([56, 189, 248], dtype=np.uint8))
        accumulated_scan_pts.append(pts)
        accumulated_scan_cols.append(cols)
        rr.log(
            "inspection_3d/lidar_scan",
            rr.Points3D(np.vstack(accumulated_scan_pts), colors=np.vstack(accumulated_scan_cols), radii=0.12),
        )

        # Telemetry
        wind_mps = 6.2 + 2.8 * sin(t * 0.22) + float(rng.normal(0, 0.3))
        rssi_dbm = -68.0 - 0.18 * alt_m + float(rng.normal(0, 1.2))
        batt_pct = max(18.0, 96.0 - (step / steps) * 42.0)

        rr.log("telemetry/flight/altitude_m", rr.Scalars(alt_m))
        rr.log("telemetry/flight/wind_mps", rr.Scalars(wind_mps))
        rr.log("telemetry/link/rssi_dbm", rr.Scalars(rssi_dbm))
        rr.log("telemetry/flight/battery_pct", rr.Scalars(batt_pct))

        # Field logs
        if step == 0:
            rr.log("logs/field", rr.TextLog("UAV-Inspector-02 launched from Depot-Hub; Service Van en route.", level=rr.TextLogLevel.INFO))
        elif step == 45:
            rr.log("logs/field", rr.TextLog("Mid-mast LiDAR pass complete (10m-18m). Structural integrity nominal.", level=rr.TextLogLevel.INFO))
        elif step == 82:
            rr.log(
                "logs/field",
                rr.TextLog(
                    "WARN: Surface coating anomaly detected on Turbine-A1 mast (z=23.4m, east face). Tagged in 3D scan.",
                    level=rr.TextLogLevel.WARN,
                ),
            )
        elif step == 115:
            rr.log(
                "logs/field",
                rr.TextLog("Nacelle & blade root inspection complete. Returning to Service Van landing pad.", level=rr.TextLogLevel.INFO),
            )


def build_blueprint() -> rrb.Blueprint:
    return rrb.Blueprint(
        rrb.Horizontal(
            rrb.Vertical(
                rrb.MapView(name="Geospatial Fleet & UAV Map", origin="/map"),
                rrb.TextLogView(name="Field Inspection Log", origin="/logs/field"),
                row_shares=[3, 1],
            ),
            rrb.Vertical(
                rrb.Spatial3DView(name="3D Turbine Inspection & LiDAR Scan", origin="/inspection_3d"),
                rrb.Tabs(
                    rrb.TimeSeriesView(name="Flight Telemetry (Alt / Wind / Battery)", origin="/telemetry/flight"),
                    rrb.TimeSeriesView(name="5G RF Link RSSI (dBm)", origin="/telemetry/link"),
                    rrb.TextDocumentView(name="Use Case Overview", origin="/overview"),
                ),
                row_shares=[3, 2],
            ),
            column_shares=[1, 1],
        ),
        collapse_panels=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Enterprise Use Case 3: Geospatial Field Fleet & Drone Asset Inspection.")
    rr.script_add_args(parser)
    args = parser.parse_args()

    blueprint = build_blueprint()
    rr.script_setup(args, "enterprise_03_geospatial_fleet_inspection", default_blueprint=blueprint)
    log_static()
    run_simulation()
    rr.send_blueprint(blueprint)
    rr.script_teardown(args)


if __name__ == "__main__":
    main()
