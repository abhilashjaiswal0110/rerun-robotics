"""
Enterprise Scenario Engine.

Generates white-labeled `.rrd` recordings from the 4 Enterprise use cases with:
- Customer Mode (hides Rerun's TopPanel, BlueprintPanel, SelectionPanel chrome)
- Engineer Mode (exposes Rerun's full developer panels for deep inspection)
- Live scenario parameter tuning (steps/duration, cycles)
- Rich KPI & Incident Alert metadata for the Enterprise Operations Portal UI
"""

from __future__ import annotations

import importlib.util
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import rerun as rr
import rerun.blueprint as rrb

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = REPO_ROOT / "enterprise_demos"
CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

_GEN_LOCK = threading.Lock()


@dataclass(frozen=True)
class UseCaseSpec:
    id: str
    code: str
    title: str
    subtitle: str
    domain: str
    site: str
    script_file: str
    icon: str
    default_steps: int
    min_steps: int
    max_steps: int
    step_label: str
    capabilities: list[str]
    executive_pitch: str
    presets: dict[str, int]
    roi_model: dict[str, Any]
    tour: dict[str, str]
    tech_integration: dict[str, Any]


USE_CASES: dict[str, UseCaseSpec] = {
    "warehouse": UseCaseSpec(
        id="warehouse",
        code="UC-01",
        title="Smart Warehouse & AMR Fleet",
        subtitle="3D Digital Twin, LiDAR Safety & Overhead Perception",
        domain="Supply Chain & Logistics",
        site="Fulfillment Hub East — Zone B",
        script_file="01_warehouse_amr_fleet.py",
        icon="warehouse",
        default_steps=140,
        min_steps=60,
        max_steps=200,
        step_label="Simulation Steps (0.25s/step)",
        capabilities=["3D Digital Twin", "Live LiDAR", "2D Detections", "AMR State Timeline", "Zone Graph"],
        executive_pitch=(
            "Unifies 3D fleet positions, overhead camera detections, battery health, and human-worker safety "
            "yield events onto a single timeline so fulfillment managers can audit near-misses in seconds."
        ),
        presets={"normal": 80, "anomaly": 140, "stress": 195},
        roi_model={
            "unit_label": "Fulfillment Centers",
            "default_units": 5,
            "savings_per_unit_usd": 185_000,
            "mttr_before": "3.8 hrs",
            "mttr_after": "2.5 min",
            "downtime_avoided_pct": 42,
            "payback_months": 4.5,
            "before_after": [
                {"metric": "Near-Miss Root-Cause Audit", "legacy": "3-5 hrs across CCTV + ROS logs", "nexusops": "< 30 sec synchronized 3D + 2D replay"},
                {"metric": "Fleet Throughput Loss on Stall", "legacy": "14% shift degradation", "nexusops": "< 2% via instant state-timeline triage"},
                {"metric": "Safety Compliance Reporting", "legacy": "Manual Excel + screenshots", "nexusops": "1-click Executive Markdown + .rrd evidence"},
            ],
        },
        tour={
            "visual_cue": "Point to the orange 'Safety Yield' lane in the AMR State Timeline and Worker-14 crossing AMR-01's 3D LiDAR ring.",
            "business_impact": "Cuts warehouse incident audit time by 95% and protects human-robot safety compliance without slowing pick throughput.",
            "tech_differentiator": "Synchronizes 3D LiDAR, 2D overhead detections, state transitions, and fleet battery scalars on one Apache Arrow timeline.",
        },
        tech_integration={
            "protocols": ["ROS 2 / MCAP", "gRPC Streaming", "WMS REST / MQTT", "Apache Arrow / Parquet"],
            "entity_paths": ["/warehouse/amrs", "/warehouse/amr_01_lidar", "/camera/overhead/detections", "/fleet/states/amr_01", "/topology/warehouse_flow"],
            "snippet": (
                "import rerun as rr\n"
                "rr.init('warehouse_fleet')\n"
                "rr.connect_grpc('rerun+http://portal.internal:9876/proxy')\n"
                "rr.set_time('sim_time', duration=t)\n"
                "rr.log('warehouse/amr_01_lidar', rr.Points3D(lidar_xyz, colors=proximity_rgb))\n"
                "rr.log('fleet/states/amr_01', rr.StateChange(state='yielding'))"
            ),
        },
    ),
    "factory": UseCaseSpec(
        id="factory",
        code="UC-02",
        title="Factory QA & Predictive Maintenance",
        subtitle="Optical PCB Inspection, Segmentation, Depth & Thermal IR",
        domain="Smart Manufacturing (Industry 4.0)",
        site="SMT Assembly Line 4 — Batch #409",
        script_file="02_factory_qa_maintenance.py",
        icon="factory",
        default_steps=100,
        min_steps=40,
        max_steps=120,
        step_label="Inspected PCB Boards",
        capabilities=["Optical RGB QA", "Pixel Segmentation", "Laser Depth Scan", "Thermal IR Tensor", "Bar Analytics"],
        executive_pitch=(
            "Links Spindle Bearing #2 thermal runaway and vibration directly to downstream solder-bridge and "
            "board-warpage defects, auto-escalating work order WO-8841 before catastrophic downtime."
        ),
        presets={"normal": 52, "anomaly": 100, "stress": 120},
        roi_model={
            "unit_label": "SMT Production Lines",
            "default_units": 8,
            "savings_per_unit_usd": 240_000,
            "mttr_before": "6.2 hrs",
            "mttr_after": "12 min",
            "downtime_avoided_pct": 58,
            "payback_months": 3.2,
            "before_after": [
                {"metric": "Scrap Root-Cause Correlation", "legacy": "Disconnected PLC SCADA & Vision PC", "nexusops": "Frame-locked Thermal IR + RGB + Depth"},
                {"metric": "Unplanned Spindle Seizure", "legacy": "$48K/hr line stoppage", "nexusops": "Auto-escalated WO at Board #78"},
                {"metric": "QA Data Storage Footprint", "legacy": "Uncompressed BMP/AVI silos", "nexusops": "5x smaller portable .rrd Arrow archives"},
            ],
        },
        tour={
            "visual_cue": "Highlight the Thermal IR hotspot on Bearing #2 rising alongside Vibration RMS while Optical RGB & Segmentation flag Solder Bridge defects.",
            "business_impact": "Prevents $240K+/line/year in scrap and unplanned downtime by proving the exact mechanical cause of quality defects.",
            "tech_differentiator": "Combines JPEG-compressed RGB, pixel segmentation masks, 16-bit laser depth maps, and raw 2D thermal tensors in one browser viewport.",
        },
        tech_integration={
            "protocols": ["OPC-UA / PLC", "GigE Vision / GenICam", "MQTT Sparkplug B", "SAP PM / ServiceNow WO"],
            "entity_paths": ["/inspection/optical/rgb", "/inspection/segmentation/mask", "/inspection/depth/surface_mm", "/sensors/thermal_ir_matrix", "/maintenance/spindle_temp_c"],
            "snippet": (
                "import rerun as rr\n"
                "rr.set_time('board_id', sequence=board_idx)\n"
                "rr.log('inspection/optical/rgb', rr.Image(rgb).compress(jpeg_quality=85))\n"
                "rr.log('inspection/segmentation/mask', rr.SegmentationImage(defect_mask))\n"
                "rr.log('sensors/thermal_ir_matrix', rr.Tensor(ir_frame_c))"
            ),
        },
    ),
    "geospatial": UseCaseSpec(
        id="geospatial",
        code="UC-03",
        title="Geospatial Fleet & Drone Inspection",
        subtitle="Live GPS Map, Autonomous UAV Orbit & 3D Asset LiDAR",
        domain="Energy, Utilities & Field Service",
        site="Bay Area Wind Corridor — Turbine A1",
        script_file="03_geospatial_fleet_inspection.py",
        icon="globe",
        default_steps=120,
        min_steps=50,
        max_steps=180,
        step_label="Mission Waypoints",
        capabilities=["Live GPS Map", "Service Van Routing", "3D Turbine Twin", "UAV Pinhole Frustum", "Anomaly LiDAR"],
        executive_pitch=(
            "Bridges macro-level GPS fleet routing on OpenStreetMap with millimeter-level 3D drone LiDAR scans "
            "to pinpoint coating anomalies on critical energy and telecom infrastructure."
        ),
        presets={"normal": 60, "anomaly": 120, "stress": 175},
        roi_model={
            "unit_label": "Utility / Wind Sites",
            "default_units": 12,
            "savings_per_unit_usd": 95_000,
            "mttr_before": "5 days",
            "mttr_after": "45 min",
            "downtime_avoided_pct": 47,
            "payback_months": 5.0,
            "before_after": [
                {"metric": "Tower / Turbine Inspection", "legacy": "Manual rope-access climbing crew", "nexusops": "Autonomous UAV 3D LiDAR + GPS replay"},
                {"metric": "GIS + 3D Asset Alignment", "legacy": "Separate Esri GIS & LAS viewers", "nexusops": "Side-by-side MapView + 3D point cloud"},
                {"metric": "Field Dispatch Accuracy", "legacy": "Text-only defect reports", "nexusops": "Exact z=23.4m 3D anomaly coordinates"},
            ],
        },
        tour={
            "visual_cue": "Show the live OpenStreetMap fleet corridor on the left synchronized with the 3D Wind Turbine LiDAR scan and red anomaly tag on the right.",
            "business_impact": "Eliminates hazardous manual climbs and cuts field inspection turnaround from days to under an hour.",
            "tech_differentiator": "Native GeoPoints & GeoLineStrings over live map tiles fused with 3D UAV Pinhole frustums and incremental LiDAR.",
        },
        tech_integration={
            "protocols": ["MAVLink / PX4 / DJI SDK", "NMEA GPS", "5G Telemetry gRPC", "Enterprise EAM / Maximo"],
            "entity_paths": ["/map/live_vehicles", "/map/drone_orbit_track", "/inspection_3d/turbine/mast", "/inspection_3d/lidar_scan", "/telemetry/flight/altitude_m"],
            "snippet": (
                "import rerun as rr\n"
                "rr.log('map/live_vehicles', rr.GeoPoints(lat_lon=[[lat, lon]], colors=[[245, 158, 11]]))\n"
                "rr.log('inspection_3d/drone', rr.Transform3D(translation=xyz, mat3x3=rot))\n"
                "rr.log('inspection_3d/lidar_scan', rr.Points3D(scan_xyz, colors=anomaly_rgb))"
            ),
        },
    ),
    "workcell": UseCaseSpec(
        id="workcell",
        code="UC-04",
        title="Robotic Arm Workcell & AI Policy Eval",
        subtitle="6-DOF Kinematic Twin, Eye-in-Hand Vision & Policy Benchmark",
        domain="Industrial Robotics & Embodied AI",
        site="Automation Cell 07 — Policy v4 Staging",
        script_file="04_robotic_arm_workcell.py",
        icon="robot",
        default_steps=2,
        min_steps=1,
        max_steps=4,
        step_label="Pick-and-Place Cycles",
        capabilities=["Kinematic 3D Arm", "Eye-in-Hand Vision", "FSM Timeline", "Torque & Confidence", "Policy Benchmark"],
        executive_pitch=(
            "Accelerates robotic AI deployment by synchronizing 6-DOF joint kinematics, wrist camera grasp targets, "
            "motor torque, and Policy v1-v4 benchmark metrics for transparent QA sign-off."
        ),
        presets={"normal": 1, "anomaly": 2, "stress": 4},
        roi_model={
            "unit_label": "Robotic Workcells",
            "default_units": 10,
            "savings_per_unit_usd": 130_000,
            "mttr_before": "2.5 weeks",
            "mttr_after": "1 day",
            "downtime_avoided_pct": 65,
            "payback_months": 3.8,
            "before_after": [
                {"metric": "AI Policy QA Sign-Off", "legacy": "Black-box accuracy spreadsheets", "nexusops": "Visual 6-DOF + Eye-in-Hand audit per grasp"},
                {"metric": "Cycle Time Optimization", "legacy": "9.0s (Policy v1 baseline)", "nexusops": "7.2s (Policy v4 — 97.4% grasp success)"},
                {"metric": "Sim-to-Real Debugging", "legacy": "Separate Isaac Sim & hardware tools", "nexusops": "Unified kinematics + torque + FSM timeline"},
            ],
        },
        tour={
            "visual_cue": "Walk through the nested 6-DOF robotic arm moving Parcel-1 while Eye-in-Hand vision locks the green grasp target and Policy v4 hits 97.4%.",
            "business_impact": "Cuts Embodied AI deployment cycles from weeks to days and gives operations leaders auditable safety proof before production rollout.",
            "tech_differentiator": "Hierarchical Transform3D joint chains + FSM StateTimeline + side-by-side policy BarChart benchmarks.",
        },
        tech_integration={
            "protocols": ["URDF / Isaac Sim / MuJoCo", "ROS 2 MoveIt", "LeRobot / HuggingFace Datasets", "PyTorch VLA Inference"],
            "entity_paths": ["/workcell/robot/base/shoulder/elbow/wrist", "/wrist_cam/rgb", "/fsm/timeline/phase", "/telemetry/policy/grasp_confidence", "/benchmark/policy_success_pct"],
            "snippet": (
                "import rerun as rr\n"
                "rr.log('workcell/robot/base/shoulder', rr.Transform3D(rotation=rr.RotationAxisAngle([0,0,1], q1)))\n"
                "rr.log('wrist_cam/grasp_point', rr.Points2D([[cx, cy]], labels=['Grasp Center']))\n"
                "rr.log('telemetry/policy/grasp_confidence', rr.Scalars(confidence))"
            ),
        },
    ),
    "datacenter": UseCaseSpec(
        id="datacenter",
        code="UC-05",
        title="AI Data Center Thermal Patrol",
        subtitle="Autonomous Patrol Robot, Rack IR Matrix & PUE Optimization",
        domain="Enterprise IT, Cloud & Sustainability",
        site="AI GPU Hall 2 — Cold Aisle North",
        script_file="05_datacenter_patrol_robot.py",
        icon="server",
        default_steps=120,
        min_steps=50,
        max_steps=160,
        step_label="Patrol Sweep Steps",
        capabilities=["3D Rack Aisles", "Patrol LiDAR", "Rack Thermal IR", "PUE Telemetry", "ASHRAE State Timeline"],
        executive_pitch=(
            "Deploys autonomous thermal patrol robotics across high-density AI GPU halls to catch cooling-fan "
            "hotspots before thermal throttling, protecting multi-million-dollar GPU clusters and cutting PUE energy waste."
        ),
        presets={"normal": 50, "anomaly": 120, "stress": 160},
        roi_model={
            "unit_label": "AI Data Center Halls",
            "default_units": 4,
            "savings_per_unit_usd": 310_000,
            "mttr_before": "2.4 hrs",
            "mttr_after": "90 sec",
            "downtime_avoided_pct": 62,
            "payback_months": 2.9,
            "before_after": [
                {"metric": "GPU Rack Hot-Spot Detection", "legacy": "Weekly manual handheld IR walks", "nexusops": "Continuous 24/7 autonomous patrol + IR tensor"},
                {"metric": "Cooling Energy Efficiency", "legacy": "Over-cooling entire hall (PUE 1.42)", "nexusops": "Targeted CRAC boost (PUE 1.18 — 17% power saved)"},
                {"metric": "AI Cluster Throttling Risk", "legacy": "Reactive after BMC thermal alarm", "nexusops": "Proactive CRAC-East boost before GPU throttle"},
            ],
        },
        tour={
            "visual_cue": "Show PatrolBot-DC01 sweeping between GPU racks while Rack B-04 lights up on the 32x24 Thermal IR Tensor and triggers CRAC-East boost.",
            "business_impact": "Protects high-value AI GPU clusters from thermal throttling and lowers data center cooling energy bills by up to 17%.",
            "tech_differentiator": "Fuses 3D DCIM twin, autonomous LiDAR navigation, raw thermal IR tensors, PUE telemetry, and ASHRAE compliance lanes.",
        },
        tech_integration={
            "protocols": ["Redfish / BMC / SNMP", "BACnet / Modbus CRAC", "ROS 2 Nav2 Patrol", "Azure Monitor / Grafana"],
            "entity_paths": ["/datacenter/racks", "/datacenter/patrol_bot", "/sensors/rack_thermal_ir", "/telemetry/energy/pue", "/dcim/states/rack_b04_thermal"],
            "snippet": (
                "import rerun as rr\n"
                "rr.log('datacenter/patrol_bot', rr.Transform3D(translation=[x, y, 0.42]))\n"
                "rr.log('sensors/rack_thermal_ir', rr.Tensor(ir_24x32_celsius))\n"
                "rr.log('telemetry/energy/pue', rr.Scalars(current_pue))\n"
                "rr.log('dcim/states/rack_b04_thermal', rr.StateChange(state='alert'))"
            ),
        },
    ),
}


def _load_demo_module(script_file: str) -> Any:
    path = DEMO_DIR / script_file
    mod_name = f"enterprise_demo_{path.stem}"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load demo module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def _wrap_blueprint(base_blueprint: rrb.Blueprint, *, engineer_mode: bool) -> rrb.Blueprint:
    """Apply clean Customer Mode (no Rerun developer chrome) or Engineer Mode panel layout."""
    root = base_blueprint.root_container
    if engineer_mode:
        return rrb.Blueprint(
            root,
            rrb.TopPanel(state="expanded"),
            rrb.BlueprintPanel(state="expanded"),
            rrb.SelectionPanel(state="collapsed"),
            rrb.TimePanel(state="expanded"),
        )
    return rrb.Blueprint(
        root,
        rrb.TopPanel(state="hidden"),
        rrb.BlueprintPanel(state="hidden"),
        rrb.SelectionPanel(state="hidden"),
        rrb.TimePanel(state="collapsed"),
    )


def build_kpis_and_alerts(usecase_id: str, steps: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return realistic Enterprise KPIs and actionable Incident Alerts for the portal UI."""
    if usecase_id == "warehouse":
        kpis = [
            {"label": "Active AMRs", "value": "3 / 3", "delta": "100% Online", "tone": "good"},
            {"label": "Fleet Throughput", "value": "148 picks/hr", "delta": "+6.4% vs target", "tone": "good"},
            {"label": "Min Worker Clearance", "value": "1.84 m", "delta": "Safety Yield Triggered", "tone": "warn"},
            {"label": "Lowest Battery SoC", "value": "19% -> 62%", "delta": "AMR-03 Auto-Docked", "tone": "info"},
        ]
        alerts = [
            {
                "id": "WH-101",
                "severity": "WARN",
                "timestamp": "T+15.5s",
                "asset": "AMR-01",
                "message": "Entered SAFETY YIELD in Central Corridor: Worker-14 detected within 3.2m safety envelope.",
                "recommended_action": "Verify aisle speed cap & overhead zone sign visibility.",
            },
            {
                "id": "WH-102",
                "severity": "INFO",
                "timestamp": "T+27.5s",
                "asset": "AMR-03",
                "message": "Auto-routed to Charging Bay at 19% SoC. Fast-charge cycle active.",
                "recommended_action": "No manual intervention required.",
            },
        ]
        return kpis, alerts

    if usecase_id == "factory":
        degraded = steps >= 78
        kpis = [
            {"label": "Boards Inspected", "value": str(steps), "delta": "SMT Line 4", "tone": "info"},
            {"label": "First-Pass Yield", "value": "74.0%" if degraded else "91.5%", "delta": "-14.2% after board 65" if degraded else "Nominal", "tone": "crit" if degraded else "good"},
            {"label": "Bearing #2 Temp", "value": "89.4 C" if degraded else "61.2 C", "delta": "+37.4 C hotspot" if degraded else "Within spec", "tone": "crit" if degraded else "good"},
            {"label": "Vibration RMS", "value": "7.4 mm/s" if degraded else "2.1 mm/s", "delta": "ISO 10816 Alarm" if degraded else "Healthy", "tone": "warn" if degraded else "good"},
        ]
        alerts = [
            {
                "id": "MFG-8841",
                "severity": "CRITICAL",
                "timestamp": "Board #78",
                "asset": "Spindle Bearing #2",
                "message": "Thermal runaway (89.4 C) correlated with solder-bridge & PCB warpage defect spike.",
                "recommended_action": "Dispatch Maintenance Work Order WO-8841 for immediate bearing replacement.",
            },
            {
                "id": "MFG-8839",
                "severity": "WARN",
                "timestamp": "Board #62",
                "asset": "SMT Line 4",
                "message": "Bearing #2 crossed 68 C WARN threshold; vibration trending upward.",
                "recommended_action": "Schedule preventive inspection during shift handover.",
            },
        ]
        return kpis, alerts

    if usecase_id == "geospatial":
        kpis = [
            {"label": "Assets Monitored", "value": "4 Sites", "delta": "Bay Area Corridor", "tone": "info"},
            {"label": "UAV Inspection Alt", "value": "6 - 32 m", "delta": "360° Spiral Scan", "tone": "good"},
            {"label": "Structural Anomalies", "value": "1 Tagged", "delta": "Mast z=23.4m East", "tone": "warn"},
            {"label": "5G Telemetry Link", "value": "-72 dBm", "delta": "Strong Signal", "tone": "good"},
        ]
        alerts = [
            {
                "id": "GEO-304",
                "severity": "WARN",
                "timestamp": "T+41.0s",
                "asset": "Turbine-A1 Mast",
                "message": "Surface coating delamination detected at z=23.4m (east face) in 3D LiDAR point cloud.",
                "recommended_action": "Assign rope-access coating repair team with exported 3D coordinates.",
            },
            {
                "id": "GEO-305",
                "severity": "INFO",
                "timestamp": "T+57.5s",
                "asset": "UAV-Inspector-02",
                "message": "Nacelle & blade root pass complete. Returning to Service Van mobile landing pad.",
                "recommended_action": "Archive inspection .rrd to Enterprise Asset Management (EAM).",
            },
        ]
        return kpis, alerts

    if usecase_id == "datacenter":
        hotspot = steps >= 60
        kpis = [
            {"label": "Monitored GPU Racks", "value": "12 Racks", "delta": "AI Hall 2 Online", "tone": "info"},
            {"label": "Rack B-04 Peak Temp", "value": "46.2 C" if hotspot else "31.8 C", "delta": "CRAC-East Boost +30%" if hotspot else "ASHRAE Optimal", "tone": "crit" if hotspot else "good"},
            {"label": "Facility PUE", "value": "1.18 -> 1.31" if hotspot else "1.18", "delta": "17% Cooling Energy Saved", "tone": "warn" if hotspot else "good"},
            {"label": "Patrol Robot Status", "value": "PatrolBot-DC01", "delta": "24/7 Autonomous Sweep", "tone": "good"},
        ]
        alerts = [
            {
                "id": "DC-5512",
                "severity": "CRITICAL" if hotspot else "INFO",
                "timestamp": "T+34.4s",
                "asset": "Rack B-04 (U36 GPU)",
                "message": "Cooling fan tray #2 degradation drove upper-rack temp to 46.2 C. Auto-triggered CRAC-East airflow boost.",
                "recommended_action": "Dispatch Data Center Ops to hot-swap Fan Tray #2 on Rack B-04.",
            },
            {
                "id": "DC-5509",
                "severity": "WARN",
                "timestamp": "T+23.2s",
                "asset": "Cold Aisle North",
                "message": "Thermal IR tensor detected localized +14 C delta on Rack B-04 exhaust before BMC threshold tripped.",
                "recommended_action": "Verify perforated floor tile damper positioning in Row B.",
            },
        ]
        return kpis, alerts

    # workcell
    kpis = [
        {"label": "Active AI Policy", "value": "Policy v4", "delta": "97.4% Grasp Success", "tone": "good"},
        {"label": "Avg Cycle Time", "value": "7.2 sec", "delta": "-1.8s vs Policy v1", "tone": "good"},
        {"label": "Peak Wrist Torque", "value": "8.5 Nm", "delta": "Safe (<12 Nm limit)", "tone": "info"},
        {"label": "Cycles Evaluated", "value": str(steps), "delta": "Zero Drops", "tone": "good"},
    ]
    alerts = [
        {
            "id": "ROB-401",
            "severity": "INFO",
            "timestamp": "Cycle 1",
            "asset": "Workcell Arm 07",
            "message": "Policy v4 achieved 0.96 grasp confidence on Parcel-1 with smooth 6-DOF wrist approach.",
            "recommended_action": "Approved for production rollout across Cells 01-12.",
        },
        {
            "id": "ROB-402",
            "severity": "INFO",
            "timestamp": f"Cycle {steps}",
            "asset": "Outbound Bin",
            "message": "Placement verified via eye-in-hand camera. Zero torque spikes detected.",
            "recommended_action": "Log benchmark artifact to MLOps registry.",
        },
    ]
    return kpis, alerts


def generate_recording(
    usecase_id: str,
    *,
    steps: int | None = None,
    engineer_mode: bool = False,
) -> dict[str, Any]:
    """Generate a clean `.rrd` file for the requested use case and return metadata."""
    if usecase_id not in USE_CASES:
        raise KeyError(f"Unknown use case: {usecase_id}")

    spec = USE_CASES[usecase_id]
    actual_steps = int(steps) if steps is not None else spec.default_steps
    actual_steps = max(spec.min_steps, min(spec.max_steps, actual_steps))

    mode_tag = "engineer" if engineer_mode else "customer"
    filename = f"{usecase_id}_{mode_tag}_{actual_steps}.rrd"
    rrd_path = CACHE_DIR / filename

    started = time.perf_counter()
    with _GEN_LOCK:
        mod = _load_demo_module(spec.script_file)
        blueprint = _wrap_blueprint(mod.build_blueprint(), engineer_mode=engineer_mode)

        rr.init(f"enterprise_portal_{usecase_id}", spawn=False)
        rr.save(str(rrd_path), default_blueprint=blueprint)

        if usecase_id == "warehouse":
            rack_centers = mod.log_static_scene()
            mod.run_simulation(rack_centers, steps=actual_steps)
        elif usecase_id == "factory":
            mod.log_static()
            mod.run_simulation(steps=actual_steps)
        elif usecase_id == "geospatial":
            mod.log_static()
            mod.run_simulation(steps=actual_steps)
        elif usecase_id == "workcell":
            mod.log_static()
            mod.run_simulation(cycles=actual_steps)
        elif usecase_id == "datacenter":
            mod.log_static()
            mod.run_simulation(steps=actual_steps)

        rr.send_blueprint(blueprint)
        rr.disconnect()

    elapsed_ms = round((time.perf_counter() - started) * 1000)
    size_bytes = rrd_path.stat().st_size if rrd_path.is_file() else 0
    kpis, alerts = build_kpis_and_alerts(usecase_id, actual_steps)

    return {
        "usecase_id": usecase_id,
        "filename": filename,
        "recording_url": f"/api/recordings/{filename}",
        "engineer_mode": engineer_mode,
        "steps": actual_steps,
        "size_bytes": size_bytes,
        "generated_ms": elapsed_ms,
        "kpis": kpis,
        "alerts": alerts,
    }
