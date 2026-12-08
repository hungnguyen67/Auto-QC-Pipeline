"""Extract machine-readable QC guidelines from uploaded documents."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import yaml
from yaml.tokens import AliasToken, AnchorToken

MAX_GUIDELINE_BYTES = 10 * 1024 * 1024
MAX_GUIDELINE_PDF_PAGES = 100
_YAML_BLOCK = re.compile(r"```(?:yaml|yml)\s*(.*?)```", re.IGNORECASE | re.DOTALL)
_WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class GuidelineImportError(ValueError):
    """Raised when an uploaded document cannot provide a supported QC config."""


def _extract_docx_text(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_GUIDELINE_BYTES:
                raise GuidelineImportError("DOCX document text is too large.")
            root = ET.fromstring(archive.read(info))
    except (KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        raise GuidelineImportError("The DOCX file is invalid or has no readable document body.") from exc

    paragraphs = []
    for paragraph in root.iter(f"{_WORD_NS}p"):
        text = "".join(node.text or "" for node in paragraph.iter(f"{_WORD_NS}t"))
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def _extract_pdf_text(content: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(content), strict=False)
    except (PdfReadError, ValueError) as exc:
        raise GuidelineImportError("The PDF is invalid or could not be read.") from exc
    if reader.is_encrypted:
        raise GuidelineImportError("Encrypted PDFs are not supported.")
    if len(reader.pages) > MAX_GUIDELINE_PDF_PAGES:
        raise GuidelineImportError(
            f"PDF exceeds the {MAX_GUIDELINE_PDF_PAGES}-page guideline limit."
        )
    try:
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except (PdfReadError, ValueError) as exc:
        raise GuidelineImportError("The PDF text could not be extracted.") from exc
    if not text.strip():
        raise GuidelineImportError("PDF has no selectable text; scanned PDFs and OCR are not supported.")
    return text


def _extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".md":
        try:
            return content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise GuidelineImportError("Markdown guideline must be UTF-8 encoded.") from exc
    if suffix == ".docx":
        return _extract_docx_text(content)
    if suffix == ".pdf":
        return _extract_pdf_text(content)
    raise GuidelineImportError("Supported guideline files are .md, .docx, and .pdf.")


def parse_guideline_document(filename: str, content: bytes) -> dict[str, Any]:
    """Extract one fenced YAML block containing metadata and a qc_config mapping."""
    if not filename:
        raise GuidelineImportError("Guideline filename is required.")
    if len(content) > MAX_GUIDELINE_BYTES:
        raise GuidelineImportError("Guideline file exceeds the 10 MB upload limit.")

    text = _extract_text(filename, content)
    blocks = _YAML_BLOCK.findall(text)
    parsed_blocks: list[dict[str, Any]] = []
    for block in blocks:
        try:
            if any(isinstance(token, (AliasToken, AnchorToken)) for token in yaml.scan(block)):
                raise GuidelineImportError("YAML anchors and aliases are not supported in QC guidelines.")
            parsed = yaml.safe_load(block)
        except (yaml.YAMLError, RecursionError) as exc:
            raise GuidelineImportError(f"Invalid YAML guideline block: {exc}") from exc
        if isinstance(parsed, dict) and "qc_config" in parsed:
            parsed_blocks.append(parsed)

    if len(parsed_blocks) != 1:
        raise GuidelineImportError(
            "Guideline must contain exactly one ```yaml``` block with `guideline` and `qc_config`."
        )

    payload = parsed_blocks[0]
    metadata = payload.get("guideline")
    qc_config = payload.get("qc_config")
    if not isinstance(metadata, dict):
        raise GuidelineImportError("YAML block must contain a `guideline` mapping.")
    if not isinstance(qc_config, dict):
        raise GuidelineImportError("YAML block must contain a `qc_config` mapping.")

    guideline_id = metadata.get("id")
    guideline_version = metadata.get("version")
    if not isinstance(guideline_id, str) or not guideline_id.strip():
        raise GuidelineImportError("Guideline metadata must include a non-empty `id`.")
    if not isinstance(guideline_version, str) or not guideline_version.strip():
        raise GuidelineImportError("Guideline metadata must include a non-empty `version`.")

    return {
        "id": guideline_id.strip(),
        "version": guideline_version.strip(),
        "approval_status": str(metadata.get("approval_status", "unverified")),
        "qc_config": qc_config,
    }
