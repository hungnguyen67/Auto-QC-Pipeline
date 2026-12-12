"""Read-only in-app Hermes Copilot helpers for T022 Auto-QC (Lead & Annotation desks).

Reads LLM configuration from environment variables or `~/.hermes/config.yaml`
(written by `scripts/setup_hermes_agent.py`) and gracefully falls back to
deterministic guideline + precedent synthesis when no live LLM endpoint is
reachable so the UI remains 100% responsive and Read-Only at all times.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

import httpx
import yaml

ALLOWED_DECISIONS = ("VALID", "INVALID", "NEEDS_CHANGE")

# Deterministic Cohort 5A / BDD100K rule playbooks used for grounded context & offline fallback.
RULE_PLAYBOOKS: dict[str, dict[str, Any]] = {
    "POLYGON_SELF_INTERSECTION": {
        "default_decision": "NEEDS_CHANGE",
        "vi_rationale": "Tách polygon tự cắt (dạng bowtie) thành 2 polygon sạch không giao nhau, giữ chung instance ID và không vẽ cầu nối ngang qua vật cản theo guideline hình học.",
        "en_rationale": "Split the self-intersecting (bowtie) polygon into two clean non-overlapping polygons sharing the same instance ID; never bridge across an occluder.",
        "vi_steps": [
            "Mở đúng frame và chọn annotation_id bị lỗi POLYGON_SELF_INTERSECTION trên CVAT.",
            "Xóa các đỉnh tạo nút thắt (bowtie) hoặc tách thành 2 polygon riêng không tự cắt nhau.",
            "Giữ nguyên class và gán chung group/instance ID nếu vật thể bị cột/biển báo che ở giữa.",
            "Lưu trên CVAT và phản hồi lại để QC quét kiểm tra cổng RELEASE.",
        ],
        "en_steps": [
            "Open the target frame and select the flagged annotation_id in CVAT.",
            "Remove the crossing vertices (bowtie pinch) or split into two clean non-intersecting polygons.",
            "Keep the same class and assign the same group/instance ID if split by an occluder.",
            "Save in CVAT and reply on this thread for QC re-scan.",
        ],
    },
    "BBOX_OUT_OF_BOUNDS": {
        "default_decision": "NEEDS_CHANGE",
        "vi_rationale": "Kéo cạnh BBox tràn biên về sát mép ảnh hợp lệ (0..width, 0..height) và bật thuộc tính truncated=true theo quy tắc biên ảnh.",
        "en_rationale": "Clamp the overflowing BBox edge back inside image bounds (0..width, 0..height) and enable truncated=true.",
        "vi_steps": [
            "Mở frame tương ứng trên CVAT và phóng to mép ảnh tại vị trí annotation_id.",
            "Kéo cạnh khung BBox vượt quá kích thước ảnh về đúng biên ảnh (x_min >= 0, x_max <= width).",
            "Bật thuộc tính truncated=true nếu vật thể bị cắt bởi khung hình.",
            "Lưu trên CVAT và gửi phản hồi xác nhận trên luồng ca khó.",
        ],
        "en_steps": [
            "Open the frame in CVAT and zoom into the image boundary at annotation_id.",
            "Clamp the overflowing BBox edges inside valid image bounds (0..width, 0..height).",
            "Set truncated=true if the object extends beyond the frame edge.",
            "Save in CVAT and post a confirmation reply on this case.",
        ],
    },
    "BBOX_TOO_SMALL": {
        "default_decision": "INVALID",
        "vi_rationale": "Vật thể quá nhỏ dưới ngưỡng tối thiểu của guideline (nhiễu click hoặc vật quá xa không thể nhận diện rõ) — khuyến nghị xóa nhãn trừ khi có ngoại lệ theo class từ Modeling.",
        "en_rationale": "Object is below minimum pixel threshold (accidental click or unrecognizable distant object) — remove annotation unless Modeling explicitly requires distant instances.",
        "vi_steps": [
            "Phóng to vùng chứa annotation_id trên CVAT để xác nhận vật thể thật hay nhiễu click.",
            "Nếu là nhiễu click hoặc vật quá xa mờ dưới ngưỡng px quy định, xóa BBox này.",
            "Nếu vật thể thực sự rõ nét nhưng bị vẽ thiếu, kéo lại khung bao sát toàn bộ vật thể.",
            "Lưu trên CVAT và phản hồi để QC chạy kiểm tra lại.",
        ],
        "en_steps": [
            "Zoom into annotation_id in CVAT to verify whether it is a real object or an accidental click.",
            "Delete the BBox if it is click noise or an unrecognizable distant object below threshold.",
            "If it is a valid visible object drawn too tightly, resize the box to cover the full extent.",
            "Save in CVAT and reply on the thread for QC re-scan.",
        ],
    },
    "BBOX_DUPLICATE_SAME_CLASS": {
        "default_decision": "NEEDS_CHANGE",
        "vi_rationale": "Hai BBox cùng class chồng khít với IoU cao — kiểm tra xem có bị vẽ đúp 1 vật thể không; giữ 1 khung chuẩn nhất và xóa khung trùng lặp.",
        "en_rationale": "Two same-class BBoxes overlap with high IoU — verify whether the same object was labeled twice; keep the tighter box and remove the duplicate.",
        "vi_steps": [
            "Bật hiển thị tất cả nhãn trên frame để so sánh 2 BBox trùng nhau tại annotation_id.",
            "Nếu cùng chỉ vào 1 vật thể, giữ lại BBox ôm sát nhất và xóa BBox dư thừa.",
            "Nếu thực sự là 2 vật thể đứng sau nhau, tinh chỉnh biên và cập nhật thuộc tính occluded=true cho vật phía sau.",
            "Lưu trên CVAT và báo lại cho QC.",
        ],
        "en_steps": [
            "Show all labels on the frame to compare the overlapping same-class BBoxes.",
            "If both cover the same object, keep the tighter box and delete the duplicate.",
            "If two distinct objects overlap, tighten boundaries and set occluded=true on the rear object.",
            "Save in CVAT and notify QC on this thread.",
        ],
    },
    "INVALID_CLASS_NAME": {
        "default_decision": "NEEDS_CHANGE",
        "vi_rationale": "Tên class không nằm trong taxonomy chuẩn của profile hiện tại — đổi sang nhãn hợp lệ theo bảng mapping BDD100K / Cohort 5A.",
        "en_rationale": "Class name is outside the active profile taxonomy — remap to the approved BDD100K / Cohort 5A class label.",
        "vi_steps": [
            "Chọn annotation_id có tên class sai trên CVAT.",
            "Đổi label sang đúng tên class trong danh mục taxonomy của project.",
            "Kiểm tra lại các thuộc tính bắt buộc (occluded, truncated) sau khi đổi class.",
            "Lưu trên CVAT và xác nhận trên luồng trao đổi.",
        ],
        "en_steps": [
            "Select the flagged annotation_id in CVAT.",
            "Change the label to a valid taxonomy class from the active profile.",
            "Verify required attributes (occluded, truncated) after changing the class.",
            "Save in CVAT and confirm on the case thread.",
        ],
    },
}


def _load_hermes_yaml_config() -> dict[str, Any]:
    hermes_home = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser()
    cfg_path = hermes_home / "config.yaml"
    if not cfg_path.is_file():
        return {}
    try:
        loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        return dict(loaded) if isinstance(loaded, dict) else {}
    except Exception:
        return {}


def resolve_hermes_llm_config() -> dict[str, str]:
    """Resolve OpenAI-compatible LLM endpoint from env vars or ~/.hermes/config.yaml."""
    cfg = _load_hermes_yaml_config()
    model_block = cfg.get("model") if isinstance(cfg.get("model"), dict) else {}
    providers_block = cfg.get("providers") if isinstance(cfg.get("providers"), dict) else {}
    custom_block = providers_block.get("custom") if isinstance(providers_block.get("custom"), dict) else {}

    base_url = (
        os.environ.get("HERMES_LLM_BASE_URL", "").strip()
        or os.environ.get("OPENAI_BASE_URL", "").strip()
        or str(model_block.get("base_url") or "").strip()
        or str(custom_block.get("base_url") or "").strip()
    )
    model = (
        os.environ.get("HERMES_MODEL", "").strip()
        or str(model_block.get("default") or "").strip()
        or str(custom_block.get("default_model") or "").strip()
    )
    api_key = (
        os.environ.get("HERMES_API_KEY", "").strip()
        or os.environ.get("LOCALAI_API_KEY", "").strip()
        or os.environ.get("OPENAI_API_KEY", "").strip()
        or str(model_block.get("api_key") or "").strip()
        or str(custom_block.get("api_key") or "").strip()
    )

    if base_url:
        base_url = base_url.rstrip("/")
        if not base_url.endswith("/v1"):
            base_url = f"{base_url}/v1"

    return {
        "base_url": base_url,
        "model": model,
        "api_key": api_key,
    }


def get_hermes_status() -> dict[str, Any]:
    """Return non-sensitive Hermes Copilot connectivity configuration."""
    resolved = resolve_hermes_llm_config()
    configured = bool(resolved["base_url"] and resolved["model"])
    return {
        "configured": configured,
        "mode": "live_llm" if configured else "rule_fallback",
        "provider_url": resolved["base_url"] or "",
        "model": resolved["model"] or "rule-precedent-synthesizer",
    }


def _call_hermes_chat_json(system_prompt: str, user_prompt: str, timeout: float = 15.0) -> tuple[Optional[dict[str, Any]], str, str]:
    """Call configured OpenAI-compatible Hermes LLM endpoint expecting a JSON object."""
    resolved = resolve_hermes_llm_config()
    if not resolved["base_url"] or not resolved["model"]:
        return None, "", "No live Hermes LLM configured"

    url = f"{resolved['base_url']}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if resolved["api_key"]:
        headers["Authorization"] = f"Bearer {resolved['api_key']}"

    payload = {
        "model": resolved["model"],
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        if not content:
            return None, resolved["model"], "Empty LLM response"
        # Strip optional markdown code fences
        if content.startswith("```"):
            lines = content.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            content = "\n".join(lines).strip()
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            return None, resolved["model"], "LLM response was not a JSON object"
        return parsed, resolved["model"], ""
    except Exception as exc:
        return None, resolved["model"], f"{type(exc).__name__}: {exc}"


def _format_precedents_context(precedents: list[dict[str, Any]]) -> str:
    if not precedents:
        return "None"
    lines = []
    for p in precedents[:3]:
        lines.append(
            f"- {p.get('case_id', '?')} ({p.get('error_type', '')} / {p.get('class_name', '')}) "
            f"-> {p.get('decision', 'RULED')}: {p.get('answer') or p.get('question') or ''}"
        )
    return "\n".join(lines)


def _format_messages_context(messages: list[dict[str, Any]]) -> str:
    if not messages:
        return "None"
    return "\n".join(
        f"- {m.get('actor', 'User')} ({m.get('role', '')}): {m.get('text', '')}"
        for m in messages[-6:]
    )


def draft_lead_ruling(
    case: dict[str, Any],
    messages: list[dict[str, Any]],
    precedents: list[dict[str, Any]],
    lang: str = "vi",
) -> dict[str, Any]:
    """Draft a suggested Lead ruling (decision + rationale) using Hermes LLM or grounded fallback."""
    vi = lang.lower().startswith("vi")
    error_type = str(case.get("error_type") or "QC_CASE").upper()
    class_name = str(case.get("class_name") or "--")
    frame_id = str(case.get("frame_id") or "--")
    ann_id = str(case.get("annotation_id") or "--")
    question = str(case.get("question") or "")

    system_prompt = (
        "You are Hermes Copilot for T022 Auto-QC (Cohort 5A / BDD100K, strictly Read-Only). "
        "Assist the Team Lead by drafting a concise, guideline-grounded ruling. "
        "Return ONLY valid JSON with keys: "
        '{"decision": "VALID"|"INVALID"|"NEEDS_CHANGE", "answer": "<concise rationale>"}. '
        f"Write the answer in {'Vietnamese' if vi else 'English'}."
    )
    user_prompt = (
        f"Case: {case.get('case_id')} | Rule: {error_type} | Class: {class_name} | "
        f"Frame: {frame_id} | Annotation: {ann_id} | Lane: {case.get('lane')}\n"
        f"Question: {question}\n"
        f"Thread:\n{_format_messages_context(messages)}\n"
        f"Matching Precedents:\n{_format_precedents_context(precedents)}"
    )

    llm_data, model_name, warning = _call_hermes_chat_json(system_prompt, user_prompt)
    if llm_data:
        dec = str(llm_data.get("decision") or "NEEDS_CHANGE").upper()
        if dec not in ALLOWED_DECISIONS:
            dec = "NEEDS_CHANGE"
        ans = str(llm_data.get("answer") or "").strip()
        if ans:
            return {
                "decision": dec,
                "answer": ans,
                "source": "hermes_llm",
                "model": model_name,
                "precedent_count": len(precedents),
                "warning": "",
            }

    # Deterministic grounded fallback (precedent-first, then rule playbook)
    if precedents:
        top = precedents[0]
        dec = str(top.get("decision") or "NEEDS_CHANGE").upper()
        if dec not in ALLOWED_DECISIONS:
            dec = "NEEDS_CHANGE"
        prec_id = top.get("case_id", "precedent")
        prec_ans = str(top.get("answer") or "").strip()
        if vi:
            ans = (
                f"Áp dụng nhất quán theo tiền lệ {prec_id} ({error_type} · {class_name}): "
                f"{prec_ans or 'Chỉnh sửa nhãn trên CVAT theo guideline rồi quét lại.'}"
            )
        else:
            ans = (
                f"Consistent with precedent {prec_id} ({error_type} · {class_name}): "
                f"{prec_ans or 'Update the label in CVAT per guideline and re-scan.'}"
            )
    else:
        pb = RULE_PLAYBOOKS.get(error_type)
        if pb:
            dec = pb["default_decision"]
            ans = pb["vi_rationale"] if vi else pb["en_rationale"]
        else:
            dec = "NEEDS_CHANGE"
            ans = (
                f"Kiểm tra lại nhãn {class_name} tại {frame_id} ({ann_id}) theo guideline cho lỗi {error_type}, chỉnh sửa thủ công trên CVAT và quét lại."
                if vi
                else f"Review {class_name} at {frame_id} ({ann_id}) against the guideline for {error_type}, fix manually in CVAT, and re-scan."
            )

    return {
        "decision": dec,
        "answer": ans,
        "source": "hermes_local_fallback",
        "model": "rule-precedent-synthesizer",
        "precedent_count": len(precedents),
        "warning": warning,
    }


def coach_annotation_fix(
    case: dict[str, Any],
    messages: list[dict[str, Any]],
    precedents: list[dict[str, Any]],
    lang: str = "vi",
) -> dict[str, Any]:
    """Generate step-by-step Read-Only CVAT fix coaching + polished CVAT issue note."""
    vi = lang.lower().startswith("vi")
    error_type = str(case.get("error_type") or "QC_CASE").upper()
    class_name = str(case.get("class_name") or "--")
    frame_id = str(case.get("frame_id") or "--")
    ann_id = str(case.get("annotation_id") or "--")
    question = str(case.get("question") or "")
    raw_decision = case.get("decision")
    lead_decision = "" if raw_decision in (None, "", "None") else str(raw_decision).strip().upper()
    raw_answer = case.get("answer")
    lead_answer = "" if raw_answer in (None, "", "None") else str(raw_answer).strip()

    system_prompt = (
        "You are Hermes Fix Coach for T022 Auto-QC Annotators working in CVAT (Cohort 5A, strictly Read-Only). "
        "Return ONLY valid JSON with keys: "
        '{"steps": ["step 1", "step 2", "step 3"], "cvat_issue_note": "<concise single-paragraph CVAT issue note>"}. '
        f"Write in {'Vietnamese' if vi else 'English'}. Never suggest auto-modifying XML or uploading back to CVAT."
    )
    user_prompt = (
        f"Case: {case.get('case_id')} | Rule: {error_type} | Class: {class_name} | "
        f"Frame: {frame_id} | Annotation: {ann_id}\n"
        f"Issue description: {question}\n"
        f"Lead ruling (if any): {case.get('decision') or 'OPEN'} — {lead_answer}\n"
        f"Thread:\n{_format_messages_context(messages)}\n"
        f"Matching Precedents:\n{_format_precedents_context(precedents)}"
    )

    llm_data, model_name, warning = _call_hermes_chat_json(system_prompt, user_prompt)
    if llm_data and isinstance(llm_data.get("steps"), list) and llm_data["steps"]:
        steps = [str(s).strip() for s in llm_data["steps"] if str(s).strip()][:5]
        issue_note = str(llm_data.get("cvat_issue_note") or "").strip()
        if steps and issue_note:
            return {
                "steps": steps,
                "cvat_issue_note": issue_note,
                "source": "hermes_llm",
                "model": model_name,
                "precedent_count": len(precedents),
                "warning": "",
            }

    pb = RULE_PLAYBOOKS.get(error_type)
    if pb:
        steps = list(pb["vi_steps"] if vi else pb["en_steps"])
    else:
        steps = (
            [
                f"Mở frame {frame_id} trên CVAT và định vị đối tượng {ann_id} (class {class_name}).",
                f"Đối chiếu chi tiết lỗi {error_type} và sửa hình học/thuộc tính trực tiếp trên CVAT.",
                "Lưu thay đổi trên CVAT (không sửa file XML thủ công) và phản hồi lại để QC quét lại.",
            ]
            if vi
            else [
                f"Open frame {frame_id} in CVAT and locate {ann_id} (class {class_name}).",
                f"Fix the {error_type} geometry or attribute issue directly in CVAT.",
                "Save in CVAT and reply on this thread for QC re-scan.",
            ]
        )

    if lead_decision and lead_answer:
        steps.insert(
            0,
            (f"Thực hiện đúng phán quyết Lead ({lead_decision}): {lead_answer}")
            if vi
            else (f"Follow Lead ruling ({lead_decision}): {lead_answer}"),
        )
    elif precedents:
        top = precedents[0]
        steps.append(
            (f"Tham khảo tiền lệ {top.get('case_id')}: {top.get('answer') or ''}")
            if vi
            else (f"Reference precedent {top.get('case_id')}: {top.get('answer') or ''}"),
        )

    summary_text = lead_answer or question or (pb["vi_rationale"] if (pb and vi) else (pb["en_rationale"] if pb else error_type))
    cvat_issue_note = (
        f"[T022 Auto-QC · Hermes] {case.get('case_id')} | {error_type} | "
        f"frame={frame_id} | ann_id={ann_id} | class={class_name} — {summary_text}"
    )

    return {
        "steps": steps[:5],
        "cvat_issue_note": cvat_issue_note,
        "source": "hermes_local_fallback",
        "model": "rule-precedent-synthesizer",
        "precedent_count": len(precedents),
        "warning": warning,
    }
