from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from qc_engine.config import load_config
from qc_engine.engine import run_qc
from qc_engine.parsers import BDD100KParser, CVATXMLParser, normalize_frames
from qc_engine.reporter import write_reports


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the AutoQC engine."""
    parser = argparse.ArgumentParser(
        prog="qc_engine",
        description="Run AutoQC validation across configured profiles.",
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to input annotation file (e.g., CVAT XML).",
    )
    parser.add_argument(
        "--images",
        required=False,
        default=None,
        type=Path,
        help="Optional directory containing source images.",
    )
    parser.add_argument(
        "--format",
        default="cvat_xml",
        help="Annotation format (cvat_xml or bdd100k; default: cvat_xml).",
    )
    parser.add_argument(
        "--ins-seg-dir",
        required=False,
        default=None,
        type=Path,
        help="Optional directory containing BDD100K instance segmentation PNG masks.",
    )
    parser.add_argument(
        "--profile",
        default=None,
        help="QC profile name (defaults to dataset.profile in config).",
    )
    parser.add_argument(
        "--config",
        default=Path("configs/qc_config.yaml"),
        type=Path,
        help="Path to QC YAML configuration (default: configs/qc_config.yaml).",
    )
    parser.add_argument(
        "--out",
        default=Path("reports"),
        type=Path,
        help="Output directory for errors.csv and errors.json (default: reports).",
    )
    parser.add_argument(
        "--reviewed",
        required=False,
        default=None,
        type=Path,
        help="Optional path to reviewed_warnings.json.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint returning exit code 0 (RELEASE), 10 (HOLD), 20 (REWORK), or 1 (error)."""
    parser = build_parser()
    args = parser.parse_args(argv)

    input_path: Path = args.input
    config_path: Path = args.config
    images_dir: Optional[Path] = args.images
    ins_seg_dir: Optional[Path] = args.ins_seg_dir
    dataset_format: str = args.format
    out_dir: Path = args.out
    reviewed_path: Optional[Path] = args.reviewed

    if not input_path.exists() or not input_path.is_file():
        print(f"Error: Input file not found: {input_path}", file=sys.stderr)
        return 1

    if not config_path.exists() or not config_path.is_file():
        print(f"Error: Config file not found: {config_path}", file=sys.stderr)
        return 1

    if images_dir is not None and not images_dir.is_dir():
        print(f"Error: Images directory not found: {images_dir}", file=sys.stderr)
        return 1

    if ins_seg_dir is not None and not ins_seg_dir.is_dir():
        print(
            f"Error: Instance segmentation directory not found: {ins_seg_dir}",
            file=sys.stderr,
        )
        return 1

    if dataset_format not in {"cvat_xml", "bdd100k"}:
        print(f"Error: Unsupported dataset format: {dataset_format!r}", file=sys.stderr)
        return 1

    try:
        config = load_config(config_path)
        if dataset_format == "bdd100k":
            bezier_samples = int(
                config.get_rule("polygon_validity").get("bezier_samples_per_segment", 8)
            )
            ins_seg_category_map = config.get_profile(args.profile).get(
                "ins_seg_category_map"
            )
            raw_frames = BDD100KParser(
                bezier_samples=bezier_samples,
                ins_seg_dir=ins_seg_dir,
                ins_seg_category_map=ins_seg_category_map,
            ).parse(input_path, images_dir=images_dir)
        else:
            raw_frames = CVATXMLParser().parse(input_path, images_dir=images_dir)
        frames = normalize_frames(raw_frames, config)
        result = run_qc(
            frames=frames,
            config=config,
            profile_name=args.profile,
            dataset_format=dataset_format,
            reviewed_warnings_path=reviewed_path,
        )
        csv_path, json_path = write_reports(result, out_dir)
    except Exception as exc:
        print(f"Error: QC execution failed: {exc}", file=sys.stderr)
        return 1

    s = result.summary
    print(
        f"AutoQC [{result.profile}] Gate={result.gate_decision} "
        f"(frames={s['total_frames']}, annotations={s['total_annotations']}, "
        f"errors={s['error_count']}, warnings={s['warning_count']}, "
        f"unreviewed_warnings={s['unreviewed_warning_count']}) -> "
        f"{csv_path}, {json_path}"
    )
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
