from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from qc_engine.models import FrameRecord


class BaseParser(ABC):
    """Abstract base class for annotation format parsers."""

    @abstractmethod
    def parse(
        self,
        annotation_path: Path,
        images_dir: Optional[Path] = None,
    ) -> list[FrameRecord]:
        """Parse an annotation file into normalized FrameRecord instances."""
        raise NotImplementedError
