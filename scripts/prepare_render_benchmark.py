"""Unpack the three 200-image benchmark v2 UAT profiles during Render builds."""
from __future__ import annotations

import shutil
import tarfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "deploy_assets" / "benchmark_v2_profiles_200.tar.gz"
DESTINATION = ROOT / "data" / "work"
DATASETS = {
    "profile a/det_200_cvat": ("annotations.xml", "GUIDELINE_PROFILE_A_200.docx"),
    "profile b/seg_200": ("annotations.xml", "GUIDELINE_SEG_200.docx"),
    "profile c/det_200": ("annotations.json", "GUIDELINE_DET_200.docx"),
}


def _ready() -> bool:
    for relative, required in DATASETS.items():
        base = DESTINATION / "benchmark v2" / relative
        if not all((base / name).is_file() for name in required):
            return False
        if sum(1 for p in (base / "images").glob("*") if p.is_file()) != 200:
            return False
    return True


def _remove_path(path: Path) -> None:
    if path.is_symlink():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _cleanup_legacy_data() -> None:
    for path in (ROOT / "private", ROOT / "data" / "raw", ROOT / "data" / "reports"):
        _remove_path(path)

    if DESTINATION.is_dir():
        for child in DESTINATION.iterdir():
            if child.name != "benchmark v2":
                _remove_path(child)


def main() -> int:
    _cleanup_legacy_data()
    if _ready():
        print("Benchmark v2 200-image profiles already prepared.")
        return 0
    if not ARCHIVE.is_file():
        raise FileNotFoundError(f"Benchmark v2 demo bundle missing: {ARCHIVE}")

    DESTINATION.mkdir(parents=True, exist_ok=True)
    destination_root = DESTINATION.resolve()
    with tarfile.open(ARCHIVE, "r:gz") as bundle:
        for member in bundle.getmembers():
            relative = PurePosixPath(member.name)
            if relative.is_absolute() or ".." in relative.parts or not relative.parts:
                raise ValueError(f"Unsafe path in benchmark bundle: {member.name}")
            target = (DESTINATION / Path(*relative.parts)).resolve()
            if not target.is_relative_to(destination_root):
                raise ValueError(f"Bundle path escapes destination: {member.name}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported entry in benchmark bundle: {member.name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            source = bundle.extractfile(member)
            if source is None:
                raise ValueError(f"Cannot read benchmark bundle entry: {member.name}")
            with source, target.open("wb") as output:
                shutil.copyfileobj(source, output)

    # Profile A and C use the same 200 image files in benchmark v2.
    image_a = DESTINATION / "benchmark v2" / "profile a" / "det_200_cvat" / "images"
    image_c = DESTINATION / "benchmark v2" / "profile c" / "det_200" / "images"
    if not image_c.exists():
        shutil.copytree(image_a, image_c)

    if not _ready():
        raise RuntimeError("Benchmark v2 bundle must contain all three annotations, guidelines, and 200 images per profile.")
    print("Prepared benchmark v2 UAT profiles A/B/C (200 images each).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
