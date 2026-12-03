from __future__ import annotations

from qc_engine.parsers.base import BaseParser
from qc_engine.parsers.cvat_xml_parser import CVATXMLParser
from qc_engine.parsers.normalizer import normalize_frames

__all__ = [
    "BaseParser",
    "CVATXMLParser",
    "normalize_frames",
]
