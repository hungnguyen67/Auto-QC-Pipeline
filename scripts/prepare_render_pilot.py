"""Unpack the two internal demo pilots during Render builds."""
from __future__ import annotations

import tarfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "deploy_assets" / "pilot_31_frames.tar.gz"
DESTINATION = ROOT / "data" / "work"
REQUIRED_FILES = {
    "pilot_cvat_real/annotations.xml",
    "pilot_cvat_real/GUIDELINE_TEST1.docx",
    "pilot_segment/annotations.xml",
    "pilot_segment/GUIDELINE_PILOT_SEGMENT.docx",
}


def main() -> int:
    if all((DESTINATION / relative).is_file() for relative in REQUIRED_FILES):
        print(f"Internal demo pilots already prepared: {DESTINATION}")
        return 0
    if not ARCHIVE.is_file():
        raise FileNotFoundError(f"Render demo pilot bundle missing: {ARCHIVE}")

    DESTINATION.mkdir(parents=True, exist_ok=True)
    destination_root = DESTINATION.resolve()
    with tarfile.open(ARCHIVE, "r:gz") as bundle:
        for member in bundle.getmembers():
            relative = PurePosixPath(member.name)
            if relative.is_absolute() or ".." in relative.parts or not relative.parts:
                raise ValueError(f"Unsafe path in BDD100K bundle: {member.name}")
            target = (DESTINATION / Path(*relative.parts)).resolve()
            if not target.is_relative_to(destination_root):
                raise ValueError(f"Bundle path escapes destination: {member.name}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported entry in BDD100K bundle: {member.name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            source = bundle.extractfile(member)
            if source is None:
                raise ValueError(f"Cannot read BDD100K bundle entry: {member.name}")
            with source, target.open("wb") as output:
                output.write(source.read())

    missing = [relative for relative in REQUIRED_FILES if not (DESTINATION / relative).is_file()]
    if missing:
        raise RuntimeError(f"Demo pilot bundle is incomplete: {', '.join(sorted(missing))}")
    print(f"Prepared internal demo pilots: {DESTINATION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
