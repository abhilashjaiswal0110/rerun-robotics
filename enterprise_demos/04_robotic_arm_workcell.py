#!/usr/bin/env python3
"""
Enterprise Use Case 4: Industrial Robotic Arm Workcell & AI Policy Evaluation.

Demonstrates Rerun capabilities for Industrial Robotics & Embodied AI:
- Spatial3DView: Kinematic 6-DOF robotic arm using nested Transform3D parent-child frames
  with TransformAxes3D, moving workpieces (Boxes3D), end-effector trajectory (LineStrips3D),
  and wrist-mounted Pinhole camera frustum.
- Spatial2DView: Wrist-mounted RGB Image + grasp target Points2D/Boxes2D + DepthImage.
- StateTimelineView: Pick-and-place FSM phases (Detect, Approach, Grasp, Lift, Place, Verify).
- TimeSeriesView: Joint angles (rad), torque/effort (Nm), and AI grasp confidence score.
- BarChartView: AI policy cycle-time & success benchmark across 4 candidate models.
- GraphView: Workcell execution FSM graph.
- TextLogView & TextDocumentView: Policy evaluation events and Executive Evaluation Scorecard.
"""

from __future__ import annotations

import argparse
from math import cos, pi, sin

import numpy as np

import rerun as rr
import rerun.blueprint as rrb

SCORECARD_MD = """
# Enterprise Use Case 4: Industrial Robotic Arm Workcell & AI Policy Evaluation

**Domain:** Industrial Automation, Robotic Manipulation, Embodied AI / Policy Benchmarking

### Capabilities Explored
- **Kinematic 3D Hierarchy (`Spatial3DView`):** Nested parent-child `Transform3D` joints (`base -> shoulder -> elbow -> wrist -> gripper`) with `TransformAxes3D`, live workpiece transfer, and wrist `Pinhole` frustum.
- **Eye-in-Hand Vision (`Spatial2DView`):** Synthetic wrist RGB camera (`Image`) + AI grasp keypoint (`Points2D`) + grasp box (`Boxes2D`).
- **Execution FSM Timeline (`StateTimelineView`):** Synchronized pick-and-place state lanes (`Detect -> Approach -> Grasp -> Lift -> Place -> Verify`).
- **Joint & Policy Telemetry (`TimeSeriesView`):** Joint angles, motor torque/effort, and vision-language-action grasp confidence.
- **Model Benchmark (`BarChartView`):** Cycle-time & grasp-success comparison across candidate AI policies (v1 Baseline through v4 Production).
- **FSM Topology (`GraphView`):** Directed workcell state graph.
""".strip()

IMG_W = 240
IMG_H = 180


def make_wrist_camera_frame(phase: str, progress: float) -> tuple[np.ndarray, float, float]:
    """Synthesize an eye-in-hand camera image zooming onto the target box during approach/grasp."""
    img = np.full((IMG_H, IMG_W, 3), 215, dtype=np.uint8)
    # Conveyor table grid
    img[::24, :, :] = 195
    img[:, ::24, :] = 195

    zoom = 1.0
    if phase == "approach":
        zoom = 1.0 + 0.8 * progress
    elif phase in ("grasp", "lift"):
        zoom = 1.85
    elif phase == "place":
        zoom = 1.5 - 0.5 * progress

    cx = IMG_W / 2.0 + (18.0 * (1.0 - progress) if phase == "approach" else 0.0)
    cy = IMG_H / 2.0 + (10.0 * (1.0 - progress) if phase == "approach" else 0.0)
    half_w = int(26 * zoom)
    half_h = int(20 * zoom)

    x0, x1 = max(0, int(cx - half_w)), min(IMG_W, int(cx + half_w))
    y0, y1 = max(0, int(cy - half_h)), min(IMG_H, int(cy + half_h))
    img[y0:y1, x0:x1] = [52, 130, 215]

    # Gripper fingers visible at left/right edges when closing
    if phase in ("grasp", "lift"):
        img[IMG_H // 2 - 10 : IMG_H // 2 + 10, 0:26] = [65, 70, 80]
        img[IMG_H // 2 - 10 : IMG_H // 2 + 10, IMG_W - 26 : IMG_W] = [65, 70, 80]

    return img, cx, cy


def log_static() -> None:
    rr.log("scorecard", rr.TextDocument(SCORECARD_MD, media_type=rr.MediaType.MARKDOWN), static=True)
    rr.log("workcell", rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)

    # Workcell table & source/destination bins
    rr.log(
        "workcell/table",
        rr.Boxes3D(
            centers=[[0.0, 0.0, -0.05]],
            half_sizes=[[1.6, 1.2, 0.05]],
            colors=[[220, 224, 230]],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    rr.log(
        "workcell/bins",
        rr.Boxes3D(
            centers=[[0.85, -0.45, 0.08], [0.85, 0.45, 0.08]],
            half_sizes=[[0.25, 0.25, 0.08], [0.25, 0.25, 0.08]],
            colors=[[90, 145, 220], [56, 185, 115]],
            labels=["Inbound Bin (Pick)", "Outbound Bin (Place)"],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )

    # Robot base pedestal
    rr.log(
        "workcell/robot/base",
        rr.Cylinders3D(
            centers=[[0.0, 0.0, 0.12]],
            lengths=[0.24],
            radii=[0.18],
            colors=[[70, 76, 88]],
            labels=["Arm Base"],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    rr.log("workcell/robot/base", rr.TransformAxes3D(axis_length=0.25), static=True)

    # Static link geometries attached to each kinematic joint frame
    rr.log(
        "workcell/robot/base/shoulder/upper_arm",
        rr.Boxes3D(
            centers=[[0.0, 0.0, 0.35]],
            half_sizes=[[0.06, 0.06, 0.35]],
            colors=[[235, 125, 35]],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    rr.log(
        "workcell/robot/base/shoulder/elbow/forearm",
        rr.Boxes3D(
            centers=[[0.32, 0.0, 0.0]],
            half_sizes=[[0.32, 0.048, 0.048]],
            colors=[[245, 158, 11]],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    rr.log(
        "workcell/robot/base/shoulder/elbow/wrist/gripper",
        rr.Boxes3D(
            centers=[[0.09, 0.0, 0.0]],
            half_sizes=[[0.09, 0.07, 0.04]],
            colors=[[55, 65, 81]],
            labels=["Gripper"],
            fill_mode=rr.components.FillMode.Solid,
        ),
        static=True,
    )
    rr.log(
        "workcell/robot/base/shoulder/elbow/wrist/camera",
        rr.Pinhole(focal_length=[180.0, 180.0], resolution=[IMG_W, IMG_H], image_plane_distance=0.18),
        static=True,
    )

    # Workcell FSM Graph
    rr.log(
        "fsm/graph",
        rr.GraphNodes(
            node_ids=["detect", "approach", "grasp", "lift", "place", "verify"],
            labels=["1. Detect", "2. Approach", "3. Grasp", "4. Lift", "5. Place", "6. Verify"],
            colors=[
                [59, 130, 246, 255],
                [14, 165, 233, 255],
                [245, 158, 11, 255],
                [168, 85, 247, 255],
                [34, 197, 94, 255],
                [16, 185, 129, 255],
            ],
        ),
        static=True,
    )
    rr.log(
        "fsm/graph",
        rr.GraphEdges(
            edges=[
                ("detect", "approach"),
                ("approach", "grasp"),
                ("grasp", "lift"),
                ("lift", "place"),
                ("place", "verify"),
                ("verify", "detect"),
            ],
            graph_type="directed",
        ),
        static=True,
    )

    # State timeline config
    rr.log(
        "fsm/timeline/phase",
        rr.StateConfiguration(
            values=["detect", "approach", "grasp", "lift", "place", "verify"],
            labels=["Detect", "Approach", "Grasp", "Lift", "Place", "Verify"],
            colors=np.array([0x3B82F6FF, 0x0EA5E9FF, 0xF59E0BFF, 0xA855F7FF, 0x22C55EFF, 0x10B981FF], dtype=np.uint32),
        ),
        static=True,
    )

    # Telemetry series styling
    rr.log("telemetry/joints/q1_yaw", rr.SeriesLines(names="Joint 1 Yaw (rad)", colors=[59, 130, 246]), static=True)
    rr.log("telemetry/joints/q2_pitch", rr.SeriesLines(names="Joint 2 Shoulder (rad)", colors=[245, 158, 11]), static=True)
    rr.log("telemetry/joints/q3_elbow", rr.SeriesLines(names="Joint 3 Elbow (rad)", colors=[168, 85, 247]), static=True)
    rr.log(
        "telemetry/policy/grasp_confidence",
        rr.SeriesLines(names="AI Grasp Confidence (0-1)", colors=[34, 197, 94], widths=2.5),
        static=True,
    )
    rr.log(
        "telemetry/policy/wrist_torque_nm",
        rr.SeriesLines(names="Wrist Torque (Nm)", colors=[239, 68, 68], widths=2.0),
        static=True,
    )

    # Policy benchmark bar chart (success rate % across 4 policies)
    rr.log(
        "benchmark/policy_success_pct",
        rr.BarChart(np.array([78.5, 86.2, 92.8, 97.4], dtype=np.float32)),
        static=True,
    )


def run_simulation(cycles: int = 2, steps_per_cycle: int = 72) -> None:
    rng = np.random.default_rng(101)
    ee_trail: list[list[float]] = []
    prev_phase = ""
    phases = ["detect", "approach", "grasp", "lift", "place", "verify"]

    total_steps = cycles * steps_per_cycle
    for step in range(total_steps):
        t = step * 0.1
        rr.set_time("cycle_time", duration=t)

        cycle_idx = step // steps_per_cycle
        local_step = step % steps_per_cycle
        phase_idx = min(len(phases) - 1, int((local_step / steps_per_cycle) * len(phases)))
        phase = phases[phase_idx]
        phase_len = steps_per_cycle / len(phases)
        progress = (local_step - phase_idx * phase_len) / phase_len

        # Compute smooth joint angles for pick-and-place trajectory
        if phase == "detect":
            q1, q2, q3 = -0.45, 0.15, 0.35
        elif phase == "approach":
            q1 = -0.45
            q2 = 0.15 + 0.32 * progress
            q3 = 0.35 + 0.25 * progress
        elif phase == "grasp":
            q1, q2, q3 = -0.45, 0.47, 0.60
        elif phase == "lift":
            q1 = -0.45 + 0.90 * progress
            q2 = 0.47 - 0.30 * sin(progress * pi)
            q3 = 0.60 - 0.20 * sin(progress * pi)
        elif phase == "place":
            q1 = 0.45
            q2 = 0.47 - 0.18 * progress
            q3 = 0.60 - 0.20 * progress
        else:  # verify
            q1 = 0.45 - 0.90 * progress
            q2 = 0.29 - 0.14 * progress
            q3 = 0.40 - 0.05 * progress

        # Log nested Transform3D kinematic hierarchy
        rr.log(
            "workcell/robot/base/shoulder",
            rr.Transform3D(
                translation=[0.0, 0.0, 0.24],
                rotation=rr.RotationAxisAngle(axis=[0, 0, 1], radians=q1),
            ),
        )
        rr.log(
            "workcell/robot/base/shoulder/elbow",
            rr.Transform3D(
                translation=[0.0, 0.0, 0.70],
                rotation=rr.RotationAxisAngle(axis=[0, 1, 0], radians=q2),
            ),
        )
        rr.log(
            "workcell/robot/base/shoulder/elbow/wrist",
            rr.Transform3D(
                translation=[0.64, 0.0, 0.0],
                rotation=rr.RotationAxisAngle(axis=[0, 1, 0], radians=q3),
            ),
        )

        # Approximate end-effector world position for trail & workpiece attachment
        reach = 0.64 * cos(q2) + 0.18 * cos(q2 + q3)
        ee_x = reach * cos(q1)
        ee_y = reach * sin(q1)
        ee_z = max(0.18, 0.94 - 0.64 * sin(q2) - 0.18 * sin(q2 + q3))
        ee_trail.append([ee_x, ee_y, ee_z])
        if len(ee_trail) > 60:
            ee_trail.pop(0)
        rr.log("workcell/ee_trajectory", rr.LineStrips3D([ee_trail], colors=[[34, 197, 94]], radii=0.015))

        # Workpiece position follows gripper during grasp/lift, otherwise sits in inbound/outbound bin
        if phase in ("detect", "approach"):
            wp_pos = [0.85, -0.45, 0.21]
        elif phase in ("grasp", "lift"):
            wp_pos = [ee_x, ee_y, max(0.21, ee_z - 0.06)]
        else:
            wp_pos = [0.85, 0.45, 0.21]

        rr.log(
            "workcell/workpiece",
            rr.Boxes3D(
                centers=[wp_pos],
                half_sizes=[[0.08, 0.08, 0.06]],
                colors=[[52, 130, 215]],
                labels=[f"Parcel-{cycle_idx + 1}"],
                fill_mode=rr.components.FillMode.Solid,
            ),
        )

        # Wrist camera RGB + grasp target overlay
        wrist_img, cx, cy = make_wrist_camera_frame(phase, progress)
        rr.log("wrist_cam/rgb", rr.Image(wrist_img))
        rr.log("wrist_cam/grasp_point", rr.Points2D([[cx, cy]], colors=[[34, 197, 94]], radii=5.0, labels=["Grasp Center"]))
        rr.log(
            "wrist_cam/grasp_box",
            rr.Boxes2D(centers=[[cx, cy]], sizes=[[58, 44]], colors=[[34, 197, 94]], labels=[f"Policy v4: {phase}"]),
        )

        # Telemetry
        torque = (8.2 if phase in ("grasp", "lift") else 2.1) + float(rng.normal(0, 0.25))
        conf = (0.96 if phase in ("grasp", "lift", "verify") else 0.89) + float(rng.normal(0, 0.015))
        rr.log("telemetry/joints/q1_yaw", rr.Scalars(q1))
        rr.log("telemetry/joints/q2_pitch", rr.Scalars(q2))
        rr.log("telemetry/joints/q3_elbow", rr.Scalars(q3))
        rr.log("telemetry/policy/grasp_confidence", rr.Scalars(float(np.clip(conf, 0.0, 1.0))))
        rr.log("telemetry/policy/wrist_torque_nm", rr.Scalars(torque))

        # State timeline & log events
        if phase != prev_phase:
            rr.log("fsm/timeline/phase", rr.StateChange(state=phase))
            prev_phase = phase
            if phase == "grasp":
                rr.log(
                    "logs/workcell",
                    rr.TextLog(
                        f"Cycle {cycle_idx + 1}: Gripper closed on Parcel-{cycle_idx + 1} (conf={conf:.2f}, torque={torque:.1f} Nm).",
                        level=rr.TextLogLevel.INFO,
                    ),
                )
            elif phase == "verify":
                rr.log(
                    "logs/workcell",
                    rr.TextLog(
                        f"Cycle {cycle_idx + 1}: Placement verified in Outbound Bin. Cycle time: 7.2s (Policy v4).",
                        level=rr.TextLogLevel.INFO,
                    ),
                )


def build_blueprint() -> rrb.Blueprint:
    return rrb.Blueprint(
        rrb.Horizontal(
            rrb.Vertical(
                rrb.Spatial3DView(name="3D Robotic Workcell (Kinematic Hierarchy)", origin="/workcell"),
                rrb.Horizontal(
                    rrb.StateTimelineView(name="Pick-and-Place FSM Timeline", origin="/fsm/timeline"),
                    rrb.TextLogView(name="Workcell Execution Log", origin="/logs/workcell"),
                    column_shares=[3, 2],
                ),
                row_shares=[3, 1],
            ),
            rrb.Vertical(
                rrb.Spatial2DView(name="Eye-in-Hand Wrist Camera + Grasp Target", origin="/wrist_cam"),
                rrb.Tabs(
                    rrb.TimeSeriesView(name="Policy Confidence & Wrist Torque", origin="/telemetry/policy"),
                    rrb.TimeSeriesView(name="Joint Angles (rad)", origin="/telemetry/joints"),
                    rrb.BarChartView(name="Policy Success % [v1, v2, v3, v4]", origin="/benchmark/policy_success_pct"),
                    rrb.GraphView(name="Workcell FSM Graph", origin="/fsm/graph"),
                    rrb.TextDocumentView(name="Evaluation Scorecard", origin="/scorecard"),
                ),
                row_shares=[1, 1],
            ),
            column_shares=[3, 2],
        ),
        collapse_panels=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Enterprise Use Case 4: Industrial Robotic Arm Workcell & AI Policy Evaluation.")
    rr.script_add_args(parser)
    args = parser.parse_args()

    blueprint = build_blueprint()
    rr.script_setup(args, "enterprise_04_robotic_arm_workcell", default_blueprint=blueprint)
    log_static()
    run_simulation()
    rr.send_blueprint(blueprint)
    rr.script_teardown(args)


if __name__ == "__main__":
    main()
