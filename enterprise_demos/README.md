# Enterprise Rerun Showcase Suite

Four self-contained, zero-download Enterprise use cases designed to explore the complete multimodal capabilities of Rerun (`rerun-sdk 0.47.0`) locally without Docker.

## Capability Coverage Matrix

| Use Case | Enterprise Domain | Rerun Views & Capabilities Demonstrated |
| :--- | :--- | :--- |
| **01. Smart Warehouse & AMR Fleet Digital Twin** (`01_warehouse_amr_fleet.py`) | Supply Chain, Fulfillment, Logistics | `Spatial3DView` (`Boxes3D`, `Cylinders3D`, `Points3D` LiDAR, `LineStrips3D`, `Arrows3D`, `Pinhole`), `Spatial2DView` (`Image`, `Boxes2D`, `AnnotationContext`), `TimeSeriesView`, `StateTimelineView`, `GraphView`, `TextLogView`, `TextDocumentView` |
| **02. Automated Factory QA & Predictive Maintenance** (`02_factory_qa_maintenance.py`) | Smart Manufacturing, Industry 4.0 | `Spatial2DView` x3 (`Image` + `Boxes2D`, `SegmentationImage`, `DepthImage`), `TensorView` (IR Thermal Matrix), `TimeSeriesView`, `BarChartView`, `TextLogView` (`INFO`/`WARN`/`CRITICAL`), `TextDocumentView` |
| **03. Geospatial Field Fleet & Drone Asset Inspection** (`03_geospatial_fleet_inspection.py`) | Energy, Utilities, Telecom, Field Service | `MapView` (`GeoPoints`, `GeoLineStrings` on OpenStreetMap tiles), `Spatial3DView` (`Cylinders3D`, `Boxes3D`, `Transform3D` orbiting UAV + `Pinhole`, incremental `Points3D` LiDAR scan), `TimeSeriesView`, `TextLogView`, `TextDocumentView` |
| **04. Industrial Robotic Arm Workcell & AI Policy Eval** (`04_robotic_arm_workcell.py`) | Industrial Robotics, Embodied AI | `Spatial3DView` (nested `Transform3D` kinematic arm + `TransformAxes3D`, `LineStrips3D`, wrist `Pinhole`), `Spatial2DView` (`Image`, `Points2D`, `Boxes2D`), `StateTimelineView`, `TimeSeriesView`, `BarChartView`, `GraphView`, `TextLogView`, `TextDocumentView` |

## How to Run

### Option A: Stream into the already-running Web Viewer (`--connect`)

With the Web Viewer running on `http://127.0.0.1:9090` (gRPC proxy on `127.0.0.1:9876`), stream any use case directly into the same browser session — each appears as its own recording in the **Sources** sidebar:

```powershell
.\.venv\Scripts\python.exe enterprise_demos\01_warehouse_amr_fleet.py --connect
.\.venv\Scripts\python.exe enterprise_demos\02_factory_qa_maintenance.py --connect
.\.venv\Scripts\python.exe enterprise_demos\03_geospatial_fleet_inspection.py --connect
.\.venv\Scripts\python.exe enterprise_demos\04_robotic_arm_workcell.py --connect
```

### Option B: Standalone Web Viewer per use case (`--serve`)

```powershell
.\.venv\Scripts\python.exe enterprise_demos\01_warehouse_amr_fleet.py --serve
```

### Option C: Save portable `.rrd` recordings for offline sharing

```powershell
.\.venv\Scripts\python.exe enterprise_demos\01_warehouse_amr_fleet.py --save warehouse_demo.rrd
```

You can drag-and-drop any `.rrd` file directly into the Rerun Web Viewer in your browser.
