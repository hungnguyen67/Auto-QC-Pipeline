from __future__ import annotations

import csv
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import orca_server


def _build_cvat_xml(images: list[dict]) -> bytes:
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<annotations>",
        "  <version>1.1</version>",
    ]
    for idx, img in enumerate(images):
        name = img["name"]
        w = img.get("width", 1280)
        h = img.get("height", 720)
        lines.append(f'  <image id="{idx}" name="{name}" width="{w}" height="{h}">')
        for box in img.get("boxes", []):
            lines.append(
                f'    <box label="{box["label"]}" source="manual" occluded="0" '
                f'xtl="{box["xtl"]}" ytl="{box["ytl"]}" xbr="{box["xbr"]}" ybr="{box["ybr"]}" z_order="0">'
            )
            lines.append(f'      <attribute name="occluded">{box.get("occluded", "false")}</attribute>')
            lines.append(f'      <attribute name="truncated">{box.get("truncated", "false")}</attribute>')
            lines.append("    </box>")
        for poly in img.get("polygons", []):
            lines.append(
                f'    <polygon label="{poly["label"]}" source="manual" occluded="0" '
                f'points="{poly["points"]}" z_order="{poly.get("z_order", 0)}"/>'
            )
        lines.append("  </image>")
    lines.append("</annotations>")
    return "\n".join(lines).encode("utf-8")


def _build_bdd100k_json() -> bytes:
    payload = [
        {
            "name": "bdd_frame_001.jpg",
            "attributes": {
                "weather": "clear",
                "scene": "city street",
                "timeofday": "daytime",
            },
            "labels": [
                {
                    "id": 1,
                    "category": "car",
                    "attributes": {"occluded": False, "truncated": False},
                    "box2d": {"x1": 100.0, "y1": 100.0, "x2": 260.0, "y2": 240.0},
                }
            ],
        }
    ]
    return json.dumps(payload).encode("utf-8")


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setattr(orca_server, "REVIEWED_PATH", tmp_path / "reviewed_warnings.json")
    orca_server._clear_session_cache()
    return TestClient(orca_server.app)


def test_pilot_queue_rejects_runs_until_a_slot_is_available(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(orca_server, "_RUN_JOB_CACHE", type(orca_server._RUN_JOB_CACHE)())
    monkeypatch.setattr(orca_server, "MAX_PENDING_PILOT_RUNS", 2)
    submitted = []
    monkeypatch.setattr(orca_server._RUN_JOB_EXECUTOR, "submit", submitted.append)

    payload = {"preset_id": "bdd100k_pilot_300"}
    first = client.post("/api/run", data=payload)
    assert first.status_code == 200
    assert client.post("/api/run", data=payload).status_code == 200
    assert client.post("/api/run", data=payload).status_code == 429
    assert len(submitted) == 2

    first_id = first.json()["job_id"]
    orca_server._RUN_JOB_CACHE[first_id] = {"status": "complete"}
    assert client.post("/api/run", data=payload).status_code == 200
    assert len(submitted) == 3


def test_get_config_returns_three_profiles_and_defaults(client: TestClient) -> None:
    resp = client.get("/api/config")
    assert resp.status_code == 200
    data = resp.json()

    assert data["profiles"] == [
        "cvat_bbox_polygon_polyline",
        "cvat_semantic_seg",
        "bdd100k",
    ]
    assert data["formats"] == ["cvat_xml", "bdd100k"]
    assert data["default_profile"] == "cvat_bbox_polygon_polyline"
    assert data["default_format"] == "cvat_xml"
    assert isinstance(data["demo_available"], bool)
    assert data["demo_available"] is True
    assert isinstance(data["default_demo_images_dir"], str)
    assert "demo_sample" in data["default_demo_images_dir"]

    defaults = data["defaults"]
    assert set(defaults.keys()) == {
        "tolerance_px",
        "min_width_px",
        "iou_error_threshold",
        "warn_ratio_hold_pct",
    }


def test_download_guideline_template_returns_vietnamese_docx(client: TestClient) -> None:
    response = client.get("/api/guideline/template")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert 'filename="T022_Guideline_Form_VI.docx"' in response.headers["content-disposition"]
    assert response.content.startswith(b"PK")
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        document_xml = archive.read("word/document.xml")
    assert b'id: ""' in document_xml
    assert b'version: ""' in document_xml
    assert b'profile: ""' in document_xml


def test_blank_guideline_form_can_be_previewed_after_required_fields_are_filled(
    client: TestClient,
) -> None:
    template = (ROOT / "docs" / "GUIDELINE_TEMPLATE.md").read_text(encoding="utf-8")
    filled = (
        template.replace('id: ""', 'id: "test-job"', 1)
        .replace('version: ""', 'version: "1.0"', 1)
        .replace('profile: ""', 'profile: "cvat_bbox_polygon_polyline"', 1)
        .replace('format: ""', 'format: "cvat_xml"', 1)
    )

    response = client.post(
        "/api/guideline/preview",
        files={"file": ("filled-template.md", filled.encode("utf-8"), "text/markdown")},
    )

    assert response.status_code == 200
    assert response.json()["guideline"]["id"] == "test-job"
    assert response.json()["profile"] == "cvat_bbox_polygon_polyline"


def test_guideline_preview_confirmation_and_run_provenance(client: TestClient) -> None:
    sample_path = ROOT / "docs" / "GUIDELINE_UPLOAD_SAMPLE.md"
    preview_resp = client.post(
        "/api/guideline/preview",
        files={"file": (sample_path.name, sample_path.read_bytes(), "text/markdown")},
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()
    assert preview["guideline"]["id"] == "t022-drive-640x640"
    assert preview["profile"] == "cvat_bbox_polygon_polyline"
    assert preview["dataset_format"] == "cvat_xml"
    assert preview["config"]["dataset"]["expected_image_size"] == [640, 640]
    profile_config = preview["config"]["profiles"]["cvat_bbox_polygon_polyline"]
    assert profile_config["allowed_shapes_by_class"]["van"] == ["bbox"]
    assert "truncated" not in profile_config["required_attributes"]["by_shape"]["bbox"]
    assert any(item["label"].endswith("allowed_shapes_by_class.van") for item in preview["thresholds"])
    assert any(
        item["label"].endswith("required_attributes.by_shape.bbox.occluded")
        for item in preview["thresholds"]
    )
    assert any(item["label"] == "rules.bbox_bounds.tolerance_px" for item in preview["thresholds"])

    mismatch_resp = client.post(
        "/api/run",
        data={
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "use_demo": "false",
            "guideline_config": json.dumps(preview["config"]),
            "guideline_id": preview["guideline"]["id"],
            "guideline_version": preview["guideline"]["version"],
        },
    )
    assert mismatch_resp.status_code == 400
    assert "must match" in mismatch_resp.json()["detail"]

    confirmed_config = json.loads(json.dumps(preview["config"]))
    confirmed_config["rules"]["bbox_tiny"]["min_height_px"] = 12.0
    run_resp = client.post(
        "/api/run",
        data={
            "profile": preview["profile"],
            "dataset_format": preview["dataset_format"],
            "use_demo": "true",
            "tolerance_px": str(preview["defaults"]["tolerance_px"]),
            "min_width_px": str(preview["defaults"]["min_width_px"]),
            "iou_error_threshold": str(preview["defaults"]["iou_error_threshold"]),
            "warn_ratio_hold_pct": str(preview["defaults"]["warn_ratio_hold_pct"]),
            "guideline_config": json.dumps(confirmed_config),
            "guideline_id": preview["guideline"]["id"],
            "guideline_version": preview["guideline"]["version"],
        },
    )
    assert run_resp.status_code == 200
    result = run_resp.json()
    assert result["guideline"] == {"id": "t022-drive-640x640", "version": "1.1"}
    cached = orca_server._get_session(result["session_id"])
    assert cached.config.rules["bbox_tiny"]["min_height_px"] == 12.0

    restored = client.get(f"/api/session/{result['session_id']}")
    assert restored.status_code == 200
    assert restored.json()["guideline"] == result["guideline"]


def test_drive_guideline_accepts_van_and_optional_truncated(client: TestClient) -> None:
    sample_path = ROOT / "docs" / "GUIDELINE_UPLOAD_SAMPLE.md"
    preview_resp = client.post(
        "/api/guideline/preview",
        files={"file": (sample_path.name, sample_path.read_bytes(), "text/markdown")},
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()
    xml = b"""<?xml version="1.0" encoding="utf-8"?>
    <annotations><version>1.1</version>
      <image id="0" name="drive_001.jpg" width="640" height="640">
        <box label="van" source="manual" occluded="0" xtl="100" ytl="100" xbr="120" ybr="120" z_order="0">
          <attribute name="occluded">false</attribute>
        </box>
      </image>
    </annotations>"""
    run_resp = client.post(
        "/api/run",
        data={
            "profile": preview["profile"],
            "dataset_format": preview["dataset_format"],
            "use_demo": "false",
            "guideline_config": json.dumps(preview["config"]),
            "guideline_id": preview["guideline"]["id"],
            "guideline_version": preview["guideline"]["version"],
        },
        files={"file": ("drive.xml", xml, "application/xml")},
    )
    assert run_resp.status_code == 200
    error_types = {error["error_type"] for error in run_resp.json()["errors"]}
    assert "MISSING_REQUIRED_ATTRIBUTE" not in error_types
    assert "INVALID_CLASS_NAME" not in error_types
    assert "IMAGE_SPEC_MISMATCH" not in error_types


def test_post_run_demo_sample_profile_a_and_overlay_png(client: TestClient) -> None:
    resp = client.post(
        "/api/run",
        data={
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "use_demo": "true",
            "images_dir": str(orca_server.DEMO_DIR / "images"),
            "ins_seg_dir": "",
            "tolerance_px": "1.0",
            "min_width_px": "8.0",
            "iou_error_threshold": "0.90",
            "warn_ratio_hold_pct": "10",
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["session_id"]
    assert data["profile"] == "cvat_bbox_polygon_polyline"
    assert data["dataset_format"] == "cvat_xml"
    assert len(data["config_sha256"]) == 64
    assert data["gate_decision"] in {"RELEASE", "HOLD", "REWORK"}
    assert isinstance(data["summary"], dict)
    assert isinstance(data["errors"], list)
    assert len(data["errors"]) > 0
    assert len(data["frame_list"]) > 0
    assert {"frame_id", "width", "height", "annotation_count"} <= set(data["frame_list"][0].keys())
    assert len(data["consistency_stats"]) > 0
    assert {"class_name", "count", "median_area_px2", "occluded_rate", "truncated_rate"} <= set(
        data["consistency_stats"][0].keys()
    )
    assert data["images_dir_warning"] is None

    sid = data["session_id"]
    overlay_resp = client.get(
        f"/api/overlay/{sid}",
        params={
            "error_index": 0,
            "show_all": "true",
            "zoom_crop": "false",
            "show_repair": "true",
        },
    )
    assert overlay_resp.status_code == 200
    assert overlay_resp.headers["content-type"] == "image/png"
    assert overlay_resp.content.startswith(b"\x89PNG\r\n\x1a\n")

    # Clean-frame preview without error_index
    clean_resp = client.get(f"/api/overlay/{sid}")
    assert clean_resp.status_code == 200
    assert clean_resp.headers["content-type"] == "image/png"
    assert clean_resp.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_post_run_profile_b_semseg_and_profile_c_bdd100k(client: TestClient) -> None:
    semseg_xml = _build_cvat_xml(
        [
            {
                "name": "semseg_001.jpg",
                "polygons": [
                    {
                        "label": "road",
                        "points": "0,300 1280,300 1280,720 0,720",
                        "z_order": 0,
                    }
                ],
            }
        ]
    )
    resp_b = client.post(
        "/api/run",
        data={
            "profile": "cvat_semantic_seg",
            "dataset_format": "cvat_xml",
            "use_demo": "false",
            "images_dir": str(orca_server.DEMO_DIR / "images"),
            "ins_seg_dir": "",
            "tolerance_px": "1.0",
            "min_width_px": "8.0",
            "iou_error_threshold": "0.90",
            "warn_ratio_hold_pct": "10",
        },
        files={"file": ("semseg.xml", semseg_xml, "application/xml")},
    )
    assert resp_b.status_code == 200
    data_b = resp_b.json()
    assert data_b["profile"] == "cvat_semantic_seg"
    assert data_b["dataset_format"] == "cvat_xml"
    assert data_b["images_dir_warning"] is not None
    assert not any(e["error_type"] == "image_not_found" for e in data_b["errors"])

    bdd_json = _build_bdd100k_json()
    resp_c = client.post(
        "/api/run",
        data={
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "use_demo": "false",
            "images_dir": "",
            "ins_seg_dir": "",
            "tolerance_px": "1.0",
            "min_width_px": "8.0",
            "iou_error_threshold": "0.90",
            "warn_ratio_hold_pct": "10",
        },
        files={"file": ("bdd.json", bdd_json, "application/json")},
    )
    assert resp_c.status_code == 200
    data_c = resp_c.json()
    assert data_c["profile"] == "bdd100k"
    assert data_c["dataset_format"] == "bdd100k"
    assert data_c["gate_decision"] == "RELEASE"
    assert len(data_c["frame_list"]) == 1


def test_post_reviewed_transitions_hold_to_release_and_exports_csv_json(
    client: TestClient,
) -> None:
    # Single frame with 1 tiny-bbox WARNING (width=6 < 8, > 2) -> HOLD
    warn_xml = _build_cvat_xml(
        [
            {
                "name": "warn_001.jpg",
                "boxes": [
                    {
                        "label": "car",
                        "xtl": 100.0,
                        "ytl": 100.0,
                        "xbr": 106.0,
                        "ybr": 120.0,
                        "occluded": "false",
                        "truncated": "false",
                    }
                ],
            }
        ]
    )
    run_resp = client.post(
        "/api/run",
        data={
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "use_demo": "false",
            "images_dir": "",
            "ins_seg_dir": "",
            "tolerance_px": "1.0",
            "min_width_px": "8.0",
            "iou_error_threshold": "0.90",
            "warn_ratio_hold_pct": "10",
        },
        files={"file": ("warn.xml", warn_xml, "application/xml")},
    )
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["gate_decision"] == "HOLD"
    assert len(run_data["errors"]) == 1
    err = run_data["errors"][0]
    assert err["severity"] == "WARNING"
    sid = run_data["session_id"]

    rev_resp = client.post(
        "/api/reviewed",
        json={
            "session_id": sid,
            "frame_id": err["frame_id"],
            "annotation_id": err["annotation_id"],
            "error_type": err["error_type"],
            "acknowledged": True,
            "reason": "Verified small distant vehicle",
        },
    )
    assert rev_resp.status_code == 200
    rev_data = rev_resp.json()
    assert rev_data["gate_decision"] == "RELEASE"
    assert rev_data["error_count"] == 0
    assert rev_data["unreviewed_warning_count"] == 0
    assert rev_data["unreviewed_warning_frames"] == 0
    assert rev_data["warn_ratio"] == 0.0
    wkey = f"{err['frame_id']}|{err['annotation_id']}|{err['error_type']}"
    assert wkey in rev_data["reviewed_warnings"]
    assert orca_server.REVIEWED_PATH.is_file()

    # Export CSV & JSON
    csv_resp = client.get(f"/api/export/{sid}/errors.csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert len(rows) == 1
    assert rows[0]["error_type"] == err["error_type"]

    json_resp = client.get(f"/api/export/{sid}/errors.json")
    assert json_resp.status_code == 200
    assert "application/json" in json_resp.headers["content-type"]
    exported = json_resp.json()
    assert len(exported["errors"]) == 1
    assert exported["errors"][0]["error_type"] == err["error_type"]

    # Unacknowledging the warning restores HOLD
    unack_resp = client.post(
        "/api/reviewed",
        json={
            "session_id": sid,
            "frame_id": err["frame_id"],
            "annotation_id": err["annotation_id"],
            "error_type": err["error_type"],
            "acknowledged": False,
            "reason": "",
        },
    )
    assert unack_resp.status_code == 200
    unack_data = unack_resp.json()
    assert unack_data["gate_decision"] == "HOLD"
    assert unack_data["unreviewed_warning_count"] == 1
    assert wkey not in unack_data["reviewed_warnings"]


def test_unknown_session_and_out_of_range_index_return_404(client: TestClient) -> None:
    assert client.get("/api/overlay/missing_session").status_code == 404
    assert client.get("/api/export/missing_session/errors.csv").status_code == 404
    assert client.get("/api/export/missing_session/errors.json").status_code == 404
    assert (
        client.post(
            "/api/reviewed",
            json={
                "session_id": "missing_session",
                "frame_id": "f0",
                "annotation_id": "a0",
                "error_type": "bbox_tiny",
                "acknowledged": True,
                "reason": "ok",
            },
        ).status_code
        == 404
    )

    run_resp = client.post(
        "/api/run",
        data={
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "use_demo": "true",
            "images_dir": str(orca_server.DEMO_DIR / "images"),
            "ins_seg_dir": "",
            "tolerance_px": "1.0",
            "min_width_px": "8.0",
            "iou_error_threshold": "0.90",
            "warn_ratio_hold_pct": "10",
        },
    )
    sid = run_resp.json()["session_id"]
    assert client.get(f"/api/overlay/{sid}", params={"error_index": 99999}).status_code == 404
    assert client.get(f"/api/overlay/{sid}", params={"error_index": -1}).status_code == 404
    assert client.get(f"/api/overlay/{sid}", params={"frame_id": "no_such_frame"}).status_code == 404


def test_zip_upload_extracts_xml_and_images(client: TestClient) -> None:
    xml_bytes = _build_cvat_xml([{"name": "frame_001.jpg", "boxes": []}])
    image = io.BytesIO()
    from PIL import Image

    Image.new("RGB", (1280, 720), color=(20, 30, 40)).save(image, format="JPEG")

    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("annotations.xml", xml_bytes)
        archive.writestr("images/frame_001.jpg", image.getvalue())

    response = client.post(
        "/api/run",
        data={
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "use_demo": "false",
            "images_dir": str(orca_server.DEMO_DIR / "images"),
        },
        files={"file": ("test.zip", zip_bytes.getvalue(), "application/zip")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["source_name"] == "test.zip"
    assert data["summary"]["total_frames"] == 1
    assert data["images_dir_warning"] is None
    session = orca_server._SESSION_CACHE[data["session_id"]]
    assert session.frames[0].image_path is not None
    assert Path(session.frames[0].image_path).is_file()
    restored = client.get(f"/api/session/{data['session_id']}")
    assert restored.status_code == 200
    assert restored.json()["source_name"] == "test.zip"
    overlay = client.get(f"/api/overlay/{data['session_id']}", params={"frame_id": "frame_001.jpg"})
    assert overlay.status_code == 200
    assert overlay.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_malformed_upload_returns_400(client: TestClient) -> None:
    bad_xml_resp = client.post(
        "/api/run",
        data={
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "use_demo": "false",
        },
        files={"file": ("bad.xml", b"<annotations><unclosed>", "application/xml")},
    )
    assert bad_xml_resp.status_code == 400
    assert "Invalid annotation file" in bad_xml_resp.json()["detail"]

    bad_json_resp = client.post(
        "/api/run",
        data={
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "use_demo": "false",
        },
        files={"file": ("bad.json", b"{not valid json", "application/json")},
    )
    assert bad_json_resp.status_code == 400
    assert "Invalid annotation file" in bad_json_resp.json()["detail"]


def test_path_outside_allowed_roots_returns_403(client: TestClient) -> None:
    xml_bytes = _build_cvat_xml([{"name": "frame_001.jpg", "boxes": []}])
    for bad_dir in ("C:/Windows", str(ROOT.parent), str(orca_server.DEMO_DIR / ".." / ".." / "..")):
        resp = client.post(
            "/api/run",
            data={
                "profile": "cvat_bbox_polygon_polyline",
                "dataset_format": "cvat_xml",
                "use_demo": "false",
                "images_dir": bad_dir,
            },
            files={"file": ("test.xml", xml_bytes, "application/xml")},
        )
        assert resp.status_code == 403, f"Expected 403 for {bad_dir}, got {resp.status_code}"
        assert "outside allowed data roots" in resp.json()["detail"]

    ins_resp = client.post(
        "/api/run",
        data={
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "use_demo": "false",
            "images_dir": "",
            "ins_seg_dir": "C:/Windows",
        },
        files={"file": ("bdd.json", _build_bdd100k_json(), "application/json")},
    )
    assert ins_resp.status_code == 403
    assert "outside allowed data roots" in ins_resp.json()["detail"]


def test_upload_only_mode_blocks_images_dir_with_403(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ORCA_UPLOAD_ONLY", "1")
    xml_bytes = _build_cvat_xml([{"name": "frame_001.jpg", "boxes": []}])
    resp = client.post(
        "/api/run",
        data={
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "use_demo": "false",
            "images_dir": str(ROOT / "tests" / "fixtures"),
        },
        files={"file": ("test.xml", xml_bytes, "application/xml")},
    )
    assert resp.status_code == 403
    assert "ORCA_UPLOAD_ONLY" in resp.json()["detail"]


def test_get_presets_returns_demo_a_sample_without_leaking_paths(client: TestClient) -> None:
    resp = client.get("/api/presets")
    assert resp.status_code == 200
    data = resp.json()
    assert "presets" in data
    presets = data["presets"]
    ids = [p["id"] for p in presets]
    assert "demo_a_sample" in ids
    demo_preset = next(p for p in presets if p["id"] == "demo_a_sample")
    assert demo_preset["profile"] == "cvat_bbox_polygon_polyline"
    assert demo_preset["dataset_format"] == "cvat_xml"
    assert demo_preset["has_ins_seg"] is False
    assert set(demo_preset.keys()) == {"id", "label", "profile", "dataset_format", "has_ins_seg"}
    raw_json = json.dumps(data)
    assert str(ROOT) not in raw_json
    assert str(ROOT).replace("\\", "/") not in raw_json


def test_post_run_with_preset_id_demo_a_sample(client: TestClient) -> None:
    resp = client.post(
        "/api/run",
        data={
            "preset_id": "demo_a_sample",
            "tolerance_px": "1.0",
            "min_width_px": "8.0",
            "iou_error_threshold": "0.90",
            "warn_ratio_hold_pct": "10",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["gate_decision"] == "REWORK"
    assert data["profile"] == "cvat_bbox_polygon_polyline"
    assert data["dataset_format"] == "cvat_xml"
    assert len(data["errors"]) > 0
    for err in data["errors"]:
        assert err["lane"] in {"SELF_FIX", "ASK_LEAD", "ASK_MODELING"}

    unknown_resp = client.post(
        "/api/run",
        data={"preset_id": "nonexistent_preset"},
    )
    assert unknown_resp.status_code == 404
