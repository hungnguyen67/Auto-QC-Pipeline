from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile
from html import escape
from pathlib import Path

import pytest
from pypdf import PdfWriter

from app.guideline_import import GuidelineImportError, parse_guideline_document

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "docs" / "GUIDELINE_UPLOAD_SAMPLE.md"
DOCX_SAMPLE = ROOT / "docs" / "GUIDELINE_UPLOAD_SAMPLE.docx"
DOCX_FILLED_SAMPLE = ROOT / "docs" / "GUIDELINE_UPLOAD_SAMPLE_FILLED.docx"


def test_parse_markdown_guideline_sample() -> None:
    parsed = parse_guideline_document(SAMPLE.name, SAMPLE.read_bytes())

    assert parsed["id"] == "t022-drive-640x640"
    assert parsed["version"] == "1.1"
    assert parsed["qc_config"]["dataset"]["profile"] == "cvat_bbox_polygon_polyline"
    assert parsed["qc_config"]["dataset"]["expected_image_size"] == [640, 640]
    profile = parsed["qc_config"]["profiles"]["cvat_bbox_polygon_polyline"]
    assert profile["allowed_shapes_by_class"]["van"] == ["bbox"]
    assert "truncated" not in profile["required_attributes"]["by_shape"]["bbox"]
    assert parsed["qc_config"]["rules"]["bbox_duplicate"]["iou_error_threshold"] == 0.9


def test_parse_docx_guideline_with_yaml_block() -> None:
    sample_text = SAMPLE.read_text(encoding="utf-8")
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{escape(sample_text)}</w:t></w:r></w:p></w:body></w:document>"
    )
    docx = io.BytesIO()
    with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)

    parsed = parse_guideline_document("guideline.docx", docx.getvalue())

    assert parsed["id"] == "t022-drive-640x640"


def test_downloadable_docx_is_a_blank_guideline_form() -> None:
    with zipfile.ZipFile(DOCX_SAMPLE) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    text = "\n".join(
        node.text or ""
        for node in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")
    )

    assert 'id: ""' in text
    assert 'version: ""' in text
    assert 'profile: ""' in text
    assert "t022-drive-640x640" not in text
    assert "??" not in text
    with pytest.raises(GuidelineImportError, match="non-empty `id`"):
        parse_guideline_document(DOCX_SAMPLE.name, DOCX_SAMPLE.read_bytes())


def test_filled_docx_guideline_sample_is_importable() -> None:
    parsed = parse_guideline_document(DOCX_FILLED_SAMPLE.name, DOCX_FILLED_SAMPLE.read_bytes())

    assert parsed["id"] == "t022-drive-640x640"
    assert parsed["version"] == "1.1"
    assert parsed["qc_config"]["dataset"]["expected_image_size"] == [640, 640]


def test_reject_prose_only_and_unsupported_guidelines() -> None:
    with pytest.raises(GuidelineImportError, match="exactly one"):
        parse_guideline_document("guideline.md", b"No machine-readable config.")
    with pytest.raises(GuidelineImportError, match="Supported guideline files"):
        parse_guideline_document("guideline.txt", b"```yaml\nqc_config: {}\n```")


def test_reject_unreadable_pdf() -> None:
    with pytest.raises(GuidelineImportError, match="PDF is invalid"):
        parse_guideline_document("guideline.pdf", b"not a PDF")


def test_reject_scanned_or_empty_pdf_without_selectable_text() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    content = io.BytesIO()
    writer.write(content)

    with pytest.raises(GuidelineImportError, match="OCR are not supported"):
        parse_guideline_document("guideline.pdf", content.getvalue())
