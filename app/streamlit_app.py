"""T022 Pre-submission Auto-QC Web Demo (Streamlit).

Tuân thủ Design System & UX từ huong-di-t022-auto-qc.html và PROJECT_REQUIREMENTS.md:
- Read-only tuyệt đối, không chỉnh sửa dữ liệu gốc.
- Cache kết quả theo (nội dung XML, config_sha256).
- Thanh Gate ghim trên cùng: REWORK / HOLD / RELEASE.
- Hỗ trợ đánh dấu WARNING "đã xem, giữ nguyên" lưu tách biệt (lối ra cho HOLD).
- Overlay OpenCV theo đúng token màu (--error, --pass, --warn, --accent), zoom vùng lỗi & xem trước bản sửa.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import Polygon
from shapely.validation import explain_validity
import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "qc_config.yaml"
DEMO_DIR = ROOT / "tests" / "fixtures" / "demo_sample"

# Design tokens (huong-di-t022-auto-qc.html)
COLOR_ERROR_HEX = "#DC2626"
COLOR_WARN_HEX = "#D97706"
COLOR_PASS_HEX = "#16A34A"
COLOR_ACCENT_HEX = "#2563EB"

# BGR for OpenCV
BGR_ERROR = (38, 38, 220)
BGR_WARN = (6, 119, 217)
BGR_PASS = (74, 163, 22)
BGR_MUTED = (148, 163, 184)


@dataclass
class QCError:
    frame_id: str
    annotation_id: str
    class_name: str
    error_type: str
    severity: str
    qc_category: str
    cvat_issue_type: str | None
    guideline_ref: str
    message: str
    location: dict[str, Any]
    metrics: dict[str, Any]


def load_yaml_config(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def parse_cvat_xml(xml_bytes: bytes) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_bytes)
    frames: list[dict[str, Any]] = []
    for img_el in root.findall("image"):
        frame_id = img_el.attrib.get("name", "")
        width = int(float(img_el.attrib.get("width", 1280)))
        height = int(float(img_el.attrib.get("height", 720)))
        shapes: list[dict[str, Any]] = []
        idx = 0
        for child in img_el:
            tag = child.tag.lower()
            if tag not in {"box", "polygon", "polyline"}:
                continue
            idx += 1
            ann_id = f"{frame_id}::shape_{idx}"
            attrs = {}
            for a in child.findall("attribute"):
                name = a.attrib.get("name", "").strip().lower()
                val = (a.text or "").strip().lower()
                if val in {"true", "false"}:
                    attrs[name] = val == "true"
                else:
                    attrs[name] = val
            item: dict[str, Any] = {
                "annotation_id": ann_id,
                "class_name": child.attrib.get("label", "").strip(),
                "shape_type": "bbox" if tag == "box" else tag,
                "attributes": attrs,
                "z_order": int(float(child.attrib.get("z_order", 0))),
            }
            if tag == "box":
                item["bbox"] = [
                    float(child.attrib["xtl"]),
                    float(child.attrib["ytl"]),
                    float(child.attrib["xbr"]),
                    float(child.attrib["ybr"]),
                ]
            else:
                pts = []
                for pair in child.attrib.get("points", "").split(";"):
                    pair = pair.strip()
                    if not pair:
                        continue
                    xs, ys = pair.split(",")
                    pts.append((float(xs), float(ys)))
                item["points"] = pts
            shapes.append(item)
        frames.append({"frame_id": frame_id, "width": width, "height": height, "shapes": shapes})
    return frames


def _bbox_iou(a: list[float], b: list[float]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


@st.cache_data(show_spinner=False)
def run_qc_cached(
    xml_bytes: bytes,
    profile_name: str,
    config_json: str,
    config_sha256: str,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    cfg = json.loads(config_json)
    profile = cfg["profiles"][profile_name]
    allowed_shapes = profile.get("allowed_shapes_by_class", {})
    req_by_shape = profile.get("required_attributes", {}).get("by_shape", {})
    rules = cfg["rules"]

    frames = parse_cvat_xml(xml_bytes)
    findings: list[QCError] = []
    total_anns = 0

    for fr in frames:
        fid = fr["frame_id"]
        W, H = fr["width"], fr["height"]
        shapes = fr["shapes"]
        total_anns += len(shapes)

        valid_bboxes_by_cls: dict[str, list[dict[str, Any]]] = {}

        for sh in shapes:
            aid = sh["annotation_id"]
            cls = sh["class_name"]
            stype = sh["shape_type"]

            # FR-00: Taxonomy & Shape
            if cls not in allowed_shapes:
                findings.append(
                    QCError(
                        frame_id=fid,
                        annotation_id=aid,
                        class_name=cls,
                        error_type="INVALID_CLASS_NAME",
                        severity="ERROR",
                        qc_category="Taxonomy",
                        cvat_issue_type=None,
                        guideline_ref="Guideline V1 · Mục Taxonomy (20 class)",
                        message=f"Tên class '{cls}' không thuộc Profile '{profile_name}'.",
                        location={"bbox": sh.get("bbox"), "points": sh.get("points")},
                        metrics={},
                    )
                )
            elif stype not in allowed_shapes[cls]:
                findings.append(
                    QCError(
                        frame_id=fid,
                        annotation_id=aid,
                        class_name=cls,
                        error_type="INVALID_SHAPE_FOR_CLASS",
                        severity="ERROR",
                        qc_category="Taxonomy",
                        cvat_issue_type=None,
                        guideline_ref="Guideline V1 · Quy chuẩn loại Shape",
                        message=f"Class '{cls}' yêu cầu shape {allowed_shapes[cls]}, đang gán '{stype}'.",
                        location={"bbox": sh.get("bbox"), "points": sh.get("points")},
                        metrics={},
                    )
                )

            # BBox checks (FR-01, FR-02, FR-04)
            if stype == "bbox":
                x1, y1, x2, y2 = sh["bbox"]
                if not all(math.isfinite(v) for v in (x1, y1, x2, y2)) or x1 >= x2 or y1 >= y2:
                    findings.append(
                        QCError(
                            frame_id=fid,
                            annotation_id=aid,
                            class_name=cls,
                            error_type="BBOX_INVALID_COORDS",
                            severity="ERROR",
                            qc_category="Geometry",
                            cvat_issue_type=None,
                            guideline_ref="FR-01 · Tọa độ BBox hợp lệ",
                            message="Tọa độ BBox không hợp lệ (x_min >= x_max hoặc y_min >= y_max).",
                            location={"bbox": [x1, y1, x2, y2]},
                            metrics={},
                        )
                    )
                    continue

                overshoot = max(0.0, -x1, -y1, x2 - W, y2 - H)
                tol = rules["bbox_bounds"]["tolerance_px"]
                if overshoot > 0:
                    sev = "ERROR" if overshoot > tol else "WARNING"
                    findings.append(
                        QCError(
                            frame_id=fid,
                            annotation_id=aid,
                            class_name=cls,
                            error_type="BBOX_OUT_OF_BOUNDS",
                            severity=sev,
                            qc_category="Geometry",
                            cvat_issue_type="UNCERTAIN_BOUNDARY" if sev == "WARNING" else None,
                            guideline_ref="FR-01 · Giới hạn khung ảnh",
                            message=f"Box vượt biên ảnh {overshoot:.1f} px (ngưỡng {tol:.1f} px).",
                            location={"bbox": [x1, y1, x2, y2]},
                            metrics={"overshoot_px": round(overshoot, 2)},
                        )
                    )

                bw, bh = x2 - x1, y2 - y1
                area = bw * bh
                tiny_cfg = rules["bbox_tiny"]
                ov = tiny_cfg.get("per_class_overrides", {}).get(cls, {})
                min_w = ov.get("min_width_px", tiny_cfg["min_width_px"])
                min_h = ov.get("min_height_px", tiny_cfg["min_height_px"])
                min_a = ov.get("min_area_px2", tiny_cfg["min_area_px2"])
                hard = tiny_cfg["hard_noise_px"]
                if bw <= hard or bh <= hard:
                    findings.append(
                        QCError(
                            frame_id=fid,
                            annotation_id=aid,
                            class_name=cls,
                            error_type="BBOX_TOO_SMALL",
                            severity="ERROR",
                            qc_category="Geometry",
                            cvat_issue_type=None,
                            guideline_ref="FR-02 · Nhiễu click chuột",
                            message=f"Box kích thước {bw:.1f}x{bh:.1f} px <= ngưỡng nhiễu {hard:.1f} px.",
                            location={"bbox": [x1, y1, x2, y2]},
                            metrics={"width": bw, "height": bh},
                        )
                    )
                elif bw < min_w or bh < min_h or area < min_a:
                    findings.append(
                        QCError(
                            frame_id=fid,
                            annotation_id=aid,
                            class_name=cls,
                            error_type="BBOX_TOO_SMALL",
                            severity="WARNING",
                            qc_category="Geometry",
                            cvat_issue_type="LOW_VISIBILITY",
                            guideline_ref="FR-02 · Ngưỡng kích thước tối thiểu",
                            message=f"Box nhỏ ({bw:.1f}x{bh:.1f} px, {area:.0f} px²) dưới chuẩn {min_w}x{min_h} px.",
                            location={"bbox": [x1, y1, x2, y2]},
                            metrics={"width": bw, "height": bh, "area": area},
                        )
                    )

                # FR-04: Attributes & truncated cross-check
                req_attrs = req_by_shape.get("bbox", {})
                attrs = sh["attributes"]
                for k in req_attrs:
                    if k not in attrs or attrs[k] == "":
                        findings.append(
                            QCError(
                                frame_id=fid,
                                annotation_id=aid,
                                class_name=cls,
                                error_type="MISSING_REQUIRED_ATTRIBUTE",
                                severity="ERROR",
                                qc_category="Attributes",
                                cvat_issue_type=None,
                                guideline_ref="Guideline V1 · Thuộc tính bắt buộc",
                                message=f"Thiếu thuộc tính bắt buộc '{k}'.",
                                location={"bbox": [x1, y1, x2, y2]},
                                metrics={},
                            )
                        )
                touch = rules["bbox_bounds"]["boundary_touch_px"]
                near_edge = x1 <= touch or y1 <= touch or x2 >= W - touch or y2 >= H - touch
                if near_edge and attrs.get("truncated") is False:
                    findings.append(
                        QCError(
                            frame_id=fid,
                            annotation_id=aid,
                            class_name=cls,
                            error_type="TRUNCATED_BOUNDARY_MISMATCH",
                            severity="WARNING",
                            qc_category="Attributes",
                            cvat_issue_type="ATTRIBUTE_CHECK",
                            guideline_ref="Guideline V1 · Quy tắc truncated chạm mép",
                            message="Box chạm sát mép ảnh nhưng thuộc tính truncated=False.",
                            location={"bbox": [x1, y1, x2, y2]},
                            metrics={},
                        )
                    )

                valid_bboxes_by_cls.setdefault(cls, []).append(sh)

            # Polygon checks (FR-05)
            elif stype == "polygon":
                pts = sh["points"]
                if len(pts) < 3:
                    findings.append(
                        QCError(
                            frame_id=fid,
                            annotation_id=aid,
                            class_name=cls,
                            error_type="POLYGON_TOO_FEW_VERTICES",
                            severity="ERROR",
                            qc_category="Geometry",
                            cvat_issue_type=None,
                            guideline_ref="FR-05 · Đa giác tối thiểu 3 đỉnh",
                            message=f"Polygon chỉ có {len(pts)} đỉnh (< 3).",
                            location={"points": pts},
                            metrics={},
                        )
                    )
                    continue
                poly = Polygon(pts)
                if not poly.is_valid:
                    reason = explain_validity(poly)
                    m = re.search(r"\[([-\d.]+)\s+([-\d.]+)\]", reason)
                    pt = [float(m.group(1)), float(m.group(2))] if m else None
                    repaired = shapely.make_valid(poly, method="structure", keep_collapsed=False)
                    rep_pts = []
                    if repaired.geom_type == "Polygon":
                        rep_pts = [list(repaired.exterior.coords)]
                    elif repaired.geom_type == "MultiPolygon":
                        rep_pts = [list(g.exterior.coords) for g in repaired.geoms]
                    findings.append(
                        QCError(
                            frame_id=fid,
                            annotation_id=aid,
                            class_name=cls,
                            error_type="POLYGON_SELF_INTERSECTION",
                            severity="ERROR",
                            qc_category="Geometry",
                            cvat_issue_type=None,
                            guideline_ref="FR-05 · Đa giác đơn không tự cắt",
                            message=f"Polygon tự giao cắt ({reason}).",
                            location={"points": pts, "point": pt, "repair_preview": rep_pts},
                            metrics={"repaired_area": round(repaired.area, 1)},
                        )
                    )

        # FR-03: Duplicate BBox same class
        dup_cfg = rules["bbox_duplicate"]
        for cls, items in valid_bboxes_by_cls.items():
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    a, b = items[i], items[j]
                    iou = _bbox_iou(a["bbox"], b["bbox"])
                    if iou >= dup_cfg["iou_warning_threshold"]:
                        cx1, cy1 = (a["bbox"][0] + a["bbox"][2]) / 2, (a["bbox"][1] + a["bbox"][3]) / 2
                        cx2, cy2 = (b["bbox"][0] + b["bbox"][2]) / 2, (b["bbox"][1] + b["bbox"][3]) / 2
                        d1 = math.hypot(a["bbox"][2] - a["bbox"][0], a["bbox"][3] - a["bbox"][1])
                        d2 = math.hypot(b["bbox"][2] - b["bbox"][0], b["bbox"][3] - b["bbox"][1])
                        d_norm = math.hypot(cx1 - cx2, cy1 - cy2) / max(d1, d2, 1e-6)
                        aa = (a["bbox"][2] - a["bbox"][0]) * (a["bbox"][3] - a["bbox"][1])
                        ab = (b["bbox"][2] - b["bbox"][0]) * (b["bbox"][3] - b["bbox"][1])
                        r_area = min(aa, ab) / max(aa, ab, 1e-6)
                        if (
                            iou >= dup_cfg["iou_error_threshold"]
                            and d_norm <= dup_cfg["max_center_dist_ratio"]
                            and r_area >= dup_cfg["min_area_ratio"]
                        ):
                            occ = a["attributes"].get("occluded") or b["attributes"].get("occluded")
                            sev = "WARNING" if (dup_cfg["downgrade_if_occluded"] and occ) else "ERROR"
                            findings.append(
                                QCError(
                                    frame_id=fid,
                                    annotation_id=b["annotation_id"],
                                    class_name=cls,
                                    error_type="BBOX_DUPLICATE_SAME_CLASS",
                                    severity=sev,
                                    qc_category="Instance_Overlap",
                                    cvat_issue_type="UNCERTAIN_BOUNDARY" if sev == "WARNING" else None,
                                    guideline_ref="FR-03 · Chống trùng lặp BBox cùng lớp",
                                    message=f"Trùng lặp với {a['annotation_id']} (IoU={iou:.2f}).",
                                    location={"bbox": b["bbox"], "related_bbox": a["bbox"]},
                                    metrics={"iou": round(iou, 3), "d_norm": round(d_norm, 3), "r_area": round(r_area, 3)},
                                )
                            )

    elapsed = round(time.perf_counter() - t0, 3)
    return {
        "frames": frames,
        "findings": [asdict(f) for f in findings],
        "total_frames": len(frames),
        "total_annotations": total_anns,
        "elapsed_sec": elapsed,
        "config_sha256": config_sha256,
    }


def draw_overlay(
    image_path: Path,
    frame_data: dict[str, Any],
    selected_err: dict[str, Any] | None,
    show_all: bool,
    show_repair: bool,
    zoom_crop: bool,
) -> np.ndarray:
    img = cv2.imread(str(image_path))
    if img is None:
        img = np.full((frame_data["height"], frame_data["width"], 3), 235, dtype=np.uint8)
    canvas = img.copy()

    sel_id = selected_err["annotation_id"] if selected_err else None
    if show_all:
        for sh in frame_data["shapes"]:
            if sh["annotation_id"] == sel_id:
                continue
            if sh["shape_type"] == "bbox":
                x1, y1, x2, y2 = [int(round(v)) for v in sh["bbox"]]
                cv2.rectangle(canvas, (x1, y1), (x2, y2), BGR_MUTED, 1)
                cv2.putText(canvas, sh["class_name"], (x1, max(16, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, BGR_MUTED, 1)
            elif sh["shape_type"] == "polygon" and len(sh.get("points", [])) >= 3:
                pts = np.array(sh["points"], dtype=np.int32)
                cv2.polylines(canvas, [pts], True, BGR_MUTED, 1)

    if selected_err:
        color = BGR_ERROR if selected_err["severity"] == "ERROR" else BGR_WARN
        loc = selected_err["location"]
        if loc.get("bbox"):
            x1, y1, x2, y2 = [int(round(v)) for v in loc["bbox"]]
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 3)
            label = f"{selected_err['error_type']} ({selected_err['class_name']})"
            cv2.putText(canvas, label, (max(8, x1), max(22, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        if loc.get("points"):
            pts = np.array(loc["points"], dtype=np.int32)
            cv2.polylines(canvas, [pts], True, color, 3)
        if loc.get("point"):
            px, py = int(round(loc["point"][0])), int(round(loc["point"][1]))
            cv2.drawMarker(canvas, (px, py), color, markerType=cv2.MARKER_CROSS, markerSize=24, thickness=3)
        if show_repair and loc.get("repair_preview"):
            for ring in loc["repair_preview"]:
                rpts = np.array(ring, dtype=np.int32)
                cv2.polylines(canvas, [rpts], True, BGR_PASS, 2)

        if zoom_crop:
            H, W = canvas.shape[:2]
            if loc.get("bbox"):
                x1, y1, x2, y2 = loc["bbox"]
            elif loc.get("points"):
                xs = [p[0] for p in loc["points"]]
                ys = [p[1] for p in loc["points"]]
                x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
            else:
                x1, y1, x2, y2 = 0, 0, W, H
            pad = 90
            cx1, cy1 = max(0, int(x1 - pad)), max(0, int(y1 - pad))
            cx2, cy2 = min(W, int(x2 + pad)), min(H, int(y2 + pad))
            if cx2 > cx1 and cy2 > cy1:
                canvas = canvas[cy1:cy2, cx1:cx2]

    return cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)


def main() -> None:
    st.set_page_config(page_title="T022 · Auto-QC Pre-submission", layout="wide")

    st.markdown(
        f"""
        <style>
        .gate-bar {{
            padding: 12px 16px; border-radius: 8px; margin-bottom: 16px;
            font-weight: 600; font-size: 16px; display: flex; justify-content: space-between;
        }}
        .gate-rework {{ background: #FEF2F2; border: 1px solid {COLOR_ERROR_HEX}; color: {COLOR_ERROR_HEX}; }}
        .gate-hold {{ background: #FFFBEB; border: 1px solid {COLOR_WARN_HEX}; color: {COLOR_WARN_HEX}; }}
        .gate-release {{ background: #F0FDF4; border: 1px solid {COLOR_PASS_HEX}; color: {COLOR_PASS_HEX}; }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    cfg = load_yaml_config(CONFIG_PATH)
    if "reviewed_warnings" not in st.session_state:
        st.session_state["reviewed_warnings"] = {}

    st.title("T022 · Pre-submission Auto-QC (N2-04A)")
    st.caption("Máy kiểm quy tắc, người kiểm ý nghĩa — Read-only trước khi bấm Finish the job trên CVAT cohort-5a")

    with st.sidebar:
        st.header("Cấu hình kiểm định")
        profile_name = st.selectbox(
            "Profile dữ liệu",
            ["cvat_bbox_polygon_polyline", "cvat_semantic_seg", "bdd100k"],
            index=0,
        )
        uploaded_xml = st.file_uploader("Nạp CVAT XML 1.1 (hoặc dùng mẫu Demo)", type=["xml"])

        with st.form("qc_thresholds_form"):
            tol_px = st.slider("Dung sai tràn viền (px)", 0.0, 5.0, float(cfg["rules"]["bbox_bounds"]["tolerance_px"]), 0.5)
            min_w = st.slider("Chiều rộng BBox tối thiểu (px)", 2.0, 24.0, float(cfg["rules"]["bbox_tiny"]["min_width_px"]), 1.0)
            dup_iou = st.slider("Ngưỡng IoU trùng lặp", 0.50, 0.99, float(cfg["rules"]["bbox_duplicate"]["iou_error_threshold"]), 0.05)
            warn_hold = st.slider("Ngưỡng HOLD (% frame có WARNING)", 1, 30, int(cfg["gate"]["warn_ratio_hold"] * 100), 1)
            st.form_submit_button("Chạy QC", type="primary", use_container_width=True)

        cfg["rules"]["bbox_bounds"]["tolerance_px"] = tol_px
        cfg["rules"]["bbox_tiny"]["min_width_px"] = min_w
        cfg["rules"]["bbox_tiny"]["min_height_px"] = min_w
        cfg["rules"]["bbox_duplicate"]["iou_error_threshold"] = dup_iou
        cfg["gate"]["warn_ratio_hold"] = warn_hold / 100.0

    if uploaded_xml is not None:
        xml_bytes = uploaded_xml.getvalue()
        img_dir = DEMO_DIR / "images"
    else:
        demo_xml = DEMO_DIR / "annotations.xml"
        if not demo_xml.exists():
            st.info("Chưa có dữ liệu mẫu. Hãy chạy `python scripts/create_demo_sample.py` hoặc upload file CVAT XML ở thanh bên.")
            return
        xml_bytes = demo_xml.read_bytes()
        img_dir = DEMO_DIR / "images"

    cfg_json = json.dumps(cfg, sort_keys=True)
    cfg_sha = hashlib.sha256(cfg_json.encode("utf-8")).hexdigest()[:12]
    res = run_qc_cached(xml_bytes, profile_name, cfg_json, cfg_sha)
    findings = res["findings"]
    reviewed = st.session_state["reviewed_warnings"]

    n_errors = sum(1 for f in findings if f["severity"] == "ERROR")
    unreviewed_warn_frames = {
        f["frame_id"]
        for f in findings
        if f["severity"] == "WARNING" and f"{f['frame_id']}|{f['annotation_id']}|{f['error_type']}" not in reviewed
    }
    warn_ratio = len(unreviewed_warn_frames) / max(1, res["total_frames"])

    if n_errors > 0:
        gate, cls_css, msg = "REWORK", "gate-rework", f"REWORK: còn {n_errors} ERROR bắt buộc sửa trên CVAT rồi export lại"
    elif warn_ratio >= cfg["gate"]["warn_ratio_hold"]:
        gate, cls_css, msg = "HOLD", "gate-hold", f"HOLD: {len(unreviewed_warn_frames)}/{res['total_frames']} frame ({warn_ratio:.0%}) có WARNING chưa duyệt"
    else:
        gate, cls_css, msg = "RELEASE", "gate-release", "RELEASE: đủ điều kiện bấm Finish the job trên CVAT"

    st.markdown(f'<div class="gate-bar {cls_css}"><span>{msg}</span><span>config: {cfg_sha}</span></div>', unsafe_allow_html=True)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Số Frame", res["total_frames"])
    c2.metric("Tổng Nhãn", res["total_annotations"])
    c3.metric("ERROR (Chặn)", n_errors)
    c4.metric("WARNING chưa duyệt", len(unreviewed_warn_frames))
    c5.metric("Thời gian chạy", f"{res['elapsed_sec']}s")

    tab_qc, tab_stats = st.tabs(["Kiểm tra lỗi & Overlay", "Thống kê so sánh giữa các Job"])

    with tab_qc:
        if not findings:
            st.success("Không phát hiện lỗi quy tắc hay hình học nào. Bạn có thể bấm Finish the job trên CVAT.")
            return

        df = pd.DataFrame(findings)
        col_f1, col_f2 = st.columns(2)
        sev_filter = col_f1.multiselect("Lọc mức độ", ["ERROR", "WARNING"], default=["ERROR", "WARNING"])
        cat_filter = col_f2.multiselect("Lọc nhóm tiêu chí", sorted(df["qc_category"].unique()), default=sorted(df["qc_category"].unique()))
        df_view = df[df["severity"].isin(sev_filter) & df["qc_category"].isin(cat_filter)].reset_index(drop=True)

        left, right = st.columns([1.05, 1.25])
        with left:
            st.subheader(f"Danh sách lỗi ({len(df_view)})")
            options = [
                f"[{r['severity']}] {r['frame_id']} · {r['error_type']} ({r['class_name']})"
                for _, r in df_view.iterrows()
            ]
            if not options:
                st.info("Không có lỗi khớp bộ lọc.")
                return
            sel_idx = st.selectbox("Chọn dòng lỗi để kiểm tra trên ảnh", range(len(options)), format_func=lambda i: options[i])
            sel_err = df_view.iloc[sel_idx].to_dict()

            st.write(f"**ID:** `{sel_err['annotation_id']}` | **Nhóm:** `{sel_err['qc_category']}` | **Điều khoản:** `{sel_err['guideline_ref']}`")
            st.write(f"**Mô tả:** {sel_err['message']}")

            if sel_err["severity"] == "WARNING":
                wkey = f"{sel_err['frame_id']}|{sel_err['annotation_id']}|{sel_err['error_type']}"
                reason = st.text_input("Lý do giữ nguyên (nếu hợp lệ)", value=reviewed.get(wkey, {}).get("reason", ""))
                if st.button("Đánh dấu WARNING đã xem, giữ nguyên"):
                    st.session_state["reviewed_warnings"][wkey] = {"reason": reason or "Đã kiểm tra mắt, hợp lệ"}
                    st.rerun()

            issue_text = (
                f"[{sel_err['qc_category']}] {sel_err['error_type']} | Frame: {sel_err['frame_id']} | "
                f"ID: {sel_err['annotation_id']} | {sel_err['message']} ({sel_err['guideline_ref']})"
            )
            st.caption("Sao chép nội dung Issue để dán vào CVAT:")
            st.code(issue_text, language="text")

            dl1, dl2 = st.columns(2)
            dl1.download_button("Tải errors.csv", df.to_csv(index=False).encode("utf-8-sig"), "errors.csv", "text/csv", use_container_width=True)
            dl2.download_button("Tải errors.json", json.dumps({"gate": gate, "errors": findings}, ensure_ascii=False, indent=2), "errors.json", "application/json", use_container_width=True)

        with right:
            st.subheader("Trình xem ảnh & Overlay")
            t1, t2, t3 = st.columns(3)
            show_all = t1.checkbox("Hiện tất cả nhãn", value=True)
            zoom_crop = t2.checkbox("Phóng to vùng lỗi", value=False)
            show_repair = t3.checkbox("Xem trước bản sửa", value=True)
            frame_obj = next(fr for fr in res["frames"] if fr["frame_id"] == sel_err["frame_id"])
            rgb = draw_overlay(img_dir / sel_err["frame_id"], frame_obj, sel_err, show_all, show_repair, zoom_crop)
            st.image(rgb, caption=f"{sel_err['frame_id']} — {sel_err['annotation_id']}", use_container_width=True)

    with tab_stats:
        st.subheader("Thống kê mật độ & thuộc tính (Consistency)")
        rows = []
        for fr in res["frames"]:
            for sh in fr["shapes"]:
                area = None
                if sh["shape_type"] == "bbox":
                    x1, y1, x2, y2 = sh["bbox"]
                    area = (x2 - x1) * (y2 - y1)
                rows.append(
                    {
                        "frame_id": fr["frame_id"],
                        "class_name": sh["class_name"],
                        "area_px2": area,
                        "occluded": sh["attributes"].get("occluded"),
                        "truncated": sh["attributes"].get("truncated"),
                    }
                )
        if rows:
            sdf = pd.DataFrame(rows)
            summary_tbl = (
                sdf.groupby("class_name", as_index=False)
                .agg(
                    so_luong=("frame_id", "count"),
                    dien_tich_trung_vi=("area_px2", "median"),
                    ty_le_occluded=("occluded", lambda s: round(float(s.dropna().mean()), 2) if len(s.dropna()) else None),
                    ty_le_truncated=("truncated", lambda s: round(float(s.dropna().mean()), 2) if len(s.dropna()) else None),
                )
            )
            st.dataframe(summary_tbl, use_container_width=True)


if __name__ == "__main__":
    main()
