from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from qc_engine.case_discussion import (  # noqa: E402
    add_case_message,
    build_case_card,
    list_case_messages,
)
from qc_engine.rulings import RulingStore  # noqa: E402


def test_add_and_list_case_messages_append_only_utf8(tmp_path: Path) -> None:
    store = RulingStore(tmp_path / "rulings.json")
    case = store.open_case(
        frame_id="f1.jpg",
        annotation_id="a1",
        error_type="UNCERTAIN_CLASS",
        class_name="truck",
        lane="ASK_MODELING",
        question="Xe tải bị che nửa thân?",
        actor="Minh",
        role="Annotator",
    )

    m1 = add_case_message(store, case.case_id, actor="Minh", role="Annotator", text="Đã kiểm tra lại góc nhìn.")
    m2 = add_case_message(store, case.case_id, actor="Lan", role="QC", text="Chuyển Modeling xác nhận.")

    assert m1["ts"]
    assert m2["actor"] == "Lan"
    msgs = list_case_messages(store, case.case_id)
    assert len(msgs) == 2
    assert msgs[0]["text"] == "Đã kiểm tra lại góc nhìn."
    assert msgs[1]["text"] == "Chuyển Modeling xác nhận."


def test_case_discussion_rejects_unknown_role_and_unknown_case(tmp_path: Path) -> None:
    store = RulingStore(tmp_path / "rulings.json")
    case = store.open_case(
        frame_id="f1.jpg",
        annotation_id="a1",
        error_type="BBOX_TINY",
        class_name="car",
        lane="ASK_LEAD",
        question="Hỏi?",
        actor="Minh",
        role="Annotator",
    )

    with pytest.raises(ValueError):
        add_case_message(store, case.case_id, actor="X", role="Guest", text="Hi")

    with pytest.raises(KeyError):
        add_case_message(store, "C-00000000", actor="Minh", role="Annotator", text="Hi")

    with pytest.raises(KeyError):
        list_case_messages(store, "C-00000000")


def test_build_case_card_truncates_summary_under_1800_chars(tmp_path: Path) -> None:
    store = RulingStore(tmp_path / "rulings.json")
    long_q = "A" * 2500
    case = store.open_case(
        frame_id="f1.jpg",
        annotation_id="a1",
        error_type="UNCERTAIN_SCOPE",
        class_name="truck",
        lane="ASK_MODELING",
        question=long_q,
        actor="Minh",
        role="Annotator",
    )
    card = build_case_card(case, cvat_url="http://localhost:8080/tasks/1/jobs/1?frame=0", app_url="http://localhost:8000")
    assert card["case_id"] == case.case_id
    assert len(card["summary_text"]) <= 1800
    assert card["cvat_url"] == "http://localhost:8080/tasks/1/jobs/1?frame=0"
