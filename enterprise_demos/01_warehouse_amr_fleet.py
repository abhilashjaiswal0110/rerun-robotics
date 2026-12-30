#!/usr/bin/env python3
"""
Enterprise Use Case 1: Smart Warehouse & AMR Fleet Digital Twin.

Demonstrates Rerun capabilities for Supply Chain, Logistics, and Fulfillment Operations:
- Spatial3DView: Warehouse racks, 3 Autonomous Mobile Robots (AMRs), 3D LiDAR point clouds,
  planned vs. actual paths, velocity vectors, safety exclusion zones, and overhead Pinhole camera.
- Spatial2DView: Synthetic overhead camera RGB feed + 2D obstacle/AMR detections + AnnotationContext.
- TimeSeriesView: Battery SoC, linear speed, min safety clearance, and throughput telemetry.
- StateTimelineView: Per-AMR operational state lanes (Transit, Picking, Yielding, Charging).
- GraphView: Live warehouse zone routing topology.
- TextLogView & TextDocumentView: Operational incident stream and Executive Ops overview.
"""

from __future__ import annotations

import argparse
from math import cos, pi, sin, sqrt

import numpy as np

import rerun as rr
import rerun.blueprint as rrb

OVERVIEW_MD = """
# Enterprise Use Case 1: Smart Warehouse & AMR Fleet Digital Twin

**Domain:** Supply Chain, Fulfillment Centers, Autonomous Fleet Operations

### Capabilities Explored
- **3D Digital Twin (`Spatial3DView`):** Warehouse layout, storage racks, 3 moving AMRs, simulated 3D LiDAR scans, velocity vectors, and planned vs. actual trajectories.
- **2D Perception (`Spatial2DView`):** Overhead aisle camera with synchronized 2D detections (`Boxes2D` + `AnnotationContext`).
- **Fleet Telemetry (`TimeSeriesView`):** Real-time battery state-of-charge, speed, safety clearance, and pick throughput.
- **State Machine Timeline (`StateTimelineView`):** Synchronized AMR operational phases (`Transit`, `Picking`, `Yielding`, `Charging`).
- **Zone Topology (`GraphView`):** Directed material-flow graph across Receiving, Storage, Packing, and Charging bays.
- **Audit & Incident Stream (`TextLogView`):** Time-synced `INFO` / `WARN` / `ERROR` operational alerts.
""".strip()

WAREHOUSE_W = 24.0
WAREHOUSE_H = 16.0
IMG_W = 320
IMG_H = 220


def world_to_img(x: float, y: float) -> tuple[float, float]:
    u = ((x + WAREHOUSE_W / 2.0) / WAREHOUSE_W) * IMG_W
    v = ((WAREHOUSE_H / 2.0 - y) / WAREHOUSE_H) * IMG_H
    return u, v


def render_overhead_image(
    amr_positions: list[tuple[float, float]],
    worker_pos: tuple[float, float],
    rack_centers: list[tuple[float, float]],
) -> np.ndarray:
    img = np.full((IMG_H, IMG_W, 3), 235, dtype=np.uint8)

    # Subtle floor grid
    img[::20, :, :] = 220
    img[:, ::20, :] = 220

    # Safety lane stripes
    img[IMG_H // 2 - 2 : IMG_H // 2 + 2, :, :] = [245, 210, 90]

    # Storage racks
    for rx, ry in rack_centers:
        u, v = world_to_img(rx, ry)
        u0, u1 = max(0, int(u - 22)), min(IMG_W, int(u + 22))
        v0, v1 = max(0, int(v - 9)), min(IMG_H, int(v + 9))
        img[v0:v1, u0:u1] = [105, 120, 140]

    # Human worker (orange vest)
    wu, wv = world_to_img(*worker_pos)
    wu_i, wv_i = int(wu), int(wv)
    img[max(0, wv_i - 5) : min(IMG_H, wv_i + 5), max(0, wu_i - 5) : min(IMG_W, wu_i + 5)] = [240, 120, 30]

    # AMRs
    amr_colors = ([45, 130, 230], [40, 185, 110], [160, 85, 230])
    for (ax, ay), color in zip(amr_positions, amr_colors, strict=True):
        au, av = world_to_img(ax, ay)
        au_i, av_i = int(au), int(av)
        img[max(0, av_i - 7) : min(IMG_H, av_i + 7), max(0, au_i - 9) : min(IMG_W, au_i + 9)] = color

    return img


def log_static_scene() -> list[tuple[float, float]]:
    rr.log("overview", rr.TextDocument(OVERVIEW_MD, media_type=rr.MediaType.MARKDOWN), static=True)
    rr.log("warehouse", rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)

    # Annotation classes for 2D camera view
    rr.log(
        "camera/overhead",
        rr.AnnotationContext(
            [
                rr.ClassDescription(info=rr.AnnotationInfo(id=1, label="AMR-Fleet", color=(45, 130, 230))),
                rr.ClassDescription(info=rr.AnnotationInfo(id=2, label="Human-Worker", color=(240, 120, 30))),
                rr.ClassDescription(info=rr.AnnotationInfo(id=3, label="Safety-Alert", color=(230, 50, 50))),
            ]
        ),
        static=True,
    )

    # Floor slab
    rr.log(
        "warehouse/floor",
        rr.Boxes3D(
            centers=[[0.0, 0.0, -0.05]],
            half_sizes=[[WAREHOUSE_W / 2.0, WAREHOUSE_H / 2.0, 0.05]],
            colors=[[225, 230, 236]],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )

    # Storage racks
    rack_centers = [
        (-6.0, 4.5),
        (0.0, 4.5),
        (6.0, 4.5),
        (-6.0, -4.5),
        (0.0, -4.5),
        (6.0, -4.5),
    ]
    rr.log(
        "warehouse/racks",
        rr.Boxes3D(
            centers=[[x, y, 1.5] for x, y in rack_centers],
            half_sizes=[[2.2, 0.85, 1.5] for _ in rack_centers],
            colors=[[90, 108, 130] for _ in rack_centers],
            labels=[f"Rack-{idx + 1}" for idx in range(len(rack_centers))],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )

    # Charging dock & Packing station
    rr.log(
        "warehouse/zones",
        rr.Boxes3D(
            centers=[[-10.5, -5.5, 0.2], [10.5, 5.5, 0.2], [-10.5, 5.5, 0.2]],
            half_sizes=[[1.3, 1.8, 0.2], [1.3, 1.8, 0.2], [1.3, 1.8, 0.2]],
            colors=[[46, 175, 96], [52, 130, 215], [220, 165, 45]],
            labels=["Charging Bay", "Packing & Dispatch", "Receiving Dock"],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )

    # Overhead camera pose & frustum
    rr.log(
        "warehouse/overhead_cam",
        rr.Transform3D(
            translation=[0.0, 0.0, 13.0],
            mat3x3=np.array([[1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, -1.0]]),
        ),
        static=True,
    )
    rr.log(
        "warehouse/overhead_cam",
        rr.Pinhole(focal_length=[220.0, 220.0], resolution=[IMG_W, IMG_H], image_plane_distance=1.6),
        static=True,
    )

    # Zone routing topology graph
    rr.log(
        "topology/warehouse_flow",
        rr.GraphNodes(
            node_ids=["receiving", "aisle_north", "aisle_south", "packing", "charging"],
            labels=["Receiving Dock", "North Aisle", "South Aisle", "Packing & Dispatch", "Charging Bay"],
            colors=[
                [220, 165, 45, 255],
                [70, 135, 225, 255],
                [70, 135, 225, 255],
                [46, 175, 96, 255],
                [160, 85, 230, 255],
            ],
        ),
        static=True,
    )
    rr.log(
        "topology/warehouse_flow",
        rr.GraphEdges(
            edges=[
                ("receiving", "aisle_north"),
                ("receiving", "aisle_south"),
                ("aisle_north", "packing"),
                ("aisle_south", "packing"),
                ("packing", "charging"),
                ("charging", "receiving"),
            ],
            graph_type="directed",
        ),
        static=True,
    )

    # State timeline styling for the 3 AMRs
    state_cfg = rr.StateConfiguration(
        values=["transit", "picking", "yielding", "charging"],
        labels=["Transit", "Picking", "Safety Yield", "Charging"],
        colors=np.array([0x3B82F6FF, 0x22C55EFF, 0xF59E0BFF, 0xA855F7FF], dtype=np.uint32),
    )
    for amr_id in ("amr_01", "amr_02", "amr_03"):
        rr.log(f"fleet/states/{amr_id}", state_cfg, static=True)

    # Time series styling
    rr.log("telemetry/battery/amr_01", rr.SeriesLines(names="AMR-01 Battery (%)", colors=[45, 130, 230]), static=True)
    rr.log("telemetry/battery/amr_02", rr.SeriesLines(names="AMR-02 Battery (%)", colors=[40, 185, 110]), static=True)
    rr.log("telemetry/battery/amr_03", rr.SeriesLines(names="AMR-03 Battery (%)", colors=[160, 85, 230]), static=True)
    rr.log(
        "telemetry/safety/min_clearance_m",
        rr.SeriesLines(names="Min Worker Clearance (m)", colors=[235, 75, 65], widths=2.5),
        static=True,
    )
    rr.log(
        "telemetry/ops/picks_per_hr",
        rr.SeriesLines(names="Fleet Throughput (picks/hr)", colors=[34, 197, 94], widths=2.0),
        static=True,
    )

    return rack_centers


def run_simulation(rack_centers: list[tuple[float, float]], steps: int = 160) -> None:
    rng = np.random.default_rng(7)
    trails: list[list[list[float]]] = [[], [], []]
    prev_states = ["", "", ""]

    for step in range(steps):
        t = step * 0.25
        rr.set_time("sim_time", duration=t)

        # AMR-01: main central corridor loop
        a1_x = -9.5 + (step / steps) * 19.0
        a1_y = 0.7 * sin(t * 0.35)
        a1_vx, a1_vy = 1.4, 0.25 * cos(t * 0.35)

        # AMR-02: north-to-packing loop
        angle2 = t * 0.28
        a2_x = 8.0 * cos(angle2)
        a2_y = 2.0 + 5.2 * sin(angle2)
        a2_vx, a2_vy = -8.0 * 0.28 * sin(angle2), 5.2 * 0.28 * cos(angle2)

        # AMR-03: south aisle -> charging bay
        if step < 110:
            a3_x = 9.0 - (step / 110.0) * 19.5
            a3_y = -2.2 - 3.3 * (step / 110.0)
            a3_vx, a3_vy = -1.2, -0.2
        else:
            a3_x, a3_y = -10.5, -5.5
            a3_vx, a3_vy = 0.0, 0.0

        # Human worker crossing central aisle around step 55..90
        w_x = 0.5 + 1.2 * sin(t * 0.15)
        w_y = -6.0 + ((step % 120) / 120.0) * 12.0

        amr_positions = [(a1_x, a1_y), (a2_x, a2_y), (a3_x, a3_y)]
        amr_vels = [(a1_vx, a1_vy), (a2_vx, a2_vy), (a3_vx, a3_vy)]

        # Safety distance from human worker
        dists = [sqrt((ax - w_x) ** 2 + (ay - w_y) ** 2) for ax, ay in amr_positions]
        min_clearance = min(dists)

        # Slow down AMR-01 if close to worker
        yielding = dists[0] < 3.2
        if yielding:
            amr_vels[0] = (amr_vels[0][0] * 0.25, amr_vels[0][1] * 0.25)

        # Log AMRs as 3D boxes + velocity arrows + trails
        amr_colors = [[45, 130, 230], [40, 185, 110], [160, 85, 230]]
        if yielding:
            amr_colors[0] = [235, 65, 65]

        rr.log(
            "warehouse/amrs",
            rr.Boxes3D(
                centers=[[ax, ay, 0.45] for ax, ay in amr_positions],
                half_sizes=[[0.65, 0.45, 0.45] for _ in amr_positions],
                colors=amr_colors,
                labels=["AMR-01 (YIELD)" if yielding else "AMR-01", "AMR-02", "AMR-03"],
                fill_mode=rr.components.FillMode.Solid,
            ),
        )
        rr.log(
            "warehouse/amr_velocities",
            rr.Arrows3D(
                origins=[[ax, ay, 0.95] for ax, ay in amr_positions],
                vectors=[[vx * 1.2, vy * 1.2, 0.0] for vx, vy in amr_vels],
                colors=amr_colors,
            ),
        )

        for idx, (ax, ay) in enumerate(amr_positions):
            trails[idx].append([ax, ay, 0.08])
            if len(trails[idx]) > 45:
                trails[idx].pop(0)
        rr.log(
            "warehouse/trajectories",
            rr.LineStrips3D(trails, colors=[[45, 130, 230], [40, 185, 110], [160, 85, 230]], radii=0.06),
        )

        # Human worker in 3D
        rr.log(
            "warehouse/worker",
            rr.Cylinders3D(
                centers=[[w_x, w_y, 0.9]],
                lengths=[1.8],
                radii=[0.28],
                colors=[[240, 120, 30]],
                labels=["Worker-14"],
                fill_mode=rr.components.FillMode.Solid,
            ),
        )

        # Simulated 3D LiDAR ring around AMR-01
        num_rays = 140
        angles = np.linspace(0.0, 2.0 * pi, num_rays, endpoint=False)
        ranges = 4.2 + 1.4 * np.sin(angles * 3.0 + t * 0.5) + rng.normal(0.0, 0.08, num_rays)
        lx = a1_x + ranges * np.cos(angles)
        ly = a1_y + ranges * np.sin(angles)
        lz = 0.55 + 0.25 * np.sin(angles * 5.0)
        lidar_pts = np.column_stack([lx, ly, lz])
        # Color LiDAR points by proximity
        norm_r = np.clip((ranges - 2.5) / 3.5, 0.0, 1.0)
        lidar_colors = np.column_stack(
            [
                (255 * (1.0 - norm_r)).astype(np.uint8),
                (180 * norm_r + 50).astype(np.uint8),
                np.full(num_rays, 90, dtype=np.uint8),
            ]
        )
        rr.log("warehouse/amr_01_lidar", rr.Points3D(lidar_pts, colors=lidar_colors, radii=0.07))

        # Overhead 2D camera image + synchronized detections
        img = render_overhead_image(amr_positions, (w_x, w_y), rack_centers)
        rr.log("camera/overhead/image", rr.Image(img))

        mins = []
        sizes = []
        class_ids = []
        det_labels = []
        for idx, (ax, ay) in enumerate(amr_positions):
            u, v = world_to_img(ax, ay)
            mins.append([u - 12, v - 10])
            sizes.append([24, 20])
            is_alert = idx == 0 and yielding
            class_ids.append(3 if is_alert else 1)
            det_labels.append(f"AMR-0{idx + 1} ALERT" if is_alert else f"AMR-0{idx + 1}")

        wu, wv = world_to_img(w_x, w_y)
        mins.append([wu - 9, wv - 9])
        sizes.append([18, 18])
        class_ids.append(2)
        det_labels.append("Worker-14")

        rr.log(
            "camera/overhead/detections",
            rr.Boxes2D(mins=mins, sizes=sizes, class_ids=class_ids, labels=det_labels),
        )

        # Telemetry scalars
        batt1 = max(20.0, 88.0 - t * 0.45)
        batt2 = max(25.0, 74.0 - t * 0.35)
        batt3 = min(100.0, 26.0 - t * 0.25) if step < 110 else min(100.0, 19.0 + (step - 110) * 1.1)
        throughput = 142.0 + 18.0 * sin(t * 0.2) - (25.0 if yielding else 0.0)

        rr.log("telemetry/battery/amr_01", rr.Scalars(batt1))
        rr.log("telemetry/battery/amr_02", rr.Scalars(batt2))
        rr.log("telemetry/battery/amr_03", rr.Scalars(batt3))
        rr.log("telemetry/safety/min_clearance_m", rr.Scalars(min_clearance))
        rr.log("telemetry/ops/picks_per_hr", rr.Scalars(throughput))

        # State transitions
        states = [
            "yielding" if yielding else ("picking" if 40 <= step <= 52 else "transit"),
            "picking" if (step % 50) < 12 else "transit",
            "charging" if step >= 110 else "transit",
        ]
        for idx, (amr_id, st) in enumerate(zip(("amr_01", "amr_02", "amr_03"), states, strict=True)):
            if st != prev_states[idx]:
                rr.log(f"fleet/states/{amr_id}", rr.StateChange(state=st))
                prev_states[idx] = st
                if st == "yielding":
                    rr.log(
                        "logs/ops",
                        rr.TextLog(
                            f"AMR-01 entered SAFETY YIELD: Worker-14 at {min_clearance:.2f}m clearance.",
                            level=rr.TextLogLevel.WARN,
                        ),
                    )
                elif st == "charging":
                    rr.log(
                        "logs/ops",
                        rr.TextLog("AMR-03 docked at Charging Bay (SoC 19%). Fast-charge initiated.", level=rr.TextLogLevel.INFO),
                    )

        if step == 0:
            rr.log("logs/ops", rr.TextLog("Shift B started — 3 AMRs online in Fulfillment Zone East.", level=rr.TextLogLevel.INFO))
        elif step == 125:
            rr.log(
                "logs/ops",
                rr.TextLog("North Aisle congestion cleared; fleet throughput recovered >145 picks/hr.", level=rr.TextLogLevel.INFO),
            )


def build_blueprint() -> rrb.Blueprint:
    return rrb.Blueprint(
        rrb.Horizontal(
            rrb.Vertical(
                rrb.Spatial3DView(name="3D Warehouse Digital Twin", origin="/warehouse"),
                rrb.Horizontal(
                    rrb.StateTimelineView(name="AMR Fleet State Timeline", origin="/fleet/states"),
                    rrb.TextLogView(name="Operations Incident Log", origin="/logs"),
                    column_shares=[3, 2],
                ),
                row_shares=[3, 1],
            ),
            rrb.Vertical(
                rrb.Spatial2DView(name="Overhead Camera + Detections", origin="/camera/overhead"),
                rrb.Tabs(
                    rrb.TimeSeriesView(name="Battery SoC (%)", origin="/telemetry/battery"),
                    rrb.TimeSeriesView(name="Safety Clearance (m)", origin="/telemetry/safety"),
                    rrb.TimeSeriesView(name="Throughput (picks/hr)", origin="/telemetry/ops"),
                    rrb.GraphView(name="Zone Flow Topology", origin="/topology/warehouse_flow"),
                    rrb.TextDocumentView(name="Use Case Overview", origin="/overview"),
                ),
                row_shares=[1, 1],
            ),
            column_shares=[3, 2],
        ),
        collapse_panels=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Enterprise Use Case 1: Smart Warehouse & AMR Fleet Digital Twin.")
    rr.script_add_args(parser)
    args = parser.parse_args()

    blueprint = build_blueprint()
    rr.script_setup(args, "enterprise_01_warehouse_amr_fleet", default_blueprint=blueprint)
    rack_centers = log_static_scene()
    run_simulation(rack_centers)
    rr.send_blueprint(blueprint)
    rr.script_teardown(args)


if __name__ == "__main__":
    main()
