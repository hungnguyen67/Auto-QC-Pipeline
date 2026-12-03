"""Create a small, realistic 1280x720 CVAT XML 1.1 demo dataset for the T022 Auto-QC Web UI."""
from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET

import cv2
import numpy as np


def _make_street_image(width: int = 1280, height: int = 720, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.zeros((height, width, 3), dtype=np.uint8)
    # Sky
    img[:340, :] = (210, 180, 140)
    # Horizon buildings / trees
    img[220:340, :] = (110, 125, 115)
    # Road
    img[340:, :] = (70, 72, 76)
    # Lane markings
    for x in range(100, width, 240):
        cv2.rectangle(img, (x, 510), (x + 110, 522), (225, 225, 225), -1)
    # Sidewalk / curb
    cv2.rectangle(img, (0, 340), (width, 365), (140, 140, 150), -1)
    # Subtle texture
    noise = rng.integers(-6, 7, size=img.shape, dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img


def build_demo_dataset(out_dir: Path) -> Path:
    img_dir = out_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    # 1. G01_B001.jpg - Car normal + Car out-of-bounds right (+22 px)
    im1 = _make_street_image(seed=1)
    cv2.rectangle(im1, (540, 390), (740, 510), (45, 95, 185), -1)
    cv2.rectangle(im1, (1120, 410), (1280, 560), (50, 150, 90), -1)
    cv2.imwrite(str(img_dir / "G01_B001.jpg"), im1)

    # 2. G01_B004.jpg - Drivable area bowtie self-intersection at (412, 288) -> scaled into road
    im2 = _make_street_image(seed=2)
    cv2.rectangle(im2, (200, 380), (620, 620), (80, 82, 86), -1)
    cv2.imwrite(str(img_dir / "G01_B004.jpg"), im2)

    # 3. G01_B007.jpg - Pedestrian mislabeled as 'person'
    im3 = _make_street_image(seed=3)
    cv2.rectangle(im3, (610, 360), (665, 505), (40, 60, 200), -1)
    cv2.imwrite(str(img_dir / "G01_B007.jpg"), im3)

    # 4. G01_B009.jpg - Truck touching left edge with truncated=false + valid small traffic light
    im4 = _make_street_image(seed=4)
    cv2.rectangle(im4, (0, 355), (210, 575), (60, 120, 175), -1)
    cv2.rectangle(im4, (900, 210), (912, 232), (30, 180, 240), -1)
    cv2.imwrite(str(img_dir / "G01_B009.jpg"), im4)

    # Build CVAT for Images 1.1 XML
    root = ET.Element("annotations")
    ET.SubElement(root, "version").text = "1.1"

    def add_image(img_id: str, name: str) -> ET.Element:
        return ET.SubElement(
            root, "image", {"id": img_id, "name": name, "width": "1280", "height": "720"}
        )

    def add_box(parent: ET.Element, label: str, xtl: float, ytl: float, xbr: float, ybr: float, occ: str, trunc: str) -> None:
        box = ET.SubElement(
            parent,
            "box",
            {
                "label": label,
                "occluded": "0",
                "source": "manual",
                "xtl": f"{xtl:.2f}",
                "ytl": f"{ytl:.2f}",
                "xbr": f"{xbr:.2f}",
                "ybr": f"{ybr:.2f}",
                "z_order": "0",
            },
        )
        ET.SubElement(box, "attribute", {"name": "occluded"}).text = occ
        ET.SubElement(box, "attribute", {"name": "truncated"}).text = trunc

    # Image 1
    el1 = add_image("0", "G01_B001.jpg")
    add_box(el1, "car", 540, 390, 740, 510, "false", "false")
    add_box(el1, "car", 1120, 410, 1302, 560, "false", "true")  # +22 px out of bounds

    # Image 2
    el2 = add_image("1", "G01_B004.jpg")
    ET.SubElement(
        el2,
        "polygon",
        {
            "label": "area/direct",
            "occluded": "0",
            "source": "manual",
            "points": "260.0,390.0;564.0,590.0;564.0,390.0;260.0,590.0",  # Bowtie self-intersection at (412, 490)
            "z_order": "0",
        },
    )

    # Image 3
    el3 = add_image("2", "G01_B007.jpg")
    add_box(el3, "person", 610, 360, 665, 505, "false", "false")  # Invalid class (should be pedestrian)

    # Image 4
    el4 = add_image("3", "G01_B009.jpg")
    add_box(el4, "truck", 1.0, 355, 210, 575, "false", "false")  # Touching left edge but truncated=false
    add_box(el4, "traffic light", 900, 210, 912, 232, "false", "false")  # Valid small traffic light (12x22 px)

    xml_path = out_dir / "annotations.xml"
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(xml_path, encoding="utf-8", xml_declaration=True)
    return xml_path


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "demo_sample"
    xml_out = build_demo_dataset(target)
    print(f"Created demo dataset at: {xml_out}")
