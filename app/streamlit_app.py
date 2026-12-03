"""T022 Pre-submission Auto-QC Web Demo (Streamlit).

Integrated with `qc_engine` (Profile A: cvat_bbox_polygon_polyline + CVAT XML 1.1)
and styled with UI/UX Pro Max Dark Mode OLED tokens:
- 100% Read-only on raw images and annotations.
- Cached execution keyed by (xml_sha256, profile_name, config_sha256, images_dir).
- Pinned Gate Banner: REWORK / HOLD / RELEASE with reviewed_warnings.json exit path.
- Headless OpenCV overlay via `qc_engine.visualizer.draw_overlay` + repair preview.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from qc_engine.config import QCConfig, load_config  # noqa: E402
from qc_engine.engine import QCRunResult, run_qc  # noqa: E402
from qc_engine.models import AnnotationRecord, ErrorRecord, FrameRecord  # noqa: E402
from qc_engine.parsers.bdd100k_parser import BDD100KParser  # noqa: E402
from qc_engine.parsers.cvat_xml_parser import CVATXMLParser  # noqa: E402
from qc_engine.parsers.normalizer import normalize_frames  # noqa: E402
from qc_engine.reporter import write_reports  # noqa: E402
from qc_engine.visualizer import draw_overlay  # noqa: E402

CONFIG_PATH = ROOT / "configs" / "qc_config.yaml"
DEMO_DIR = ROOT / "tests" / "fixtures" / "demo_sample"
REVIEWED_PATH = ROOT / "reports" / "reviewed_warnings.json"

# Inline Lucide-style SVGs (no emojis as icons)
SVG_SHIELD_ERR = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>'
SVG_WARN = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
SVG_PASS = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>'


def _inject_design_system() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --bg: #0F172A;
            --card: #1B2336;
            --muted: #272F42;
            --border: #334155;
            --text: #F8FAFC;
            --text-muted: #94A3B8;
            --error: #DC2626;
            --warn: #D97706;
            --pass: #16A34A;
            --accent: #2563EB;
        }

        html, body, [class*="css"] {
            font-family: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        code, pre, .mono {
            font-family: 'JetBrains Mono', monospace !important;
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
        }
        .gate-bar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
            padding: 14px 18px;
            border-radius: 10px;
            margin-bottom: 16px;
            font-weight: 600;
            font-size: 15px;
            transition: border-color 180ms ease, background 180ms ease;
        }
        .gate-left {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .gate-meta {
            font-family: 'JetBrains Mono', monospace;
            font-size: 13px;
            opacity: 0.9;
        }
        .gate-rework {
            background: rgba(220, 38, 38, 0.14);
            border: 1px solid rgba(220, 38, 38, 0.65);
            color: #FCA5A5;
        }
        .gate-hold {
            background: rgba(217, 119, 6, 0.14);
            border: 1px solid rgba(217, 119, 6, 0.65);
            color: #FCD34D;
        }
        .gate-release {
            background: rgba(22, 163, 74, 0.14);
            border: 1px solid rgba(22, 163, 74, 0.65);
            color: #86EFAC;
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 18px;
        }
        @media (max-width: 960px) {
            .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        .kpi-card {
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 12px 14px;
        }
        .kpi-label {
            color: var(--text-muted);
            font-size: 12px;
            font-weight: 500;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 4px;
        }
        .kpi-value {
            color: var(--text);
            font-family: 'JetBrains Mono', monospace;
            font-size: 22px;
            font-weight: 600;
            line-height: 1.2;
        }
        .kpi-err .kpi-value { color: #FCA5A5; }
        .kpi-warn .kpi-value { color: #FCD34D; }
        .kpi-pass .kpi-value { color: #86EFAC; }
        .detail-card {
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 14px 16px;
            margin: 10px 0 14px 0;
        }
        .badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 999px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            font-weight: 600;
            margin-right: 6px;
        }
        .badge-err { background: rgba(220, 38, 38, 0.2); color: #FCA5A5; border: 1px solid rgba(220, 38, 38, 0.5); }
        .badge-warn { background: rgba(217, 119, 6, 0.2); color: #FCD34D; border: 1px solid rgba(217, 119, 6, 0.5); }
        .badge-cat { background: rgba(37, 99, 235, 0.2); color: #93C5FD; border: 1px solid rgba(37, 99, 235, 0.45); }
        @media (prefers-reduced-motion: reduce) {
            * { transition: none !important; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _build_override_config(
    base_cfg: QCConfig,
    tol_px: float,
    min_w: float,
    dup_iou: float,
    warn_hold_ratio: float,
) -> QCConfig:
    raw = json.loads(json.dumps(base_cfg.raw))
    raw["rules"]["bbox_bounds"]["tolerance_px"] = float(tol_px)
    raw["rules"]["bbox_tiny"]["min_width_px"] = float(min_w)
    raw["rules"]["bbox_tiny"]["min_height_px"] = float(min_w)
    raw["rules"]["bbox_duplicate"]["iou_error_threshold"] = float(dup_iou)
    raw["gate"]["warn_ratio_hold"] = float(warn_hold_ratio)
    cfg_sha = hashlib.sha256(json.dumps(raw, sort_keys=True).encode("utf-8")).hexdigest()
    return replace(
        base_cfg,
        raw=raw,
        config_sha256=cfg_sha,
        gate=raw["gate"],
        rules=raw["rules"],
    )


@st.cache_data(show_spinner=False)
def run_qc_pipeline_cached(
    xml_bytes: bytes,
    xml_sha256: str,
    profile_name: str,
    config_json: str,
    config_sha256: str,
    images_dir_str: str,
    dataset_format: str = "cvat_xml",
    ins_seg_dir_str: str = "",
) -> tuple[list[FrameRecord], QCRunResult]:
    """Parse annotations (CVAT XML or BDD100K JSON), normalize frames, and execute QC Engine."""
    raw_cfg = json.loads(config_json)
    cfg = QCConfig(
        raw=raw_cfg,
        config_sha256=config_sha256,
        dataset=raw_cfg["dataset"],
        gate=raw_cfg["gate"],
        class_alias_map=raw_cfg.get("class_alias_map") or {},
        profiles=raw_cfg["profiles"],
        rules=raw_cfg["rules"],
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        img_dir = Path(images_dir_str) if images_dir_str else None
        resolved_img_dir = img_dir if (img_dir and img_dir.is_dir()) else None
        if dataset_format == "bdd100k":
            ann_path = Path(tmp_dir) / "annotations.json"
            ann_path.write_bytes(xml_bytes)
            bezier_samples = int(
                cfg.get_rule("polygon_validity").get("bezier_samples_per_segment", 8)
            )
            ins_dir = Path(ins_seg_dir_str) if ins_seg_dir_str else None
            resolved_ins_dir = ins_dir if (ins_dir and ins_dir.is_dir()) else None
            ins_seg_category_map = cfg.get_profile(profile_name).get(
                "ins_seg_category_map"
            )
            frames = BDD100KParser(
                bezier_samples=bezier_samples,
                ins_seg_dir=resolved_ins_dir,
                ins_seg_category_map=ins_seg_category_map,
            ).parse(
                ann_path,
                images_dir=resolved_img_dir,
            )
        else:
            xml_path = Path(tmp_dir) / "annotations.xml"
            xml_path.write_bytes(xml_bytes)
            frames = CVATXMLParser().parse(
                xml_path,
                images_dir=resolved_img_dir,
            )

    frames = normalize_frames(frames, cfg)
    result = run_qc(
        frames=frames,
        config=cfg,
        profile_name=profile_name,
        dataset_format=dataset_format,
    )
    return frames, result


def _render_reports_bytes(result: QCRunResult) -> tuple[bytes, bytes]:
    with tempfile.TemporaryDirectory() as tmp_dir:
        csv_path, json_path = write_reports(result, Path(tmp_dir))
        return csv_path.read_bytes(), json_path.read_bytes()


def _error_to_dict(err: ErrorRecord) -> dict[str, Any]:
    return {
        "frame_id": err.frame_id,
        "annotation_id": err.annotation_id,
        "related_annotation_id": err.related_annotation_id,
        "class_name": err.class_name,
        "error_type": err.error_type,
        "severity": err.severity,
        "qc_category": err.qc_category,
        "cvat_issue_type": err.cvat_issue_type,
        "guideline_ref": err.guideline_ref,
        "message": err.message,
        "location": err.location,
        "metrics": err.metrics,
    }


def _compute_gate_with_reviewed(
    result: QCRunResult,
    reviewed: dict[str, dict[str, str]],
    warn_ratio_hold: float,
) -> tuple[str, int, int, int, float]:
    n_errors = int(result.summary.get("error_count", 0))
    total_frames = max(1, int(result.summary.get("total_frames", 0)))
    unreviewed_warn_frames = {
        e.frame_id
        for e in result.errors
        if e.severity == "WARNING"
        and f"{e.frame_id}|{e.annotation_id}|{e.error_type}" not in reviewed
    }
    n_unreviewed_warns = sum(
        1
        for e in result.errors
        if e.severity == "WARNING"
        and f"{e.frame_id}|{e.annotation_id}|{e.error_type}" not in reviewed
    )
    warn_ratio = len(unreviewed_warn_frames) / total_frames
    if n_errors > 0:
        return "REWORK", n_errors, n_unreviewed_warns, len(unreviewed_warn_frames), warn_ratio
    if warn_ratio >= warn_ratio_hold:
        return "HOLD", n_errors, n_unreviewed_warns, len(unreviewed_warn_frames), warn_ratio
    return "RELEASE", n_errors, n_unreviewed_warns, len(unreviewed_warn_frames), warn_ratio


def _load_initial_reviewed() -> dict[str, dict[str, str]]:
    if not REVIEWED_PATH.is_file():
        return {}
    try:
        payload = json.loads(REVIEWED_PATH.read_text(encoding="utf-8"))
        items = payload.get("reviewed", []) if isinstance(payload, dict) else payload
        out: dict[str, dict[str, str]] = {}
        for item in items:
            key = f"{item['frame_id']}|{item['annotation_id']}|{item['error_type']}"
            out[key] = {"reason": str(item.get("reason", "Đã kiểm tra mắt, hợp lệ"))}
        return out
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return {}


def _save_reviewed_file(reviewed: dict[str, dict[str, str]]) -> None:
    REVIEWED_PATH.parent.mkdir(parents=True, exist_ok=True)
    items = []
    for key, meta in sorted(reviewed.items()):
        frame_id, ann_id, error_type = key.split("|", 2)
        items.append(
            {
                "frame_id": frame_id,
                "annotation_id": ann_id,
                "error_type": error_type,
                "reason": meta.get("reason", ""),
            }
        )
    REVIEWED_PATH.write_text(
        json.dumps({"reviewed": items}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _annotation_area_px2(ann: AnnotationRecord) -> float:
    """Return annotation area in px^2 for stats aggregation, or NaN if unavailable."""
    if ann.bbox is not None:
        return float(ann.bbox.area)
    if ann.mask is not None and ann.mask.mask is not None:
        return float(np.count_nonzero(ann.mask.mask))
    if ann.shape_type == "polygon" and ann.polygons:
        total_area = 0.0
        has_valid = False
        for poly in ann.polygons:
            pts = poly.exterior
            if len(pts) >= 3 and all(math.isfinite(x) and math.isfinite(y) for x, y in pts):
                s = sum(
                    pts[i][0] * pts[(i + 1) % len(pts)][1]
                    - pts[(i + 1) % len(pts)][0] * pts[i][1]
                    for i in range(len(pts))
                )
                total_area += abs(s) * 0.5
                has_valid = True
        return total_area if has_valid else float("nan")
    return float("nan")


def main() -> None:
    st.set_page_config(
        page_title="T022 · Auto-QC Pre-submission",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_design_system()

    base_cfg = load_config(CONFIG_PATH)
    if "reviewed_warnings" not in st.session_state:
        st.session_state["reviewed_warnings"] = _load_initial_reviewed()

    st.title("T022 · Pre-submission Auto-QC (N2-04A)")
    st.caption(
        "Máy kiểm quy tắc, người kiểm ý nghĩa — Read-only 100% trước khi bấm Finish the job trên CVAT cohort-5a"
    )

    with st.sidebar:
        st.header("Cấu hình kiểm định")
        profile_name = st.selectbox(
            "Profile dữ liệu",
            list(base_cfg.profiles.keys()),
            index=0,
        )
        dataset_format = st.selectbox(
            "Định dạng dữ liệu",
            ["cvat_xml", "bdd100k"],
            index=0,
        )
        uploaded_xml = st.file_uploader(
            "Nạp file annotation (CVAT XML hoặc BDD100K JSON)",
            type=["xml", "json"],
        )
        custom_img_dir = st.text_input(
            "Thư mục ảnh cục bộ (tùy chọn)",
            value=str(DEMO_DIR / "images"),
            help="Chỉ đọc; dùng để kiểm tra kích thước thực tế và vẽ overlay.",
        )
        ins_seg_dir = ""
        if dataset_format == "bdd100k":
            ins_seg_dir = st.text_input(
                "Thư mục ins_seg PNG (tùy chọn)",
                value="",
                help="Chỉ đọc; dùng để nạp mask 10K ins_seg cho BDD100K.",
            )

        with st.form("qc_thresholds_form"):
            tol_px = st.slider(
                "Dung sai tràn viền (px)",
                0.0,
                5.0,
                float(base_cfg.rules["bbox_bounds"]["tolerance_px"]),
                0.5,
            )
            min_w = st.slider(
                "Kích thước BBox tối thiểu (px)",
                2.0,
                24.0,
                float(base_cfg.rules["bbox_tiny"]["min_width_px"]),
                1.0,
            )
            dup_iou = st.slider(
                "Ngưỡng IoU trùng lặp",
                0.50,
                0.99,
                float(base_cfg.rules["bbox_duplicate"]["iou_error_threshold"]),
                0.05,
            )
            warn_hold_pct = st.slider(
                "Ngưỡng HOLD (% frame có WARNING)",
                1,
                30,
                int(float(base_cfg.gate["warn_ratio_hold"]) * 100),
                1,
            )
            st.form_submit_button("Chạy QC", type="primary", width="stretch")

    active_cfg = _build_override_config(
        base_cfg,
        tol_px=tol_px,
        min_w=min_w,
        dup_iou=dup_iou,
        warn_hold_ratio=warn_hold_pct / 100.0,
    )

    if uploaded_xml is not None:
        xml_bytes = uploaded_xml.getvalue()
    elif dataset_format == "bdd100k":
        st.info("Đã chọn định dạng BDD100K. Vui lòng upload file JSON BDD100K ở thanh bên để chạy Auto-QC.")
        return
    else:
        demo_xml = DEMO_DIR / "annotations.xml"
        if not demo_xml.is_file():
            st.info("Chưa có dữ liệu mẫu. Hãy chạy `python scripts/create_demo_sample.py` hoặc upload file CVAT XML ở thanh bên.")
            return
        xml_bytes = demo_xml.read_bytes()

    xml_sha = hashlib.sha256(xml_bytes).hexdigest()
    cfg_json = json.dumps(active_cfg.raw, sort_keys=True)
    frames, result = run_qc_pipeline_cached(
        xml_bytes=xml_bytes,
        xml_sha256=xml_sha,
        profile_name=profile_name,
        config_json=cfg_json,
        config_sha256=active_cfg.config_sha256,
        images_dir_str=custom_img_dir.strip(),
        dataset_format=dataset_format,
        ins_seg_dir_str=ins_seg_dir.strip(),
    )

    reviewed = st.session_state["reviewed_warnings"]
    gate, n_errors, n_unrev_warns, n_unrev_frames, warn_ratio = _compute_gate_with_reviewed(
        result,
        reviewed,
        float(active_cfg.gate["warn_ratio_hold"]),
    )

    if gate == "REWORK":
        gate_css, gate_icon = "gate-rework", SVG_SHIELD_ERR
        gate_msg = f"REWORK — Còn {n_errors} ERROR bắt buộc sửa trước khi nộp job"
    elif gate == "HOLD":
        gate_css, gate_icon = "gate-hold", SVG_WARN
        gate_msg = (
            f"HOLD — {n_unrev_frames}/{result.summary['total_frames']} frame ({warn_ratio:.0%}) "
            f"có WARNING chưa duyệt (ngưỡng {active_cfg.gate['warn_ratio_hold']:.0%})"
        )
    else:
        gate_css, gate_icon = "gate-release", SVG_PASS
        gate_msg = "RELEASE — Đạt cổng QC, sẵn sàng nộp job trên CVAT"

    st.markdown(
        f"""
        <div class="gate-bar {gate_css}" role="status" aria-live="polite">
            <div class="gate-left">{gate_icon}<span>{gate_msg}</span></div>
            <div class="gate-meta">profile={profile_name} · sha={active_cfg.config_sha256[:8]} · {result.summary['execution_time_sec']:.3f}s</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">Tổng Frame</div><div class="kpi-value">{result.summary['total_frames']}</div></div>
            <div class="kpi-card"><div class="kpi-label">Tổng Annotation</div><div class="kpi-value">{result.summary['total_annotations']}</div></div>
            <div class="kpi-card kpi-err"><div class="kpi-label">ERROR (Chặn)</div><div class="kpi-value">{n_errors}</div></div>
            <div class="kpi-card kpi-warn"><div class="kpi-label">WARNING Chưa duyệt</div><div class="kpi-value">{n_unrev_warns}</div></div>
            <div class="kpi-card kpi-pass"><div class="kpi-label">Thời gian QC</div><div class="kpi-value">{result.summary['execution_time_sec']:.3f}s</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_qc, tab_charts, tab_stats = st.tabs(
        ["Kiểm định & Overlay", "Biểu đồ phân bố lỗi", "Thống kê nhất quán (Consistency)"]
    )

    with tab_qc:
        if not result.errors:
            st.success("Không phát hiện lỗi quy tắc hay hình học nào. Bạn có thể bấm Finish the job trên CVAT.")
            return

        records = [_error_to_dict(e) for e in result.errors]
        df = pd.DataFrame(records)

        f1, f2, f3, f4 = st.columns([1.0, 1.2, 1.3, 1.5])
        sev_filter = f1.multiselect("Mức độ", ["ERROR", "WARNING"], default=["ERROR", "WARNING"])
        cat_opts = sorted(df["qc_category"].unique())
        cat_filter = f2.multiselect("Nhóm tiêu chí", cat_opts, default=cat_opts)
        err_opts = sorted(df["error_type"].unique())
        err_filter = f3.multiselect("Mã lỗi", err_opts, default=err_opts)
        search_q = f4.text_input("Tìm Frame ID / Annotation ID", placeholder="VD: G01_B004 hoặc shape_1")

        mask = (
            df["severity"].isin(sev_filter)
            & df["qc_category"].isin(cat_filter)
            & df["error_type"].isin(err_filter)
        )
        if search_q.strip():
            q = search_q.strip().lower()
            mask = mask & (
                df["frame_id"].str.lower().str.contains(q, na=False)
                | df["annotation_id"].str.lower().str.contains(q, na=False)
            )
        df_view = df[mask].reset_index(drop=True)

        left, right = st.columns([1.05, 1.25], gap="large")
        with left:
            st.subheader(f"Danh sách lỗi ({len(df_view)})")
            if df_view.empty:
                st.info("Không có lỗi khớp bộ lọc hiện tại.")
            else:
                options = [
                    f"[{r['severity']}] {r['frame_id']} · {r['error_type']} ({r['class_name']})"
                    for _, r in df_view.iterrows()
                ]
                sel_idx = st.selectbox(
                    "Chọn dòng lỗi để kiểm tra trên ảnh",
                    range(len(options)),
                    format_func=lambda i: options[i],
                )
                sel_err_obj = next(
                    e
                    for e in result.errors
                    if (
                        e.frame_id == df_view.iloc[sel_idx]["frame_id"]
                        and e.annotation_id == df_view.iloc[sel_idx]["annotation_id"]
                        and e.error_type == df_view.iloc[sel_idx]["error_type"]
                        and e.message == df_view.iloc[sel_idx]["message"]
                    )
                )

                sev_badge = "badge-err" if sel_err_obj.severity == "ERROR" else "badge-warn"
                issue_tag = f" · CVAT: {sel_err_obj.cvat_issue_type}" if sel_err_obj.cvat_issue_type else ""
                st.markdown(
                    f"""
                    <div class="detail-card">
                        <div>
                            <span class="badge {sev_badge}">{sel_err_obj.severity}</span>
                            <span class="badge badge-cat">{sel_err_obj.qc_category}</span>
                            <span class="mono" style="font-size:12px;color:#94A3B8;">{sel_err_obj.guideline_ref or "Guideline V1"}{issue_tag}</span>
                        </div>
                        <div style="margin-top:8px;font-size:14px;"><strong>ID:</strong> <code>{sel_err_obj.annotation_id}</code></div>
                        <div style="margin-top:4px;font-size:14px;">{sel_err_obj.message}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if sel_err_obj.severity == "WARNING":
                    wkey = f"{sel_err_obj.frame_id}|{sel_err_obj.annotation_id}|{sel_err_obj.error_type}"
                    is_ack = wkey in reviewed
                    reason = st.text_input(
                        "Lý do giữ nguyên (nếu hợp lệ)",
                        value=reviewed.get(wkey, {}).get("reason", ""),
                    )
                    b1, b2 = st.columns(2)
                    if b1.button(
                        "Đã xem, giữ nguyên" if not is_ack else "Cập nhật lý do duyệt",
                        width="stretch",
                    ):
                        st.session_state["reviewed_warnings"][wkey] = {
                            "reason": reason or "Đã kiểm tra mắt, hợp lệ"
                        }
                        _save_reviewed_file(st.session_state["reviewed_warnings"])
                        st.rerun()
                    if is_ack and b2.button("Bỏ đánh dấu đã xem", width="stretch"):
                        st.session_state["reviewed_warnings"].pop(wkey, None)
                        _save_reviewed_file(st.session_state["reviewed_warnings"])
                        st.rerun()

                frame_issues = [e for e in result.errors if e.frame_id == sel_err_obj.frame_id]
                single_issue = (
                    f"[{sel_err_obj.qc_category}] {sel_err_obj.error_type} | Frame: {sel_err_obj.frame_id} | "
                    f"ID: {sel_err_obj.annotation_id} | {sel_err_obj.message}"
                )
                whole_frame_issue = "\n".join(
                    f"- [{e.severity}][{e.qc_category}] {e.error_type} ({e.annotation_id}): {e.message}"
                    for e in frame_issues
                )
                copy_mode = st.radio(
                    "Nội dung Issue để dán vào CVAT",
                    ["Lỗi đang chọn", f"Cả frame ({len(frame_issues)} lỗi)"],
                    horizontal=True,
                )
                st.code(
                    single_issue if copy_mode == "Lỗi đang chọn" else whole_frame_issue,
                    language="text",
                )

            csv_bytes, json_bytes = _render_reports_bytes(result)
            dl1, dl2 = st.columns(2)
            dl1.download_button(
                "Tải errors.csv",
                csv_bytes,
                "errors.csv",
                "text/csv",
                width="stretch",
            )
            dl2.download_button(
                "Tải errors.json",
                json_bytes,
                "errors.json",
                "application/json",
                width="stretch",
            )

        with right:
            st.subheader("Trình xem ảnh & Overlay")
            if not df_view.empty:
                t1, t2, t3 = st.columns(3)
                show_all = t1.checkbox("Hiện tất cả nhãn", value=True)
                zoom_crop = t2.checkbox("Phóng to vùng lỗi", value=False)
                show_repair = t3.checkbox("Xem trước bản sửa", value=True)
                frame_obj = next(fr for fr in frames if fr.frame_id == sel_err_obj.frame_id)
                img_path: Optional[Path] = Path(frame_obj.image_path) if frame_obj.image_path else None
                rgb = draw_overlay(
                    image_path=img_path,
                    frame=frame_obj,
                    error=sel_err_obj,
                    show_all=show_all,
                    show_repair=show_repair,
                    zoom_crop=zoom_crop,
                    color_map_hex=active_cfg.get_profile(profile_name).get("color_map_hex"),
                )
                st.image(
                    rgb,
                    caption=f"{sel_err_obj.frame_id} — {sel_err_obj.annotation_id}",
                    width="stretch",
                )

    with tab_charts:
        st.subheader("Phân bố lỗi theo Mã lỗi & Class")
        if result.errors:
            edf = pd.DataFrame([_error_to_dict(e) for e in result.errors])
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Theo mã lỗi (`error_type`)**")
                by_type = edf.groupby("error_type").size().rename("count")
                st.bar_chart(by_type)
            with c2:
                st.markdown("**Theo lớp (`class_name`)**")
                by_cls = edf.groupby("class_name").size().rename("count")
                st.bar_chart(by_cls)
        else:
            st.info("Không có lỗi để thống kê.")

    with tab_stats:
        st.subheader("Thống kê mật độ & thuộc tính theo Class (Consistency)")
        rows = []
        for fr in frames:
            for ann in fr.annotations:
                area = _annotation_area_px2(ann)
                rows.append(
                    {
                        "frame_id": fr.frame_id,
                        "class_name": ann.class_name,
                        "area_px2": area,
                        "occluded": ann.attributes.get("occluded"),
                        "truncated": ann.attributes.get("truncated"),
                    }
                )
        if rows:
            sdf = pd.DataFrame(rows)
            sdf["area_px2"] = pd.to_numeric(sdf["area_px2"], errors="coerce")
            summary_tbl = (
                sdf.groupby("class_name", as_index=False)
                .agg(
                    so_luong=("frame_id", "count"),
                    dien_tich_trung_vi=("area_px2", "median"),
                    ty_le_occluded=(
                        "occluded",
                        lambda s: round(float(s.dropna().mean()), 2) if len(s.dropna()) else None,
                    ),
                    ty_le_truncated=(
                        "truncated",
                        lambda s: round(float(s.dropna().mean()), 2) if len(s.dropna()) else None,
                    ),
                )
            )
            st.dataframe(summary_tbl, width="stretch", hide_index=True)
        else:
            st.info("Chưa có annotation nào trong file đầu vào.")


if __name__ == "__main__":
    main()
