from __future__ import annotations

import math
from typing import Any

from qc_engine.config import QCConfig
from qc_engine.models import AnnotationRecord, ErrorRecord, FrameRecord
from qc_engine.rules.base import BaseRule, annotation_location, empty_location


class AttributeRule(BaseRule):
    """FR-04: Validate required attributes, attribute values, and truncated boundary flags."""

    rule_id = "FR-04"

    def evaluate(
        self,
        frame: FrameRecord,
        config: QCConfig,
        profile_name: str,
    ) -> list[ErrorRecord]:
        """Validate frame-level and annotation-level attributes and boundary truncation."""
        errors: list[ErrorRecord] = []
        profile = config.get_profile(profile_name)
        required_attributes: dict[str, Any] = profile.get("required_attributes", {})

        frame_required: dict[str, Any] = required_attributes.get("frame_required", {})
        if frame_required:
            self._validate_required_schema(
                frame_id=frame.frame_id,
                annotation_id="FRAME",
                class_name="FRAME",
                attrs=frame.frame_attributes,
                schema=frame_required,
                location=empty_location(),
                errors=errors,
            )

        by_shape: dict[str, dict[str, Any]] = required_attributes.get("by_shape", {})
        by_class: dict[str, dict[str, Any]] = required_attributes.get("by_class", {})
        boundary_touch_px = float(config.get_rule("bbox_bounds").get("boundary_touch_px", 2.0))

        for ann in frame.annotations:
            schema = {
                **by_shape.get(ann.shape_type, {}),
                **by_class.get(ann.class_name, {}),
            }
            if schema:
                self._validate_required_schema(
                    frame_id=frame.frame_id,
                    annotation_id=ann.annotation_id,
                    class_name=ann.class_name,
                    attrs=ann.attributes,
                    schema=schema,
                    location=annotation_location(ann),
                    errors=errors,
                )

            self._check_truncated_boundary(frame, ann, boundary_touch_px, errors)

        return errors

    def _validate_required_schema(
        self,
        *,
        frame_id: str,
        annotation_id: str,
        class_name: str,
        attrs: dict[str, Any],
        schema: dict[str, Any],
        location: dict[str, Any],
        errors: list[ErrorRecord],
    ) -> None:
        attrs_lower = {k.lower(): v for k, v in attrs.items()}
        for attr_name, expected_spec in schema.items():
            key_lower = attr_name.lower()
            if (
                key_lower not in attrs_lower
                or attrs_lower[key_lower] is None
                or attrs_lower[key_lower] == ""
            ):
                errors.append(
                    ErrorRecord(
                        frame_id=frame_id,
                        annotation_id=annotation_id,
                        class_name=class_name,
                        error_type="MISSING_REQUIRED_ATTRIBUTE",
                        severity="ERROR",
                        message=f"Missing required attribute {attr_name!r}",
                        location=location,
                        qc_category="Attributes",
                        guideline_ref="Required Attributes",
                        cvat_issue_type="ATTRIBUTE_CHECK",
                    )
                )
                continue

            val = attrs_lower[key_lower]
            if expected_spec == "bool":
                if not isinstance(val, bool):
                    errors.append(
                        ErrorRecord(
                            frame_id=frame_id,
                            annotation_id=annotation_id,
                            class_name=class_name,
                            error_type="INVALID_ATTRIBUTE_VALUE",
                            severity="ERROR",
                            message=(
                                f"Attribute {attr_name!r} must be bool, got {type(val).__name__}: {val!r}"
                            ),
                            location=location,
                            qc_category="Attributes",
                            guideline_ref="Required Attributes",
                            cvat_issue_type="ATTRIBUTE_CHECK",
                        )
                    )
            elif isinstance(expected_spec, list) and val not in expected_spec:
                errors.append(
                    ErrorRecord(
                        frame_id=frame_id,
                        annotation_id=annotation_id,
                        class_name=class_name,
                        error_type="INVALID_ATTRIBUTE_VALUE",
                        severity="ERROR",
                        message=(
                            f"Attribute {attr_name!r} has invalid value {val!r}; "
                            f"expected one of {expected_spec}"
                        ),
                        location=location,
                        qc_category="Attributes",
                        guideline_ref="Required Attributes",
                        cvat_issue_type="ATTRIBUTE_CHECK",
                    )
                )

    def _check_truncated_boundary(
        self,
        frame: FrameRecord,
        ann: AnnotationRecord,
        boundary_touch_px: float,
        errors: list[ErrorRecord],
    ) -> None:
        if ann.shape_type != "bbox" or ann.bbox is None:
            return
        if ann.attributes.get("truncated") is not False:
            return

        bbox = ann.bbox
        if not (
            math.isfinite(bbox.x_min)
            and math.isfinite(bbox.y_min)
            and math.isfinite(bbox.x_max)
            and math.isfinite(bbox.y_max)
            and bbox.x_min < bbox.x_max
            and bbox.y_min < bbox.y_max
        ):
            return

        width = frame.width
        height = frame.height
        if (
            bbox.x_min <= boundary_touch_px
            or bbox.y_min <= boundary_touch_px
            or bbox.x_max >= width - boundary_touch_px
            or bbox.y_max >= height - boundary_touch_px
        ):
            errors.append(
                ErrorRecord(
                    frame_id=frame.frame_id,
                    annotation_id=ann.annotation_id,
                    class_name=ann.class_name,
                    error_type="TRUNCATED_BOUNDARY_MISMATCH",
                    severity="WARNING",
                    message=(
                        f"BBox touches image boundary (within {boundary_touch_px}px) "
                        "but truncated=False"
                    ),
                    location={
                        "bbox": [bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max],
                        "mask_bbox": None,
                        "point": None,
                    },
                    qc_category="Attributes",
                    guideline_ref="BBox Guideline: Truncated",
                    cvat_issue_type="ATTRIBUTE_CHECK",
                )
            )
