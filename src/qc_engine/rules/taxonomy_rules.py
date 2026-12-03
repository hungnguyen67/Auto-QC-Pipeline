from __future__ import annotations

from pathlib import Path

from qc_engine.config import QCConfig
from qc_engine.models import ErrorRecord, FrameRecord
from qc_engine.rules.base import BaseRule, annotation_location, empty_location


class TaxonomyRule(BaseRule):
    """FR-00: Validate frame image specifications, class names, and shape types."""

    rule_id = "FR-00"

    def evaluate(
        self,
        frame: FrameRecord,
        config: QCConfig,
        profile_name: str,
    ) -> list[ErrorRecord]:
        """Check image specs and every annotation's class/shape against the profile."""
        errors: list[ErrorRecord] = []
        self._check_image_spec(frame, config, errors)

        profile = config.get_profile(profile_name)
        allowed_shapes_by_class: dict[str, list[str]] = profile["allowed_shapes_by_class"]

        for ann in frame.annotations:
            if ann.class_name not in allowed_shapes_by_class:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="INVALID_CLASS_NAME",
                        severity="ERROR",
                        message=f"Class {ann.class_name!r} is not allowed in profile {profile_name!r}",
                        location=annotation_location(ann),
                        qc_category="Taxonomy",
                        guideline_ref="Taxonomy",
                        cvat_issue_type="UNCERTAIN_SCOPE",
                    )
                )
                continue

            allowed_shapes = allowed_shapes_by_class[ann.class_name]
            if ann.shape_type not in allowed_shapes:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="INVALID_SHAPE_FOR_CLASS",
                        severity="ERROR",
                        message=(
                            f"Shape {ann.shape_type!r} is not allowed for class {ann.class_name!r}; "
                            f"expected one of {allowed_shapes}"
                        ),
                        location=annotation_location(ann),
                        qc_category="Taxonomy",
                        guideline_ref="Shape Spec",
                        cvat_issue_type=None,
                    )
                )

        return errors

    def _check_image_spec(
        self,
        frame: FrameRecord,
        config: QCConfig,
        errors: list[ErrorRecord],
    ) -> None:
        if frame.image_load_error:
            errors.append(
                ErrorRecord(
                    frame_id=frame.frame_id,
                    annotation_id="FRAME",
                    class_name="FRAME",
                    error_type="IMAGE_SPEC_MISMATCH",
                    severity="ERROR",
                    message=f"Image failed to load: {frame.image_load_error}",
                    location=empty_location(),
                    qc_category="Taxonomy",
                    guideline_ref="Image Spec",
                    cvat_issue_type=None,
                )
            )
        elif frame.actual_size_wh is not None:
            if config.dataset.get("verify_image_dimensions", True):
                expected_size = tuple(config.dataset["expected_image_size"])
                actual_size = tuple(frame.actual_size_wh)
                metadata_size = (frame.width, frame.height)
                if actual_size != expected_size or actual_size != metadata_size:
                    errors.append(
                        ErrorRecord(
                            frame_id=frame.frame_id,
                            annotation_id="FRAME",
                            class_name="FRAME",
                            error_type="IMAGE_SPEC_MISMATCH",
                            severity="ERROR",
                            message=(
                                f"Image size mismatch: actual={list(actual_size)}, "
                                f"expected={list(expected_size)}, metadata={list(metadata_size)}"
                            ),
                            location=empty_location(),
                            qc_category="Taxonomy",
                            guideline_ref="Image Spec",
                            cvat_issue_type=None,
                            metrics={
                                "actual_size_wh": list(frame.actual_size_wh),
                                "expected_size_wh": list(config.dataset["expected_image_size"]),
                                "metadata_size_wh": [frame.width, frame.height],
                            },
                        )
                    )

        if frame.image_path:
            allowed_exts = [e.lower() for e in config.dataset.get("allowed_image_extensions", [])]
            ext = Path(frame.image_path).suffix.lower()
            if ext not in allowed_exts:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id="FRAME",
                        class_name="FRAME",
                        error_type="IMAGE_SPEC_MISMATCH",
                        severity="WARNING",
                        message=(
                            f"Image extension {ext!r} is not in allowed extensions {allowed_exts}"
                        ),
                        location=empty_location(),
                        qc_category="Taxonomy",
                        guideline_ref="Image Spec",
                        cvat_issue_type=None,
                    )
                )
