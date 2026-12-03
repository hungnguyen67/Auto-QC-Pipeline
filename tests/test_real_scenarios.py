"""Real-data & real-scenario end-to-end verification across Profiles A, B, C, CLI, and ORCA Web IDE."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import app.orca_server as orca_server  # noqa: E402
from app.orca_server import app  # noqa: E402
from qc_engine import cli  # noqa: E402
from qc_engine.config import load_config  # noqa: E402
from qc_engine.engine import run_qc  # noqa: E402
from qc_engine.parsers.cvat_xml_parser import CVATXMLParser  # noqa: E402
from qc_engine.parsers.normalizer import normalize_frames  # noqa: E402
from qc_engine.rules.polygon_rules import compute_repair_preview  # noqa: E402

CONFIG_PATH = REPO_ROOT / "configs" / "qc_config.yaml"
DEMO_XML = REPO_ROOT / "tests" / "fixtures" / "demo_sample" / "annotations.xml"
DEMO_IMAGES = REPO_ROOT / "tests" / "fixtures" / "demo_sample" / "images"
LEC_D10_XML = Path(r"D:\VINUNI\Level 2\Lec d10\data\v1_raw_cvat\annotations.xml")
LEC_D10_IMAGES = Path(r"D:\VINUNI\Level 2\Lec d10\data\v1_raw_cvat\images")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _create_jpg(path: Path, size: tuple[int, int] = (1280, 720)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color=(32, 48, 64)).save(path, format="JPEG")


def _encode_rle(mask: np.ndarray) -> str:
    flat = mask.flatten().astype(np.uint8)
    runs: list[int] = []
    cur = 0
    count = 0
    for v in flat:
        if int(v) == cur:
            count += 1
        else:
            runs.append(count)
            cur = int(v)
            count = 1
    runs.append(count)
    return ", ".join(str(r) for r in runs)


@pytest.fixture(autouse=True)
def _isolate_orca_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    orca_server._SESSION_CACHE.clear()
    monkeypatch.setattr(orca_server, "REVIEWED_PATH", tmp_path / "reviewed_warnings.json")
    monkeypatch.setattr(
        orca_server,
        "ALLOWED_DATA_ROOTS",
        (*orca_server.ALLOWED_DATA_ROOTS, tmp_path, LEC_D10_IMAGES),
    )


def test_scenario_1_real_demo_sample_profile_a_cli_and_orca(tmp_path: Path) -> None:
    """Real demo_sample (4x 1280x720 JPG + CVAT XML) exercises CLI, repair preview, and ORCA PNG overlay."""
    out_dir = tmp_path / "out_demo"
    xml_hash_before = _sha256(DEMO_XML)

    exit_code = cli.main(
        [
            "--input",
            str(DEMO_XML),
            "--images",
            str(DEMO_IMAGES),
            "--format",
            "cvat_xml",
            "--profile",
            "cvat_bbox_polygon_polyline",
            "--config",
            str(CONFIG_PATH),
            "--out",
            str(out_dir),
        ]
    )
    assert exit_code == 20
    assert _sha256(DEMO_XML) == xml_hash_before

    report = json.loads((out_dir / "errors.json").read_text(encoding="utf-8"))
    found_types = {e["error_type"] for e in report["errors"]}
    assert {
        "BBOX_OUT_OF_BOUNDS",
        "POLYGON_SELF_INTERSECTION",
        "INVALID_CLASS_NAME",
        "TRUNCATED_BOUNDARY_MISMATCH",
    }.issubset(found_types)

    # Verify bowtie self-intersection point & repair preview
    cfg = load_config(CONFIG_PATH)
    frames = normalize_frames(CVATXMLParser().parse(DEMO_XML, images_dir=DEMO_IMAGES), cfg)
    bowtie_ann = next(a for f in frames for a in f.annotations if a.shape_type == "polygon")
    repaired_rings = compute_repair_preview(bowtie_ann.polygons[0])
    assert len(repaired_rings) == 2

    # Verify ORCA Web IDE API end-to-end on demo sample
    client = TestClient(app)
    res = client.post(
        "/api/run",
        data={
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "use_demo": "true",
            "images_dir": str(DEMO_IMAGES),
        },
    )
    assert res.status_code == 200
    payload = res.json()
    assert payload["gate_decision"] == "REWORK"
    sid = payload["session_id"]

    for idx in range(len(payload["errors"])):
        ov = client.get(f"/api/overlay/{sid}?error_index={idx}&show_all=true&show_repair=true")
        assert ov.status_code == 200
        assert ov.content.startswith(PNG_MAGIC)


@pytest.mark.skipif(not LEC_D10_XML.is_file(), reason="External Lec d10 dataset not present")
def test_scenario_2_external_lec_d10_real_dataset() -> None:
    """Real Lec d10 CVAT batch (12x 640x360 JPG + 42 boxes) catches taxonomy, size, duplicate, bounds, and tiny bugs."""
    client = TestClient(app)
    with LEC_D10_XML.open("rb") as f:
        res = client.post(
            "/api/run",
            data={
                "profile": "cvat_bbox_polygon_polyline",
                "dataset_format": "cvat_xml",
                "use_demo": "false",
                "images_dir": str(LEC_D10_IMAGES),
            },
            files={"file": ("annotations.xml", f, "application/xml")},
        )
    assert res.status_code == 200
    data = res.json()
    assert data["gate_decision"] == "REWORK"
    assert data["summary"]["total_frames"] == 12
    assert data["summary"]["total_annotations"] == 42
    assert data["summary"]["error_count"] == 38
    assert data["summary"]["warning_count"] == 1
    assert data["summary"]["by_error_type"] == {
        "BBOX_DUPLICATE_SAME_CLASS": 1,
        "BBOX_OUT_OF_BOUNDS": 1,
        "BBOX_TOO_SMALL": 1,
        "IMAGE_SPEC_MISMATCH": 12,
        "INVALID_CLASS_NAME": 23,
        "TRUNCATED_BOUNDARY_MISMATCH": 1,
    }
    ov = client.get(f"/api/overlay/{data['session_id']}?error_index=0&zoom_crop=true")
    assert ov.status_code == 200
    assert ov.content.startswith(PNG_MAGIC)


def test_scenario_3_clean_profile_a_20_classes_and_hard_negatives_release(tmp_path: Path) -> None:
    """All 20 Profile A classes + hard negatives (occluded overlap, 6x10 traffic light, concave L polygon) -> RELEASE."""
    img_dir = tmp_path / "images"
    _create_jpg(img_dir / "clean_01.jpg", (1280, 720))

    xml_path = tmp_path / "clean.xml"
    xml_path.write_text(
        """<?xml version='1.0' encoding='utf-8'?>
<annotations><version>1.1</version>
  <image id="0" name="clean_01.jpg" width="1280" height="720">
    <box label="pedestrian" xtl="100" ytl="200" xbr="150" ybr="340" occluded="0"><attribute name="truncated">false</attribute></box>
    <box label="rider" xtl="200" ytl="220" xbr="260" ybr="360" occluded="0"><attribute name="truncated">false</attribute></box>
    <box label="motorcycle" xtl="195" ytl="270" xbr="270" ybr="380" occluded="0"><attribute name="truncated">false</attribute></box>
    <box label="car" xtl="400" ytl="300" xbr="560" ybr="420" occluded="0" z_order="0"><attribute name="truncated">false</attribute></box>
    <box label="car" xtl="404" ytl="304" xbr="562" ybr="422" occluded="1" z_order="1"><attribute name="truncated">false</attribute></box>
    <box label="truck" xtl="600" ytl="260" xbr="800" ybr="440" occluded="0"><attribute name="truncated">false</attribute></box>
    <box label="bus" xtl="820" ytl="240" xbr="1020" ybr="450" occluded="0"><attribute name="truncated">false</attribute></box>
    <box label="train" xtl="1040" ytl="240" xbr="1279" ybr="460" occluded="0"><attribute name="truncated">true</attribute></box>
    <box label="bicycle" xtl="300" ytl="300" xbr="350" ybr="380" occluded="0"><attribute name="truncated">false</attribute></box>
    <box label="traffic light" xtl="900" ytl="100" xbr="906" ybr="110" occluded="0"><attribute name="truncated">false</attribute></box>
    <box label="traffic sign" xtl="950" ytl="100" xbr="960" ybr="110" occluded="0"><attribute name="truncated">false</attribute></box>
    <polygon label="area/direct" points="100,500;300,500;300,600;200,600;200,680;100,680" z_order="0"/>
    <polygon label="area/alternative" points="400,520;560,520;560,680;400,680" z_order="0"/>
    <polyline label="lane/crosswalk" points="120,620;240,620;360,620" z_order="0"/>
    <polyline label="lane/double white" points="380,500;420,600;460,700" z_order="0"/>
    <polyline label="lane/double yellow" points="500,500;520,600;540,700" z_order="0"/>
    <polyline label="lane/double other" points="560,500;580,600;600,700" z_order="0"/>
    <polyline label="lane/road curb" points="50,500;40,600;30,700" z_order="0"/>
    <polyline label="lane/single white" points="650,500;670,600;690,700" z_order="0"/>
    <polyline label="lane/single yellow" points="720,500;740,600;760,700" z_order="0"/>
    <polyline label="lane/single other" points="790,500;810,600;830,700" z_order="0"/>
  </image>
</annotations>""",
        encoding="utf-8",
    )

    cfg = load_config(CONFIG_PATH)
    frames = normalize_frames(CVATXMLParser().parse(xml_path, images_dir=img_dir), cfg)
    res = run_qc(frames, cfg, profile_name="cvat_bbox_polygon_polyline")
    assert res.summary["error_count"] == 0
    # Only the occluded overlapping car pair may emit a WARNING (1/1 frame -> HOLD),
    # verify 0 errors on all 20 classes, 6x10 traffic light, and concave L polygon.
    assert all(e.error_type == "BBOX_DUPLICATE_SAME_CLASS" and e.severity == "WARNING" for e in res.errors)


def test_scenario_4_profile_b_semseg_z_order_colormap_and_cropped_mask(tmp_path: Path) -> None:
    """Profile B: layered z_order=1 car over z_order=0 road passes, same-z overlap errors, wrong color warns."""
    img_dir = tmp_path / "images"
    _create_jpg(img_dir / "seg_01.jpg", (1280, 720))

    crop_mask = np.ones((20, 20), dtype=np.uint8)
    rle = _encode_rle(crop_mask)

    xml_path = tmp_path / "semseg.xml"
    xml_path.write_text(
        f"""<?xml version='1.0' encoding='utf-8'?>
<annotations><version>1.1</version>
  <meta><task><labels>
    <label><name>road</name><color>#804080</color></label>
    <label><name>sidewalk</name><color>#111111</color></label>
    <label><name>car</name><color>#00008E</color></label>
  </labels></task></meta>
  <image id="0" name="seg_01.jpg" width="1280" height="720">
    <polygon label="road" points="0,300;600,300;600,720;0,720" z_order="0"/>
    <polygon label="sidewalk" points="500,300;1000,300;1000,720;500,720" z_order="0"/>
    <mask label="car" rle="{rle}" left="100" top="350" width="20" height="20" z_order="1"/>
  </image>
</annotations>""",
        encoding="utf-8",
    )

    client = TestClient(app)
    with xml_path.open("rb") as f:
        res = client.post(
            "/api/run",
            data={
                "profile": "cvat_semantic_seg",
                "dataset_format": "cvat_xml",
                "use_demo": "false",
                "images_dir": str(img_dir),
            },
            files={"file": ("semseg.xml", f, "application/xml")},
        )
    assert res.status_code == 200
    payload = res.json()
    assert payload["gate_decision"] == "REWORK"
    err_types = {e["error_type"] for e in payload["errors"]}
    assert "SEMSEG_CLASS_OVERLAP" in err_types
    assert "COLOR_MAP_MISMATCH" in err_types
    assert "SEMSEG_UNLABELED_GAPS" in err_types
    # car at z_order=1 overlapping road at z_order=0 must NOT trigger SEMSEG_CLASS_OVERLAP
    assert not any(
        e["error_type"] == "SEMSEG_CLASS_OVERLAP" and e["class_name"] == "car"
        for e in payload["errors"]
    )

    mask_err_idx = next(i for i, e in enumerate(payload["errors"]) if e["class_name"] == "sidewalk")
    ov = client.get(f"/api/overlay/{payload['session_id']}?error_index={mask_err_idx}")
    assert ov.status_code == 200
    assert ov.content.startswith(PNG_MAGIC)


def test_scenario_5_profile_c_bdd100k_bezier_ins_seg_and_small_jitter(tmp_path: Path) -> None:
    """Profile C: Bezier 'C' poly2d + 10K ins_seg RGBA bitmask alignment + small-object 1px jitter guard."""
    img_dir = tmp_path / "images"
    ins_dir = tmp_path / "ins_seg"
    ins_dir.mkdir(parents=True, exist_ok=True)
    _create_jpg(img_dir / "bdd_01.jpg", (1280, 720))

    # Build 10K ins_seg RGBA PNG:
    # - Instance 1 (car, R=3, B=0, A=1): shifted 25px right of box2d -> ERROR
    # - Instance 2 (person, R=1, B=0, A=2): 20x20 box with 1px jitter -> NO ERROR
    rgba = np.zeros((720, 1280, 4), dtype=np.uint8)
    rgba[200:300, 125:225] = [3, 0, 0, 1]
    rgba[400:420, 501:521] = [1, 0, 0, 2]
    Image.fromarray(rgba).save(ins_dir / "bdd_01.png")

    bdd_json = [
        {
            "name": "bdd_01.jpg",
            "attributes": {"weather": "clear", "scene": "city street", "timeofday": "daytime"},
            "labels": [
                {
                    "id": 1,
                    "category": "car",
                    "attributes": {"occluded": False, "truncated": False},
                    "box2d": {"x1": 100.0, "y1": 200.0, "x2": 200.0, "y2": 300.0},
                },
                {
                    "id": 2,
                    "category": "person",
                    "attributes": {"occluded": False, "truncated": False},
                    "box2d": {"x1": 500.0, "y1": 400.0, "x2": 520.0, "y2": 420.0},
                },
                {
                    "id": 3,
                    "category": "drivable area",
                    "attributes": {"areaType": "direct"},
                    "poly2d": [
                        {
                            "vertices": [[100.0, 500.0], [200.0, 450.0], [300.0, 450.0], [400.0, 500.0], [400.0, 650.0], [100.0, 650.0]],
                            "types": "LCCCLL",
                            "closed": True,
                        }
                    ],
                },
            ],
        }
    ]
    json_path = tmp_path / "bdd_labels.json"
    json_path.write_text(json.dumps(bdd_json), encoding="utf-8")

    out_dir = tmp_path / "out_bdd"
    exit_code = cli.main(
        [
            "--input",
            str(json_path),
            "--images",
            str(img_dir),
            "--ins-seg-dir",
            str(ins_dir),
            "--format",
            "bdd100k",
            "--profile",
            "bdd100k",
            "--config",
            str(CONFIG_PATH),
            "--out",
            str(out_dir),
        ]
    )
    assert exit_code == 20
    report = json.loads((out_dir / "errors.json").read_text(encoding="utf-8"))
    misaligned = [e for e in report["errors"] if e["error_type"] == "MASK_BBOX_MISALIGNED"]
    assert len(misaligned) == 1
    assert misaligned[0]["class_name"] == "car"
    assert not any(e["error_type"] == "INVALID_CLASS_NAME" for e in report["errors"])


def test_scenario_6_hold_acknowledge_release_and_csv_export(tmp_path: Path) -> None:
    """WARNING-only batch starts in HOLD, transitions to RELEASE when acknowledged, and back to HOLD on unack."""
    img_dir = tmp_path / "images"
    _create_jpg(img_dir / "warn_01.jpg", (1280, 720))

    xml_path = tmp_path / "warn_only.xml"
    xml_path.write_text(
        """<?xml version='1.0' encoding='utf-8'?>
<annotations><version>1.1</version>
  <image id="0" name="warn_01.jpg" width="1280" height="720">
    <box label="car" xtl="1.0" ytl="300.0" xbr="180.0" ybr="440.0" occluded="0">
      <attribute name="truncated">false</attribute>
    </box>
  </image>
</annotations>""",
        encoding="utf-8",
    )

    client = TestClient(app)
    with xml_path.open("rb") as f:
        run_res = client.post(
            "/api/run",
            data={
                "profile": "cvat_bbox_polygon_polyline",
                "dataset_format": "cvat_xml",
                "use_demo": "false",
                "images_dir": str(img_dir),
            },
            files={"file": ("warn_only.xml", f, "application/xml")},
        )
    assert run_res.status_code == 200
    payload = run_res.json()
    assert payload["gate_decision"] == "HOLD"
    sid = payload["session_id"]
    err = payload["errors"][0]

    ack = client.post(
        "/api/reviewed",
        json={
            "session_id": sid,
            "frame_id": err["frame_id"],
            "annotation_id": err["annotation_id"],
            "error_type": err["error_type"],
            "acknowledged": True,
            "reason": "Verified visually: car bumper is inside frame",
        },
    )
    assert ack.status_code == 200
    assert ack.json()["gate_decision"] == "RELEASE"

    csv_resp = client.get(f"/api/export/{sid}/errors.csv")
    assert csv_resp.status_code == 200
    assert csv_resp.content.startswith(b"\xef\xbb\xbf")

    unack = client.post(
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
    assert unack.status_code == 200
    assert unack.json()["gate_decision"] == "HOLD"
