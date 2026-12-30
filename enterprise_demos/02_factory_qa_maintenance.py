#!/usr/bin/env python3
"""
Enterprise Use Case 2: Automated Factory Quality Inspection & Predictive Maintenance.

Demonstrates Rerun capabilities for Smart Manufacturing & Industry 4.0:
- Spatial2DView (x3): Synthetic conveyor PCB RGB inspection with Boxes2D defect detections,
  pixel-level SegmentationImage defect masks, and 3D laser DepthImage warpage scans.
- TensorView: 2D Thermal IR heatmap tensor showing spindle bearing overheating onset.
- TimeSeriesView: Spindle temperature (C), vibration RMS (mm/s), and rolling defect yield (%).
- BarChartView: Cumulative defect category breakdown across the production batch.
- TextLogView & TextDocumentView: Real-time anomaly escalation log and Maintenance SOP runbook.
"""

from __future__ import annotations

import argparse
from math import sin

import numpy as np

import rerun as rr
import rerun.blueprint as rrb

RUNBOOK_MD = """
# Enterprise Use Case 2: Factory Quality Inspection & Predictive Maintenance

**Domain:** Smart Manufacturing, Optical QA, Predictive Maintenance (Industry 4.0)

### Capabilities Explored
- **Multi-Modal 2D Inspection (`Spatial2DView`):** Synchronized optical RGB camera (`Image` + `Boxes2D` + `AnnotationContext`), pixel-level `SegmentationImage` defect masks, and laser profilometer `DepthImage`.
- **Thermal Matrix Inspection (`TensorView`):** Raw 2D infrared thermal sensor `Tensor` capturing hot-spot growth on Spindle Bearing #2.
- **Predictive Maintenance Telemetry (`TimeSeriesView`):** Real-time bearing temperature, vibration RMS, and rolling production yield.
- **Batch Quality Analytics (`BarChartView`):** Defect distribution across Scratch, Solder Bridge, Warpage, and Missing IC categories.
- **Automated Escalation (`TextLogView`):** Time-synced `INFO` -> `WARN` -> `CRITICAL` alerts tied directly to the failing frame.
""".strip()

IMG_H = 180
IMG_W = 280


def make_pcb_frame(
    step: int,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[tuple[int, int, int, int, int, str]]]:
    """Synthesize a PCB optical RGB frame, segmentation mask, depth map, and defect boxes."""
    rgb = np.zeros((IMG_H, IMG_W, 3), dtype=np.uint8)
    rgb[:, :] = [18, 92, 54]  # Classic solder-mask green

    # Copper traces
    for y in range(20, IMG_H - 15, 22):
        rgb[y : y + 2, 16 : IMG_W - 16] = [52, 145, 92]

    # IC packages (dark gray rectangles with silver pins)
    ics = [(45, 35, 55, 40), (145, 35, 65, 45), (55, 105, 50, 42), (165, 108, 60, 40)]
    for x, y, w, h in ics:
        rgb[y : y + h, x : x + w] = [38, 42, 48]
        rgb[y - 3 : y, x + 4 : x + w - 4 : 6] = [205, 210, 215]
        rgb[y + h : y + h + 3, x + 4 : x + w - 4 : 6] = [205, 210, 215]

    # Slight sensor noise
    noise = rng.integers(-4, 5, size=rgb.shape, dtype=np.int16)
    rgb = np.clip(rgb.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # Segmentation mask: 0 = OK, 1 = Scratch, 2 = Solder Bridge, 3 = Missing IC
    seg = np.zeros((IMG_H, IMG_W), dtype=np.uint8)

    # Laser depth map in mm (nominal 10.0 mm, plus warpage)
    yy, xx = np.mgrid[0:IMG_H, 0:IMG_W]
    warpage_amp = 0.08 + (0.45 if step >= 65 else 0.0)
    depth_mm = 10.0 + warpage_amp * np.sin((xx / IMG_W) * np.pi) * np.sin((yy / IMG_H) * np.pi)
    for x, y, w, h in ics:
        depth_mm[y : y + h, x : x + w] -= 1.4  # raised IC height closer to sensor
    depth_mm += rng.normal(0.0, 0.03, size=depth_mm.shape)

    defects: list[tuple[int, int, int, int, int, str]] = []

    # Inject realistic defects on specific boards
    if step % 9 == 4 or step == 99:
        # Surface scratch
        sx, sy = 105 + (step % 25), 75
        for k in range(32):
            rgb[sy + k // 2 : sy + k // 2 + 2, sx + k : sx + k + 2] = [235, 225, 190]
            seg[sy + k // 2 : sy + k // 2 + 3, sx + k : sx + k + 3] = 1
        defects.append((sx - 4, sy - 4, 40, 24, 1, "Scratch (0.94)"))

    if step % 11 == 7 or (step >= 75 and step % 4 == 0) or step == 99:
        # Solder bridge near IC #2
        bx, by = 158, 79
        rgb[by : by + 6, bx : bx + 18] = [235, 240, 245]
        seg[by - 1 : by + 7, bx - 1 : bx + 19] = 2
        defects.append((bx - 6, by - 6, 30, 18, 2, "Solder Bridge (0.91)"))

    if step in (38, 72, 88):
        # Missing IC #3
        mx, my, mw, mh = 55, 105, 50, 42
        rgb[my : my + mh, mx : mx + mw] = [24, 102, 62]
        seg[my : my + mh, mx : mx + mw] = 3
        depth_mm[my : my + mh, mx : mx + mw] += 1.4
        defects.append((mx - 4, my - 4, mw + 8, mh + 8, 3, "Missing IC (0.98)"))

    return rgb, seg, depth_mm.astype(np.float32), defects


def make_thermal_tensor(step: int, temp_c: float) -> np.ndarray:
    """Synthesize a 32x32 IR thermal array centered on Spindle Bearing #2."""
    yy, xx = np.mgrid[0:32, 0:32]
    ambient = 34.0 + 1.5 * np.sin(xx * 0.2)
    dist2 = (xx - 19.0) ** 2 + (yy - 13.0) ** 2
    hotspot = (temp_c - 34.0) * np.exp(-dist2 / 26.0)
    secondary = 12.0 * np.exp(-((xx - 8.0) ** 2 + (yy - 22.0) ** 2) / 30.0)
    return (ambient + hotspot + secondary + 0.5 * sin(step * 0.3)).astype(np.float32)


def log_static() -> None:
    rr.log("runbook", rr.TextDocument(RUNBOOK_MD, media_type=rr.MediaType.MARKDOWN), static=True)

    rr.log(
        "inspection",
        rr.AnnotationContext(
            [
                rr.ClassDescription(info=rr.AnnotationInfo(id=0, label="OK", color=(24, 42, 36, 255))),
                rr.ClassDescription(info=rr.AnnotationInfo(id=1, label="Scratch", color=(250, 204, 21, 255))),
                rr.ClassDescription(info=rr.AnnotationInfo(id=2, label="Solder-Bridge", color=(239, 68, 68, 255))),
                rr.ClassDescription(info=rr.AnnotationInfo(id=3, label="Missing-IC", color=(168, 85, 247, 255))),
            ]
        ),
        static=True,
    )

    rr.log(
        "maintenance/spindle_temp_c",
        rr.SeriesLines(names="Bearing #2 Temp (C)", colors=[239, 68, 68], widths=2.5),
        static=True,
    )
    rr.log(
        "maintenance/vibration_rms",
        rr.SeriesLines(names="Vibration RMS (mm/s)", colors=[245, 158, 11], widths=2.0),
        static=True,
    )
    rr.log(
        "maintenance/yield_pct",
        rr.SeriesLines(names="Rolling First-Pass Yield (%)", colors=[34, 197, 94], widths=2.0),
        static=True,
    )


def run_simulation(steps: int = 100) -> None:
    rng = np.random.default_rng(42)
    defect_counts = np.array([0, 0, 0, 0], dtype=np.int64)  # Scratch, Bridge, MissingIC, Warpage
    ok_boards = 0

    for step in range(steps):
        rr.set_time("board_id", sequence=step)
        rr.set_time("line_time", duration=step * 0.5)

        # Simulate bearing thermal + vibration degradation starting at board 55
        degradation = max(0.0, (step - 55) / 45.0)
        temp_c = 52.0 + 3.0 * sin(step * 0.15) + 38.0 * (degradation**1.6) + float(rng.normal(0, 0.6))
        vib_rms = 1.8 + 0.25 * sin(step * 0.4) + 5.6 * (degradation**1.8) + float(rng.normal(0, 0.1))

        rgb, seg, depth_mm, defects = make_pcb_frame(step, rng)
        rr.log("inspection/optical/rgb", rr.Image(rgb).compress(jpeg_quality=85))
        rr.log("inspection/segmentation/mask", rr.SegmentationImage(seg))
        depth_u16 = np.clip(depth_mm * 100.0, 0, 65535).astype(np.uint16)
        rr.log("inspection/depth/surface_mm", rr.DepthImage(depth_u16, meter=100000.0))

        if defects:
            rr.log(
                "inspection/optical/detections",
                rr.Boxes2D(
                    mins=[[d[0], d[1]] for d in defects],
                    sizes=[[d[2], d[3]] for d in defects],
                    class_ids=[d[4] for d in defects],
                    labels=[d[5] for d in defects],
                ),
            )
            for d in defects:
                defect_counts[d[4] - 1] += 1
        else:
            ok_boards += 1
            rr.log("inspection/optical/detections", rr.Clear(recursive=False))

        if step >= 65 and step % 5 == 0:
            defect_counts[3] += 1  # Warpage detected from depth scan

        # Thermal IR tensor
        thermal = make_thermal_tensor(step, temp_c)
        rr.log("sensors/thermal_ir_matrix", rr.Tensor(thermal, dim_names=["row", "col"]))

        # Telemetry & cumulative bar chart
        total = max(1, step + 1)
        yield_pct = 100.0 * ok_boards / total
        rr.log("maintenance/spindle_temp_c", rr.Scalars(temp_c))
        rr.log("maintenance/vibration_rms", rr.Scalars(vib_rms))
        rr.log("maintenance/yield_pct", rr.Scalars(yield_pct))
        rr.log("analytics/defect_breakdown", rr.BarChart(defect_counts))

        # Escalation logs
        if step == 0:
            rr.log("logs/qa", rr.TextLog("SMT Line 4 optical + thermal inspection started (Batch #409).", level=rr.TextLogLevel.INFO))
        elif step == 62:
            rr.log(
                "logs/qa",
                rr.TextLog(
                    f"Bearing #2 temperature crossed WARN threshold ({temp_c:.1f}C, vib {vib_rms:.2f} mm/s).",
                    level=rr.TextLogLevel.WARN,
                ),
            )
        elif step == 78:
            rr.log(
                "logs/qa",
                rr.TextLog(
                    f"CRITICAL: Bearing #2 overheating ({temp_c:.1f}C) causing solder-bridge & warpage spike. Auto-created work order WO-8841.",
                    level=rr.TextLogLevel.CRITICAL,
                ),
            )


def build_blueprint() -> rrb.Blueprint:
    return rrb.Blueprint(
        rrb.Vertical(
            rrb.Horizontal(
                rrb.Spatial2DView(name="Optical RGB + Defect Boxes", origin="/inspection/optical"),
                rrb.Spatial2DView(name="Pixel Defect Segmentation", origin="/inspection/segmentation"),
                rrb.Spatial2DView(name="Laser Surface Depth (Warpage)", origin="/inspection/depth"),
            ),
            rrb.Horizontal(
                rrb.TensorView(name="Bearing #2 Thermal IR Matrix", origin="/sensors/thermal_ir_matrix"),
                rrb.Tabs(
                    rrb.TimeSeriesView(name="Spindle Temp & Vibration", origin="/maintenance"),
                    rrb.BarChartView(name="Defect Counts [Scratch, Bridge, MissingIC, Warp]", origin="/analytics/defect_breakdown"),
                ),
                rrb.Tabs(
                    rrb.TextLogView(name="QA & Maintenance Alerts", origin="/logs/qa"),
                    rrb.TextDocumentView(name="Use Case Overview", origin="/runbook"),
                ),
                column_shares=[2, 3, 2],
            ),
            row_shares=[3, 2],
        ),
        collapse_panels=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Enterprise Use Case 2: Factory Quality Inspection & Predictive Maintenance.")
    rr.script_add_args(parser)
    args = parser.parse_args()

    blueprint = build_blueprint()
    rr.script_setup(args, "enterprise_02_factory_qa_maintenance", default_blueprint=blueprint)
    log_static()
    run_simulation()
    rr.send_blueprint(blueprint)
    rr.script_teardown(args)


if __name__ == "__main__":
    main()
