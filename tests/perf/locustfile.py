"""Locust performance suite for T022 FastAPI + PostgreSQL storage."""

from __future__ import annotations

import os
import random
import uuid

from locust import HttpUser, between, task

ERROR_TYPES = ["BBOX_TINY", "BBOX_OOB", "CLASS_DRIFT", "OCCLUSION_MISSING", "DUPLICATE_BOX"]
CLASS_NAMES = ["car", "pedestrian", "cyclist", "truck", "traffic_sign"]
BENCH_SESSION_ID = os.environ.get("LOCUST_SESSION_ID", "bench-default")
# Default seeded OPEN cases for project_slug='default' are CASE-BENCH-000070, 000080, 000090, ...
DEFAULT_OPEN_CASE_CODES = [f"CASE-BENCH-{i * 10:06d}" for i in range(100) if (i % 10) >= 7]


class MixedWorkflow(HttpUser):
    """Mixed read/write escalation workflow: 50% inbox/precedents, 20% thread, 10% metrics, 15% message, 5% open/ruling."""

    wait_time = between(0.05, 0.25)

    def on_start(self) -> None:
        self._case_codes = list(DEFAULT_OPEN_CASE_CODES)
        resp = self.client.get("/api/cases", params={"status": "OPEN"}, name="/api/cases?status=OPEN")
        if resp.status_code == 200:
            cases = resp.json().get("cases", [])
            if cases:
                self._case_codes = [c["case_id"] for c in cases[:200]]

    @task(25)
    def view_inbox(self) -> None:
        self.client.get("/api/cases", params={"status": "OPEN"}, name="/api/cases?status=OPEN")

    @task(25)
    def lookup_precedents(self) -> None:
        err = random.choice(ERROR_TYPES)
        cls = random.choice(CLASS_NAMES)
        self.client.get(
            "/api/precedents",
            params={"error_type": err, "class_name": cls, "limit": 3},
            name="/api/precedents",
        )

    @task(20)
    def view_thread(self) -> None:
        case_id = random.choice(self._case_codes)
        self.client.get(f"/api/cases/{case_id}/messages", name="/api/cases/[id]/messages")

    @task(10)
    def view_metrics(self) -> None:
        self.client.get("/api/process-metrics", name="/api/process-metrics")

    @task(15)
    def add_message(self) -> None:
        case_id = random.choice(self._case_codes)
        self.client.post(
            f"/api/cases/{case_id}/messages",
            json={
                "actor": "Lan",
                "role": "QC",
                "text": "Ghi chú kiểm tra hiệu năng với dấu tiếng Việt.",
            },
            name="POST /api/cases/[id]/messages",
        )

    @task(3)
    def open_case(self) -> None:
        uid = uuid.uuid4().hex[:10]
        resp = self.client.post(
            "/api/cases",
            json={
                "frame_id": f"locust_{uid}.jpg",
                "annotation_id": f"ann_{uid}",
                "error_type": random.choice(ERROR_TYPES),
                "class_name": random.choice(CLASS_NAMES),
                "lane": "ASK_LEAD",
                "question": "Cần Lead xác nhận trường hợp tải cao?",
                "actor": "Minh",
                "role": "Annotator",
            },
            name="POST /api/cases",
        )
        if resp.status_code == 200:
            cid = resp.json().get("case", {}).get("case_id")
            if cid:
                self._case_codes.append(cid)

    @task(2)
    def submit_ruling(self) -> None:
        case_id = random.choice(self._case_codes)
        with self.client.post(
            f"/api/cases/{case_id}/ruling",
            json={
                "decision": "VALID",
                "answer": "Giữ nhãn theo guideline.",
                "actor": "Hưng",
                "role": "Lead",
            },
            name="POST /api/cases/[id]/ruling",
            catch_response=True,
        ) as resp:
            if resp.status_code in (200, 409):
                resp.success()


class ContentionWorkflow(HttpUser):
    """High-contention workflow targeting identical findings and concurrent rulings."""

    wait_time = between(0.01, 0.05)

    def on_start(self) -> None:
        self._open_case_codes = list(DEFAULT_OPEN_CASE_CODES[:5])
        resp = self.client.get("/api/cases", params={"status": "OPEN"}, name="/api/cases?status=OPEN [contention]")
        if resp.status_code == 200:
            cases = resp.json().get("cases", [])
            if cases:
                self._open_case_codes = [c["case_id"] for c in cases[:10]]

    @task(2)
    def concurrent_open_same_finding(self) -> None:
        bucket = random.randint(0, 4)
        resp = self.client.post(
            "/api/cases",
            json={
                "frame_id": f"contention_frame_{bucket}.jpg",
                "annotation_id": f"ann_c_{bucket}",
                "error_type": "BBOX_TINY",
                "class_name": "car",
                "lane": "ASK_LEAD",
                "question": "Contention open test",
                "actor": "Minh",
                "role": "Annotator",
            },
            name="POST /api/cases [contention]",
        )
        if resp.status_code == 200:
            cid = resp.json().get("case", {}).get("case_id")
            if cid and cid not in self._open_case_codes:
                self._open_case_codes.append(cid)

    @task(1)
    def concurrent_ruling(self) -> None:
        case_id = random.choice(self._open_case_codes)
        with self.client.post(
            f"/api/cases/{case_id}/ruling",
            json={
                "decision": "VALID",
                "answer": "Contention ruling",
                "actor": "Hưng",
                "role": "Lead",
            },
            name="POST /api/cases/[id]/ruling [contention]",
            catch_response=True,
        ) as resp:
            if resp.status_code in (200, 409):
                resp.success()


class QCOverlayWorkflow(HttpUser):
    """QC session restore and overlay PNG rendering workload."""

    wait_time = between(0.05, 0.20)

    @task(1)
    def restore_session(self) -> None:
        self.client.get(f"/api/session/{BENCH_SESSION_ID}", name="/api/session/[id]")

    @task(3)
    def fetch_overlay(self) -> None:
        err_idx = random.randint(0, 9)
        self.client.get(
            f"/api/overlay/{BENCH_SESSION_ID}",
            params={"error_index": err_idx, "show_all": "true"},
            name="/api/overlay/[id]",
        )
