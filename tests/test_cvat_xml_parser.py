from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

from qc_engine.config import QCConfig
from qc_engine.models import FrameRecord
from qc_engine.parsers import BaseParser, CVATXMLParser, normalize_frames


def _make_config(class_alias_map: dict[str, str] | None = None) -> QCConfig:
    return QCConfig(
        raw={},
        config_sha256="0" * 64,
        dataset={"profile": "A"},
        gate={},
        class_alias_map=class_alias_map or {},
        profiles={"A": {}},
        rules={},
    )


def _write_xml(tmp_path: Path, xml_body: str) -> Path:
    xml_path = tmp_path / "annotations.xml"
    xml_path.write_text(xml_body, encoding="utf-8")
    return xml_path


def test_cvat_xml_parser_inherits_base_parser() -> None:
    parser = CVATXMLParser()
    assert isinstance(parser, BaseParser)


def test_parse_box_polygon_polyline_and_attributes(tmp_path: Path) -> None:
    xml = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <image id="0" name="seq01/frame_0001.jpg" width="1920" height="1080">
    <box label="Car" occluded="1" xtl="10.5" ytl="20.0" xbr="110.5" ybr="120.0" z_order="2" group_id="7" track_id="42">
      <attribute name="Truncation">0.25</attribute>
      <attribute name="Parked">True</attribute>
    </box>
    <box label="Pedestrian" occluded="0" xtl="200" ytl="300" xbr="250" ybr="420" z_order="1">
      <attribute name="occluded">true</attribute>
    </box>
    <polygon label="Road" points="0,500;100,500;100,1080;0,1080" z_order="0" group_id="3">
      <attribute name="Surface">asphalt</attribute>
    </polygon>
    <polyline label="LaneLine" points="10,20;30,40;50,60" z_order="4" group_id="9">
      <attribute name="Dashed">false</attribute>
    </polyline>
  </image>
</annotations>
"""
    xml_path = _write_xml(tmp_path, xml)
    frames = CVATXMLParser().parse(xml_path)

    assert len(frames) == 1
    frame = frames[0]
    assert isinstance(frame, FrameRecord)
    assert frame.frame_id == "seq01/frame_0001.jpg"
    assert frame.width == 1920
    assert frame.height == 1080
    assert len(frame.annotations) == 4

    box0 = frame.annotations[0]
    assert box0.annotation_id == "seq01/frame_0001.jpg::shape_0"
    assert box0.class_name == "Car"
    assert box0.shape_type == "bbox"
    assert box0.bbox is not None
    assert (box0.bbox.x_min, box0.bbox.y_min, box0.bbox.x_max, box0.bbox.y_max) == (10.5, 20.0, 110.5, 120.0)
    assert box0.z_order == 2
    assert box0.group_id == "7"
    assert box0.track_id == "42"
    assert box0.attributes["occluded"] is True
    assert box0.attributes["Truncation"] == "0.25"
    assert box0.attributes["Parked"] == "True"

    # Child <attribute name="occluded"> takes precedence over XML occluded="0"
    box1 = frame.annotations[1]
    assert box1.annotation_id == "seq01/frame_0001.jpg::shape_1"
    assert box1.attributes["occluded"] == "true"

    poly = frame.annotations[2]
    assert poly.annotation_id == "seq01/frame_0001.jpg::shape_2"
    assert poly.shape_type == "polygon"
    assert len(poly.polygons) == 1
    assert poly.polygons[0].closed is True
    assert poly.polygons[0].exterior == [(0.0, 500.0), (100.0, 500.0), (100.0, 1080.0), (0.0, 1080.0)]
    assert poly.z_order == 0
    assert poly.group_id == "3"
    assert poly.attributes["Surface"] == "asphalt"

    line = frame.annotations[3]
    assert line.annotation_id == "seq01/frame_0001.jpg::shape_3"
    assert line.shape_type == "polyline"
    assert len(line.polygons) == 1
    assert line.polygons[0].closed is False
    assert line.polygons[0].exterior == [(10.0, 20.0), (30.0, 40.0), (50.0, 60.0)]
    assert line.z_order == 4
    assert line.group_id == "9"


def test_parse_cropped_mask_rle_with_offset(tmp_path: Path) -> None:
    # 3x2 mask (width=3, height=2):
    # Row 0: [0, 1, 1]
    # Row 1: [1, 0, 0]
    # RLE starting with 0-run: 1 zero, 3 ones, 2 zeros -> "1, 3, 2"
    xml = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <image id="0" name="mask_frame.png" width="100" height="80">
    <mask label="Vehicle" rle="1, 3, 2" left="15" top="25" width="3" height="2" z_order="5" group_id="2">
      <attribute name="Type">sedan</attribute>
    </mask>
  </image>
</annotations>
"""
    xml_path = _write_xml(tmp_path, xml)
    frames = CVATXMLParser().parse(xml_path)

    assert len(frames) == 1
    ann = frames[0].annotations[0]
    assert ann.annotation_id == "mask_frame.png::shape_0"
    assert ann.shape_type == "mask"
    assert ann.mask is not None
    assert ann.mask.origin_xy == (15, 25)
    assert ann.mask.full_size_wh == (100, 80)
    expected = np.array([[0, 1, 1], [1, 0, 0]], dtype=np.uint8)
    assert ann.mask.mask is not None
    assert ann.mask.mask.shape == (2, 3)
    np.testing.assert_array_equal(ann.mask.mask, expected)
    assert ann.z_order == 5
    assert ann.group_id == "2"
    assert ann.attributes["Type"] == "sedan"


def test_coordinate_fault_tolerance_nan_inf_non_numeric(tmp_path: Path) -> None:
    xml = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <image id="0" name="bad_coords.jpg" width="640" height="480">
    <box label="Car" xtl="NaN" ytl="inf" xbr="abc" ybr="50.0" />
    <polygon label="Road" points="10,20;bad,inf;30,40" />
  </image>
</annotations>
"""
    xml_path = _write_xml(tmp_path, xml)
    frames = CVATXMLParser().parse(xml_path)

    assert len(frames) == 1
    box = frames[0].annotations[0]
    assert box.bbox is not None
    assert math.isnan(box.bbox.x_min)
    assert math.isnan(box.bbox.y_min)
    assert math.isnan(box.bbox.x_max)
    assert box.bbox.y_max == 50.0

    poly = frames[0].annotations[1]
    pts = poly.polygons[0].exterior
    assert pts[0] == (10.0, 20.0)
    assert math.isnan(pts[1][0]) and math.isnan(pts[1][1])
    assert pts[2] == (30.0, 40.0)


def test_image_inspection_valid_missing_and_corrupt(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    sub_dir = images_dir / "cam0"
    sub_dir.mkdir(parents=True)

    # Valid image with uppercase extension and basename fallback
    valid_sub = sub_dir / "frame1.JPG"
    Image.new("RGB", (320, 240)).save(valid_sub, format="JPEG")

    valid_base = images_dir / "frame2.png"
    Image.new("RGB", (800, 600)).save(valid_base, format="PNG")

    # Corrupt image
    corrupt_img = images_dir / "corrupt.jpg"
    corrupt_img.write_bytes(b"not-a-valid-image")

    xml = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <image id="0" name="cam0/frame1.jpg" width="320" height="240" />
  <image id="1" name="nested/frame2.jpg" width="800" height="600" />
  <image id="2" name="missing.jpg" width="640" height="480" />
  <image id="3" name="corrupt.jpg" width="640" height="480" />
</annotations>
"""
    xml_path = _write_xml(tmp_path, xml)
    frames = CVATXMLParser().parse(xml_path, images_dir=images_dir)

    assert len(frames) == 4

    # 0: relative subpath + case-insensitive extension
    assert frames[0].actual_size_wh == (320, 240)
    assert frames[0].image_path == str(valid_sub)
    assert frames[0].image_load_error is None

    # 1: basename fallback + extension match (.png for .jpg)
    assert frames[1].actual_size_wh == (800, 600)
    assert frames[1].image_path == str(valid_base)
    assert frames[1].image_load_error is None

    # 2: missing image
    assert frames[2].actual_size_wh is None
    assert frames[2].image_path is None
    assert frames[2].image_load_error is not None

    # 3: corrupt image
    assert frames[3].actual_size_wh is None
    assert frames[3].image_path == str(corrupt_img)
    assert frames[3].image_load_error is not None


def test_normalize_frames_lowercases_keys_coerces_bools_and_maps_aliases(tmp_path: Path) -> None:
    xml = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <image id="0" name="f1.jpg" width="100" height="100">
    <box label="automobile" occluded="0" xtl="1" ytl="2" xbr="10" ybr="20">
      <attribute name="Parked">TRUE</attribute>
      <attribute name="Moving">False</attribute>
      <attribute name="Color">Red</attribute>
    </box>
  </image>
</annotations>
"""
    xml_path = _write_xml(tmp_path, xml)
    frames = CVATXMLParser().parse(xml_path)
    frames[0].frame_attributes["Night_Scene"] = "true"

    config = _make_config(class_alias_map={"automobile": "Car"})
    normalized = normalize_frames(frames, config)

    assert len(normalized) == 1
    assert normalized[0].frame_attributes == {"night_scene": True}

    ann = normalized[0].annotations[0]
    assert ann.class_name == "automobile"
    assert ann.canonical_class_name == "Car"
    assert ann.attributes == {
        "occluded": False,
        "parked": True,
        "moving": False,
        "color": "Red",
    }


def test_mixed_case_occluded_attribute_takes_precedence_and_empty_track_id_is_none(
    tmp_path: Path,
) -> None:
    xml = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <image id="0" name="f_occ.jpg" width="100" height="100">
    <box label="car" occluded="0" track_id="" xtl="1" ytl="2" xbr="10" ybr="20">
      <attribute name="Occluded">true</attribute>
    </box>
  </image>
</annotations>
"""
    xml_path = _write_xml(tmp_path, xml)
    frames = CVATXMLParser().parse(xml_path)
    ann = frames[0].annotations[0]
    assert ann.track_id is None
    assert "occluded" not in ann.attributes
    assert ann.attributes["Occluded"] == "true"

    normalized = normalize_frames(frames, _make_config())
    assert normalized[0].annotations[0].attributes["occluded"] is True


def test_parse_meta_label_colors_for_semantic_seg(tmp_path: Path) -> None:
    xml_with_meta = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <meta>
    <task>
      <labels>
        <label>
          <name>road</name>
          <color>#804080</color>
        </label>
        <label>
          <name>sky</name>
        </label>
      </labels>
    </task>
  </meta>
  <image id="0" name="seg_0001.png" width="100" height="80">
    <polygon label="road" points="0,40;100,40;100,80;0,80" />
    <mask label="road" rle="1, 3, 2" left="0" top="0" width="3" height="2" />
    <polygon label="sky" points="0,0;100,0;100,40;0,40" />
    <polygon label="sky" color="#708298" points="0,0;50,0;50,20;0,20" />
  </image>
</annotations>
"""
    frames = CVATXMLParser().parse(_write_xml(tmp_path, xml_with_meta))
    assert len(frames) == 1
    anns = frames[0].annotations
    assert anns[0].color_hex == "#804080"
    assert anns[1].color_hex == "#804080"
    assert anns[2].color_hex is None
    assert anns[3].color_hex == "#708298"

    xml_without_color = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <meta>
    <task>
      <labels>
        <label>
          <name>road</name>
          <color>   </color>
        </label>
      </labels>
    </task>
  </meta>
  <image id="0" name="seg_0002.png" width="100" height="80">
    <polygon label="road" points="0,40;100,40;100,80;0,80" />
  </image>
</annotations>
"""
    frames_no_color = CVATXMLParser().parse(_write_xml(tmp_path, xml_without_color))
    assert frames_no_color[0].annotations[0].color_hex is None
