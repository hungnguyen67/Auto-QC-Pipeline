"""Unpack the benchmark v2 Profile A 200-image UAT during Render builds."""
from __future__ import annotations

import shutil
import tarfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "deploy_assets" / "benchmark_v2_profile_a_200.tar.gz"
DESTINATION = ROOT / "data" / "work"
DATASETS = {
    "profile a/det_200_cvat": ("annotations.xml", "GUIDELINE_PROFILE_A_200.docx"),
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

    benchmark_root = DESTINATION / "benchmark v2"
    if benchmark_root.is_dir():
        for child in benchmark_root.iterdir():
            if child.name != "profile a":
                _remove_path(child)

    profile_root = benchmark_root / "profile a"
    if profile_root.is_dir():
        for child in profile_root.iterdir():
            if child.name != "det_200_cvat":
                _remove_path(child)

    profile_a = profile_root / "det_200_cvat"
    if profile_a.is_dir():
        keep = {"annotations.xml", "GUIDELINE_PROFILE_A_200.docx", "images"}
        for child in profile_a.iterdir():
            if child.name not in keep:
                _remove_path(child)


def main() -> int:
    _cleanup_legacy_data()
    if _ready():
        print("Benchmark v2 Profile A (200 images) already prepared.")
        return 0
    if not ARCHIVE.is_file():
        raise FileNotFoundError(f"Benchmark v2 Profile A bundle missing: {ARCHIVE}")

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

    if not _ready():
        raise RuntimeError("Benchmark v2 Profile A bundle must contain its annotation, guideline, and 200 images.")
    print("Prepared benchmark v2 Profile A UAT (200 images).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
