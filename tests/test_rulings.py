from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from qc_engine.rulings import RulingStore, make_case_id  # noqa: E402


def test_open_case_is_idempotent(tmp_path: Path) -> None:
    store = RulingStore(tmp_path / "rulings.json")
    first = store.open_case(
        frame_id="frame_001.jpg",
        annotation_id="ann_1",
        error_type="UNCERTAIN_CLASS",
        class_name="truck",
        lane="ASK_MODELING",
        question="Xe tải bị cột điện che tách làm 2 polygon có hợp lệ không?",
        actor="Minh",
        role="Annotator",
    )
    second = store.open_case(
        frame_id="frame_001.jpg",
        annotation_id="ann_1",
        error_type="UNCERTAIN_CLASS",
        class_name="truck",
        lane="ASK_MODELING",
        question="Hỏi lại lần 2",
        actor="Lan",
        role="QC",
    )
    assert first.case_id == second.case_id
    assert first.case_id == make_case_id("frame_001.jpg", "ann_1", "UNCERTAIN_CLASS")
    assert first.case_id.startswith("C-")
    assert len(first.case_id) == 10
    assert len(store.list_cases()) == 1


def test_record_ruling_enforces_role_and_appends_audit_event(tmp_path: Path) -> None:
    store = RulingStore(tmp_path / "rulings.json")
    case = store.open_case(
        frame_id="frame_002.jpg",
        annotation_id="ann_2",
        error_type="LOW_VISIBILITY",
        class_name="car",
        lane="ASK_LEAD",
        question="Có cần gán nhãn xe mờ ở xa không?",
        actor="Minh",
        role="Annotator",
    )

    with pytest.raises(PermissionError):
        store.record_ruling(
            case.case_id,
            decision="VALID",
            answer="Hợp lệ",
            actor="Minh",
            role="Annotator",
        )

    answered = store.record_ruling(
        case.case_id,
        decision="VALID",
        answer="Giữ nguyên nhãn, bật occluded=true.",
        actor="Hưng",
        role="Lead",
    )
    assert answered.status == "ANSWERED"
    assert answered.decision == "VALID"
    assert len(answered.events) == 2
    ruling_ev = answered.events[1]
    assert ruling_ev.action == "RULING"
    assert ruling_ev.actor == "Hưng"
    assert ruling_ev.role == "Lead"
    assert ruling_ev.ts


def test_find_precedents_and_open_case_captures_precedents(tmp_path: Path) -> None:
    store = RulingStore(tmp_path / "rulings.json")
    c1 = store.open_case(
        frame_id="f1.jpg",
        annotation_id="a1",
        error_type="BBOX_DUPLICATE",
        class_name="truck",
        lane="ASK_MODELING",
        question="Câu hỏi 1",
        actor="Minh",
        role="Annotator",
    )
    c_other = store.open_case(
        frame_id="f2.jpg",
        annotation_id="a2",
        error_type="BBOX_DUPLICATE",
        class_name="car",
        lane="ASK_MODELING",
        question="Câu hỏi khác class",
        actor="Minh",
        role="Annotator",
    )
    # Open case not yet answered should not appear as precedent
    assert store.find_precedents("BBOX_DUPLICATE", "truck") == []

    store.record_ruling(c1.case_id, decision="VALID", answer="Hợp lệ", actor="Dũng", role="Modeling")
    store.record_ruling(c_other.case_id, decision="INVALID", answer="Không hợp lệ", actor="Dũng", role="Modeling")

    precedents = store.find_precedents("BBOX_DUPLICATE", "truck")
    assert [p.case_id for p in precedents] == [c1.case_id]

    c2 = store.open_case(
        frame_id="f3.jpg",
        annotation_id="a3",
        error_type="BBOX_DUPLICATE",
        class_name="truck",
        lane="ASK_MODELING",
        question="Câu hỏi tương tự",
        actor="Minh",
        role="Annotator",
    )
    assert c2.precedent_ids == [c1.case_id]


def test_corrupt_json_is_backed_up_and_store_initializes_empty(tmp_path: Path) -> None:
    path = tmp_path / "rulings.json"
    path.write_text("{corrupt json!!!", encoding="utf-8")

    store = RulingStore(path)
    assert store.list_cases() == []
    corrupt_backups = list(tmp_path.glob("rulings.json.corrupt*"))
    assert len(corrupt_backups) == 1


def test_utf8_vietnamese_and_newlines_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "rulings.json"
    store = RulingStore(path)
    case = store.open_case(
        frame_id="f_vi.jpg",
        annotation_id="a_vi",
        error_type="ATTRIBUTE_CHECK",
        class_name="xe_tải",
        lane="ASK_LEAD",
        question="Dòng 1: Xe tải bị che\nDòng 2: Có đánh dấu occluded không?",
        actor="Minh",
        role="Annotator",
    )
    store.record_ruling(
        case.case_id,
        decision="NEEDS_CHANGE",
        answer="Cần sửa:\n- Gộp polygon\n- Đặt occluded=true",
        actor="Hưng",
        role="Lead",
    )

    reloaded = RulingStore(path)
    loaded_case = reloaded.list_cases()[0]
    assert "Dòng 1: Xe tải bị che\nDòng 2" in loaded_case.question
    assert "Cần sửa:\n- Gộp polygon" in loaded_case.answer
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert len(raw["cases"]) == 1
