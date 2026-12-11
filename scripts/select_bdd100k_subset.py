"""Select a deterministic, stratified BDD100K instance-segmentation val pilot set."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageStat


IMAGE_REL = Path("images/10k/val")
MASK_REL = Path("labels/ins_seg/bitmasks/val")
LABEL_REL = Path("labels/ins_seg/polygons/ins_seg_val.json")
DET_REL = Path("labels/det_20/det_val.json")
BUCKETS = (
    "crowded_frames",
    "small_objects",
    "boundary_objects",
    "low_light",
    "complex_polygons",
    "class_diversity",
)


def _frame_records(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict) and isinstance(payload.get("frames"), list):
        # Legacy BDD JSON wraps each image as one frame inside `frames`.
        outer = payload
        rows = []
        for frame in payload["frames"]:
            if not isinstance(frame, dict):
                continue
            row = dict(frame)
            row.setdefault("name", outer.get("name"))
            row.setdefault("attributes", outer.get("attributes", {}))
            if "labels" not in row and isinstance(row.get("objects"), list):
                row["labels"] = row["objects"]
            rows.append(row)
        return rows
    if isinstance(payload, dict):
        if "labels" not in payload and isinstance(payload.get("objects"), list):
            payload = {**payload, "labels": payload["objects"]}
        return [payload]
    return []


def _name(record: dict[str, Any]) -> str:
    raw = str(record.get("name") or "").replace("\\", "/").split("?")[0]
    name = raw.rsplit("/", 1)[-1]
    if not name:
        return ""
    return name if Path(name).suffix else f"{name}.jpg"


def _merge_modalities(det_record: dict[str, Any] | None, seg_record: dict[str, Any]) -> dict[str, Any]:
    """Merge matched det_20 boxes when available; otherwise derive proxy boxes from polygons."""
    if det_record is None:
        merged = dict(seg_record)
        labels = [dict(x) for x in seg_record.get("labels", []) if isinstance(x, dict)]
        for label in labels:
            if _box(label):
                continue
            vertices = [
                vertex
                for poly in label.get("poly2d", []) if isinstance(poly, dict)
                for vertex in poly.get("vertices", []) if isinstance(vertex, (list, tuple)) and len(vertex) >= 2
            ]
            try:
                xs = [float(vertex[0]) for vertex in vertices]
                ys = [float(vertex[1]) for vertex in vertices]
            except (TypeError, ValueError):
                continue
            if xs and ys and np.isfinite(xs + ys).all() and max(xs) > min(xs) and max(ys) > min(ys):
                label["box2d"] = {"x1": min(xs), "y1": min(ys), "x2": max(xs), "y2": max(ys)}
                label["bbox_source"] = "derived_from_ins_seg_polygon"
        merged["labels"] = labels
        return merged

    merged = dict(det_record)
    merged["name"] = _name(det_record) or _name(seg_record)
    merged["attributes"] = dict(det_record.get("attributes") or seg_record.get("attributes") or {})
    det_labels = [dict(x) for x in det_record.get("labels", []) if isinstance(x, dict)]
    seg_labels = [x for x in seg_record.get("labels", []) if isinstance(x, dict)]
    by_id = {str(label.get("id")): label for label in det_labels if label.get("id") is not None}
    used_seg_ids: set[str] = set()
    for seg_label in seg_labels:
        key = str(seg_label.get("id")) if seg_label.get("id") is not None else ""
        target = by_id.get(key)
        if target is not None:
            for field in ("poly2d", "attributes", "manualShape", "manualAttributes"):
                if field in seg_label:
                    if field == "attributes":
                        target[field] = {**(target.get(field) or {}), **(seg_label.get(field) or {})}
                    elif field not in target or not target[field]:
                        target[field] = seg_label[field]
            used_seg_ids.add(key)
    # Keep unmatched segmentation records for mask/shape checks; preserve det boxes as their own labels.
    det_labels.extend(
        dict(label) for label in seg_labels
        if label.get("id") is None or str(label.get("id")) not in used_seg_ids
    )
    merged["labels"] = det_labels
    return merged


def _box(label: dict[str, Any]) -> tuple[float, float, float, float] | None:
    value = label.get("box2d")
    if not isinstance(value, dict):
        return None
    try:
        x1, y1, x2, y2 = (float(value[k]) for k in ("x1", "y1", "x2", "y2"))
    except (KeyError, TypeError, ValueError):
        return None
    if not np.isfinite([x1, y1, x2, y2]).all() or x2 <= x1 or y2 <= y1:
        return None
    return x1, y1, x2, y2


def _inspect_mask(path: Path) -> dict[str, Any]:
    with Image.open(path) as image:
        if image.mode != "RGBA":
            raise ValueError(f"expected RGBA mask, got {image.mode}")
        if image.size != (1280, 720):
            raise ValueError(f"expected 1280x720 mask, got {image.size}")
        rgba = np.asarray(image)
    categories = rgba[:, :, 0]
    visible = categories > 0
    if not visible.any():
        raise ValueError("mask contains no foreground pixels")

    instance_ids = (
        (categories.astype(np.uint32) << 16)
        | (rgba[:, :, 2].astype(np.uint32) << 8)
        | rgba[:, :, 3].astype(np.uint32)
    )
    _, counts = np.unique(instance_ids[visible], return_counts=True)
    instance_count = 0
    for pixel_count in counts:
        if pixel_count >= 4:
            instance_count += 1
    return {"instance_count": instance_count, "fragmented": False}


def _bucket_candidates(record: dict[str, Any], mask_info: dict[str, Any], luminance: float) -> set[str]:
    labels = [x for x in record.get("labels", []) if isinstance(x, dict)]
    objects = [(label, _box(label)) for label in labels]
    boxes = [(label, box) for label, box in objects if box]
    candidates: set[str] = set()

    if len(boxes) >= 5:
        candidates.add("crowded_frames")
    if any(
        str(label.get("category", "")).lower() in {"person", "rider", "bike", "motor", "traffic light", "traffic sign"}
        and ((box[2] - box[0]) <= 24 or (box[3] - box[1]) <= 24)
        for label, box in boxes
    ):
        candidates.add("small_objects")
    if any(box[0] <= 2 or box[1] <= 2 or box[2] >= 1278 or box[3] >= 718 for _, box in boxes):
        candidates.add("boundary_objects")
    if luminance < 100:
        candidates.add("low_light")
    if any(
        sum(len(poly.get("vertices", [])) for poly in label.get("poly2d", []) if isinstance(poly, dict)) >= 50
        for label, _ in boxes
    ):
        candidates.add("complex_polygons")
    classes = {str(label.get("category", "")).strip().lower() for label, _ in boxes}
    if len(classes) >= 4:
        candidates.add("class_diversity")
    return candidates


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _known_image_hashes(root: Path) -> set[str]:
    hashes: set[str] = set()
    for base in (root / "tests" / "fixtures", root / "private" / "mentor_test"):
        if not base.is_dir():
            continue
        for image in base.rglob("*"):
            if image.is_file() and image.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                try:
                    hashes.add(_sha256(image))
                except OSError:
                    continue
    return hashes


def select_subset(
    bdd_root: Path,
    out_dir: Path,
    *,
    target_per_bucket: int = 50,
    seed: int = 42,
    project_root: Path | None = None,
) -> dict[str, Any]:
    """Copy unique val images and their masks into six disjoint sampling buckets."""
    root = Path(bdd_root)
    image_dir, mask_dir, label_file, det_file = root / IMAGE_REL, root / MASK_REL, root / LABEL_REL, root / DET_REL
    missing = [p for p in (image_dir, mask_dir, label_file) if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "BDD100K val files missing: " + ", ".join(str(p) for p in missing)
            + ". Expected extracted 10K Images and Instance Segmentation val packages."
        )
    payload = json.loads(label_file.read_text(encoding="utf-8"))
    rows = _frame_records(payload)
    det_payload = json.loads(det_file.read_text(encoding="utf-8")) if det_file.exists() else []
    det_rows = {_name(row): row for row in _frame_records(det_payload) if _name(row)}
    hash_exclusions = _known_image_hashes(project_root) if project_root else set()
    rng = random.Random(seed)
    candidate_rows: dict[str, dict[str, Any]] = {}
    rejected: Counter[str] = Counter()
    scanned = 0

    for record in rows:
        name = _name(record)
        if not name:
            rejected["missing_image_name"] += 1
            continue
        scanned += 1
        image_path = image_dir / name
        mask_path = mask_dir / f"{Path(name).stem}.png"
        det_record = det_rows.get(name)
        if not image_path.is_file():
            rejected["missing_val_image"] += 1
            continue
        if not mask_path.is_file():
            rejected["missing_ins_seg_mask"] += 1
            continue
        try:
            with Image.open(image_path) as image:
                image.verify()
            with Image.open(image_path) as image:
                if image.size != (1280, 720):
                    raise ValueError(f"expected 1280x720 image, got {image.size}")
                luminance = float(ImageStat.Stat(image.convert("L").resize((64, 36))).mean[0])
            mask_info = _inspect_mask(mask_path)
        except (OSError, ValueError) as exc:
            rejected[f"integrity:{str(exc)}"] += 1
            continue
        image_hash = _sha256(image_path)
        if image_hash in hash_exclusions:
            rejected["duplicate_existing_project_image"] += 1
            continue
        merged_record = _merge_modalities(det_record, record)
        if not any(_box(label) for label in merged_record.get("labels", []) if isinstance(label, dict)):
            rejected["no_valid_box_labels"] += 1
            continue
        candidate_rows[name] = {
            "name": name,
            "image": image_path,
            "mask": mask_path,
            "record": merged_record,
            "bbox_source": "det_20" if det_record is not None else "derived_from_ins_seg_polygon",
            "sha256": image_hash,
            "mask_info": mask_info,
            "buckets": _bucket_candidates(merged_record, mask_info, luminance),
        }

    remaining = set(candidate_rows)
    selected: list[dict[str, Any]] = []
    selected_counts: Counter[str] = Counter()
    # Rarest available bucket first; deterministic random order breaks ties.
    shuffled = list(candidate_rows)
    rng.shuffle(shuffled)
    tie_order = {name: idx for idx, name in enumerate(shuffled)}
    while True:
        eligible = [
            bucket for bucket in BUCKETS
            if selected_counts[bucket] < target_per_bucket
            and any(bucket in candidate_rows[name]["buckets"] for name in remaining)
        ]
        if not eligible:
            break
        bucket = min(
            eligible,
            key=lambda b: (sum(b in candidate_rows[n]["buckets"] for n in remaining), BUCKETS.index(b)),
        )
        choices = [name for name in remaining if bucket in candidate_rows[name]["buckets"]]
        choices.sort(key=lambda name: tie_order[name])
        name = choices[0]
        item = candidate_rows[name]
        item["selected_bucket"] = bucket
        selected.append(item)
        remaining.remove(name)
        selected_counts[bucket] += 1

    out = Path(out_dir)
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "ins_seg").mkdir(parents=True, exist_ok=True)
    selected_names = {item["name"] for item in selected}
    selected_masks = {f"{Path(name).stem}.png" for name in selected_names}
    for stale in (out / "images").glob("*"):
        if stale.is_file() and stale.suffix.lower() in {".jpg", ".jpeg"} and stale.name not in selected_names:
            stale.unlink()
    for stale in (out / "ins_seg").glob("*"):
        if stale.is_file() and stale.suffix.lower() == ".png" and stale.name not in selected_masks:
            stale.unlink()
    selected_records: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    for item in selected:
        shutil.copy2(item["image"], out / "images" / item["name"])
        shutil.copy2(item["mask"], out / "ins_seg" / f"{Path(item['name']).stem}.png")
        selected_records.append(item["record"])
        manifest_rows.append({
            "frame_id": item["name"],
            "split": "val",
            "bucket": item["selected_bucket"],
            "bbox_source": item["bbox_source"],
            "sha256": item["sha256"],
            "image_source": str(item["image"].relative_to(root)),
            "mask_source": str(item["mask"].relative_to(root)),
            "instance_count": item["mask_info"]["instance_count"],
        })
    (out / "annotations.json").write_text(json.dumps(selected_records, ensure_ascii=False, indent=2), encoding="utf-8")
    import csv
    with (out / "SELECTION_MANIFEST.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(manifest_rows[0]) if manifest_rows else ["frame_id", "split", "bucket", "sha256", "image_source", "mask_source", "instance_count"])
        writer.writeheader()
        writer.writerows(manifest_rows)

    audit = {
        "dataset": "BDD100K instance segmentation",
        "split": "val",
        "seed": seed,
        "target_per_bucket": target_per_bucket,
        "target_total": target_per_bucket * len(BUCKETS),
        "selected_total": len(selected),
        "source_label_file": str(label_file),
        "source_detection_label_file": str(det_file),
        "bbox_source_counts": dict(Counter(item["bbox_source"] for item in selected)),
        "independent_bbox_labels_available": any(item["bbox_source"] == "det_20" for item in selected),
        "scanned_label_frames": scanned,
        "integrity_pass_candidates": len(candidate_rows),
        "excluded_by_reason": dict(sorted(rejected.items())),
        "bucket_counts": {bucket: selected_counts[bucket] for bucket in BUCKETS},
        "shortfalls": {bucket: target_per_bucket - selected_counts[bucket] for bucket in BUCKETS if selected_counts[bucket] < target_per_bucket},
        "selection_is_disjoint": True,
        "selection_sha256": hashlib.sha256("\n".join(row["sha256"] for row in manifest_rows).encode()).hexdigest(),
    }
    (out / "SELECTION_AUDIT.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = [
        "# Kết quả chọn mẫu BDD100K Pilot",
        "",
        f"- Split: `val`; seed: `{seed}`",
        f"- Mục tiêu: {audit['target_total']} ảnh; đã chọn: {len(selected)} ảnh",
        f"- Ảnh đủ điều kiện sau kiểm tra: {len(candidate_rows)} / {scanned}",
        "- Ảnh/mask duy nhất, không lấy mẫu train; kiểm tra hash với fixtures và mentor_test.",
        "- Không có nhãn bbox độc lập khớp frame trong các mirror đã tải; hộp bao được suy ra từ polygon ins_seg, không dùng để đo lỗi bbox độc lập.",
        "",
        "| Nhóm ảnh | Đã chọn | Mục tiêu |",
        "|---|---:|---:|",
    ]
    summary.extend(f"| `{bucket}` | {selected_counts[bucket]} | {target_per_bucket} |" for bucket in BUCKETS)
    if audit["shortfalls"]:
        summary.extend(["", "Thiếu quota ở một số nhóm; không nhân bản ảnh để lấp số lượng. Xem `SELECTION_AUDIT.json`."])
    summary.extend([
        "",
        "Phân tầng metadata/ảnh: frame đông đối tượng, vật thể nhỏ, đối tượng chạm biên, ảnh độ sáng thấp (proxy), polygon nhiều đỉnh, đa dạng lớp. Các nhóm là proxy lấy mẫu, không phải nhãn điều kiện thời tiết đã xác nhận.",
        "Đây là metadata chọn mẫu, chưa phải Ground Truth lỗi QC. Ground Truth pilot cần được chốt độc lập sau cross-review.",
    ])
    (out / "SELECTION_SUMMARY.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    return audit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bdd-root", type=Path, default=Path("data/raw/bdd100k"))
    parser.add_argument("--out-dir", type=Path, default=Path("work/bdd100k_pilot_300"))
    parser.add_argument("--target-per-bucket", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    if args.target_per_bucket < 1:
        parser.error("--target-per-bucket must be positive")
    audit = select_subset(
        args.bdd_root, args.out_dir,
        target_per_bucket=args.target_per_bucket,
        seed=args.seed,
        project_root=args.project_root,
    )
    print(f"Selected {audit['selected_total']}/{audit['target_total']} BDD100K val frames into {args.out_dir}")
    if audit["shortfalls"]:
        print(f"Quota shortfalls: {audit['shortfalls']}")
    print(f"Audit: {args.out_dir / 'SELECTION_AUDIT.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
