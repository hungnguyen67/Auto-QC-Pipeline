"""Unpack the bundled BDD100K pilot into the preset directory during Render builds."""
from __future__ import annotations

import tarfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "deploy_assets" / "bdd100k_pilot_300.tar.gz"
DESTINATION = ROOT / "private" / "mentor_test"
PILOT_DIR = DESTINATION / "08_bdd100k_pilot_300"


def main() -> int:
    if (PILOT_DIR / "annotations.json").is_file():
        print(f"BDD100K pilot already prepared: {PILOT_DIR}")
        return 0
    if not ARCHIVE.is_file():
        raise FileNotFoundError(f"Render BDD100K pilot bundle missing: {ARCHIVE}")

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

    if not (PILOT_DIR / "annotations.json").is_file():
        raise RuntimeError("BDD100K pilot bundle did not contain annotations.json")
    print(f"Prepared BDD100K pilot: {PILOT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
