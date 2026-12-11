"""Initial project-scoped PostgreSQL storage schema.

Revision ID: 0001_project_storage
Revises:
Create Date: 2026-12-09
"""

from __future__ import annotations

from alembic import op

revision = "0001_project_storage"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create project-scoped tables, composite foreign keys, and indexes."""
    op.execute(
        """
        CREATE TABLE projects (
            id uuid PRIMARY KEY,
            slug text UNIQUE NOT NULL,
            name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );

        CREATE TABLE datasets (
            id uuid PRIMARY KEY,
            project_id uuid NOT NULL REFERENCES projects(id),
            external_key text NOT NULL,
            source_type text NOT NULL,
            name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (project_id, id),
            UNIQUE (project_id, external_key)
        );

        CREATE TABLE cases (
            id uuid PRIMARY KEY,
            project_id uuid NOT NULL,
            dataset_id uuid NOT NULL,
            case_code text NOT NULL,
            error_type text NOT NULL,
            class_name text NOT NULL,
            frame_id text NOT NULL,
            annotation_id text NOT NULL,
            lane text NOT NULL,
            status text NOT NULL,
            question text NOT NULL,
            decision text,
            answer text NOT NULL DEFAULT '',
            source_checksum text,
            source_key text,
            created_at timestamptz NOT NULL DEFAULT now(),
            ruled_at timestamptz,
            UNIQUE (project_id, id),
            UNIQUE (project_id, case_code),
            UNIQUE (project_id, dataset_id, frame_id, annotation_id, error_type),
            FOREIGN KEY (project_id, dataset_id) REFERENCES datasets(project_id, id)
        );

        CREATE TABLE case_events (
            id bigserial PRIMARY KEY,
            project_id uuid NOT NULL,
            case_id uuid NOT NULL,
            ts timestamptz NOT NULL DEFAULT now(),
            seq bigserial NOT NULL,
            actor text NOT NULL,
            role text NOT NULL,
            action text NOT NULL,
            note text NOT NULL DEFAULT '',
            FOREIGN KEY (project_id, case_id) REFERENCES cases(project_id, id) ON DELETE CASCADE
        );

        CREATE TABLE case_precedents (
            project_id uuid NOT NULL,
            case_id uuid NOT NULL,
            precedent_case_id uuid NOT NULL,
            PRIMARY KEY (project_id, case_id, precedent_case_id),
            FOREIGN KEY (project_id, case_id) REFERENCES cases(project_id, id) ON DELETE CASCADE,
            FOREIGN KEY (project_id, precedent_case_id) REFERENCES cases(project_id, id) ON DELETE CASCADE
        );

        CREATE TABLE warning_reviews (
            id uuid PRIMARY KEY,
            project_id uuid NOT NULL,
            dataset_id uuid NOT NULL,
            frame_id text NOT NULL,
            annotation_id text NOT NULL,
            error_type text NOT NULL,
            reason text NOT NULL DEFAULT '',
            reviewed_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (project_id, dataset_id, frame_id, annotation_id, error_type),
            FOREIGN KEY (project_id, dataset_id) REFERENCES datasets(project_id, id)
        );

        CREATE TABLE asset_blobs (
            sha256 text PRIMARY KEY,
            size_bytes bigint NOT NULL,
            payload bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );

        CREATE TABLE qc_runs (
            session_id text PRIMARY KEY,
            project_id uuid NOT NULL,
            dataset_id uuid NOT NULL,
            source_name text NOT NULL DEFAULT '',
            profile text NOT NULL,
            dataset_format text NOT NULL,
            warn_hold_ratio double precision NOT NULL,
            gate_decision text NOT NULL,
            config_sha256 text NOT NULL,
            config_snapshot jsonb NOT NULL,
            summary jsonb NOT NULL,
            consistency_stats jsonb NOT NULL,
            guideline_id text,
            guideline_version text,
            cvat_context jsonb,
            published boolean NOT NULL DEFAULT false,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (project_id, session_id),
            FOREIGN KEY (project_id, dataset_id) REFERENCES datasets(project_id, id)
        );

        CREATE TABLE qc_frames (
            id bigserial PRIMARY KEY,
            project_id uuid NOT NULL,
            session_id text NOT NULL,
            frame_idx int NOT NULL,
            frame_id text NOT NULL,
            width int NOT NULL,
            height int NOT NULL,
            frame_attributes jsonb NOT NULL DEFAULT '{}'::jsonb,
            image_load_error text,
            actual_size_wh jsonb,
            asset_sha256 text REFERENCES asset_blobs(sha256),
            annotations jsonb NOT NULL DEFAULT '[]'::jsonb,
            UNIQUE (project_id, session_id, frame_idx),
            UNIQUE (project_id, session_id, frame_id),
            FOREIGN KEY (project_id, session_id) REFERENCES qc_runs(project_id, session_id) ON DELETE CASCADE
        );

        CREATE TABLE qc_findings (
            id bigserial PRIMARY KEY,
            project_id uuid NOT NULL,
            session_id text NOT NULL,
            finding_idx int NOT NULL,
            frame_id text NOT NULL,
            annotation_id text NOT NULL,
            related_annotation_id text,
            class_name text NOT NULL,
            error_type text NOT NULL,
            severity text NOT NULL,
            qc_category text NOT NULL,
            cvat_issue_type text,
            lane text NOT NULL,
            guideline_ref text,
            message text NOT NULL,
            location jsonb NOT NULL DEFAULT '{}'::jsonb,
            metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
            UNIQUE (project_id, session_id, finding_idx),
            FOREIGN KEY (project_id, session_id) REFERENCES qc_runs(project_id, session_id) ON DELETE CASCADE
        );

        CREATE INDEX ix_cases_project_status
            ON cases (project_id, status);

        CREATE INDEX ix_cases_precedents_lookup
            ON cases (project_id, error_type, class_name, ruled_at DESC);

        CREATE INDEX ix_case_events_case_order
            ON case_events (project_id, case_id, ts, seq);
        """
    )


def downgrade() -> None:
    """Drop project-scoped tables in reverse dependency order."""
    op.execute(
        """
        DROP TABLE IF EXISTS qc_findings;
        DROP TABLE IF EXISTS qc_frames;
        DROP TABLE IF EXISTS qc_runs;
        DROP TABLE IF EXISTS asset_blobs;
        DROP TABLE IF EXISTS warning_reviews;
        DROP TABLE IF EXISTS case_precedents;
        DROP TABLE IF EXISTS case_events;
        DROP TABLE IF EXISTS cases;
        DROP TABLE IF EXISTS datasets;
        DROP TABLE IF EXISTS projects;
        """
    )
