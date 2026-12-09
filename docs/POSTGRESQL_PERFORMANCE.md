# PostgreSQL Storage Performance & Benchmark Report

**Branch:** `feat/postgresql-storage`  
**Base Commit SHA (pre-Task 5):** `410691d`  
**Database Engine:** `PostgreSQL 15.20 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit` (`t022-test-pg` on `127.0.0.1:5439/t022_test`)  
**Host OS:** Windows (local Docker PostgreSQL container)

---

## 1. Benchmark Dataset (`tests/perf/seed.py`)

The deterministic benchmark seeder (`--seed 42`) populates 10 benchmark projects (`default`, `proj-01`..`proj-09`) plus one clean UAT project (`uat-clean`):

```powershell
python tests/perf/seed.py --database-url "postgresql://t022:t022@127.0.0.1:5439/t022_test" --confirm-benchmark
```

Observed inserted row counts and blob footprint:

| Table | Seeded Count | Notes |
| --- | ---: | --- |
| `projects` | 11 | 10 benchmark (`default`, `proj-01`..`proj-09`) + `uat-clean` |
| `datasets` | 11 | 1 `default` dataset per project |
| `asset_blobs` | 5 | 546,860 bytes total (`640x360` JPEG payloads) |
| `qc_runs` | 10 | 1 published run per benchmark project (`bench-<slug>`) |
| `qc_frames` | 100 | 10 frames per benchmark run |
| `qc_findings` | 100,000 | 10,000 findings per benchmark project |
| `cases` | 10,000 | 70% `ANSWERED`, 30% `OPEN` per project |
| `case_events` | 117,000 | 10,000 `OPEN` + 7,000 `RULE` + 100,000 `MESSAGE` (VI diacritics) |
| `case_precedents` | 19,820 | Linked precedent pairs within project scope |

---

## 2. Observed `EXPLAIN (ANALYZE, BUFFERS)` Query Plans

Executed on `t022-test-pg` (`127.0.0.1:5439/t022_test`) immediately after seeding 100k findings, 10k cases, and 117k events (`ANALYZE` completed).

### 2.1 Inbox by Project and Status (`ix_cases_project_status`)

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, case_code, error_type, class_name, frame_id, annotation_id,
       lane, status, question, decision, answer
FROM cases
WHERE project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64' AND status = 'OPEN'
ORDER BY created_at ASC, id ASC;
```

```text
Sort  (cost=366.70..367.45 rows=300 width=192) (actual time=4.629..4.653 rows=300 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 87kB
  Buffers: shared hit=164
  ->  Bitmap Heap Scan on cases  (cost=7.36..354.35 rows=300 width=192) (actual time=0.129..2.922 rows=300 loops=1)
        Recheck Cond: ((project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64'::uuid) AND (status = 'OPEN'::text))
        Heap Blocks: exact=156
        Buffers: shared hit=158
        ->  Bitmap Index Scan on ix_cases_project_status  (cost=0.00..7.29 rows=300 width=0) (actual time=0.089..0.090 rows=300 loops=1)
              Index Cond: ((project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64'::uuid) AND (status = 'OPEN'::text))
              Buffers: shared hit=2
Planning Time: 1.336 ms
Execution Time: 4.930 ms
```

### 2.2 Precedents Lookup (`ix_cases_precedents_lookup`)

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, case_code, error_type, class_name, frame_id, annotation_id,
       lane, status, question, decision, answer
FROM cases
WHERE project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64'
  AND status = 'ANSWERED'
  AND error_type = 'BBOX_TINY'
  AND class_name = 'car'
ORDER BY ruled_at DESC NULLS LAST, created_at DESC
LIMIT 3;
```

```text
Limit  (cost=119.73..119.74 rows=3 width=200) (actual time=1.646..1.651 rows=3 loops=1)
  Buffers: shared hit=204
  ->  Sort  (cost=119.73..119.80 rows=28 width=200) (actual time=1.644..1.647 rows=3 loops=1)
        Sort Key: ruled_at DESC NULLS LAST, created_at DESC
        Sort Method: top-N heapsort  Memory: 26kB
        Buffers: shared hit=204
        ->  Bitmap Heap Scan on cases  (cost=4.79..119.37 rows=28 width=200) (actual time=0.199..1.430 rows=200 loops=1)
              Recheck Cond: ((project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64'::uuid) AND (error_type = 'BBOX_TINY'::text) AND (class_name = 'car'::text))
              Filter: (status = 'ANSWERED'::text)
              Heap Blocks: exact=200
              Buffers: shared hit=204
              ->  Bitmap Index Scan on ix_cases_precedents_lookup  (cost=0.00..4.79 rows=40 width=0) (actual time=0.153..0.154 rows=200 loops=1)
                    Index Cond: ((project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64'::uuid) AND (error_type = 'BBOX_TINY'::text) AND (class_name = 'car'::text))
                    Buffers: shared hit=4
Planning Time: 0.535 ms
Execution Time: 1.903 ms
```

### 2.3 Case Events Thread (`ix_case_events_case_order`)

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT case_id, ts, actor, role, action, note
FROM case_events
WHERE project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64'
  AND case_id = '206ca10f-16bf-569e-9267-53f8f5023c8b'
ORDER BY ts ASC, seq ASC, id ASC;
```

```text
Sort  (cost=8.45..8.45 rows=1 width=127) (actual time=0.364..0.366 rows=12 loops=1)
  Sort Key: ts, seq, id
  Sort Method: quicksort  Memory: 27kB
  Buffers: shared hit=18 dirtied=3
  ->  Index Scan using ix_case_events_case_order on case_events  (cost=0.42..8.44 rows=1 width=127) (actual time=0.110..0.258 rows=12 loops=1)
        Index Cond: ((project_id = '4deee012-bf4d-540a-a1ab-f8c8ad3bbd64'::uuid) AND (case_id = '206ca10f-16bf-569e-9267-53f8f5023c8b'::uuid))
        Buffers: shared hit=15 dirtied=3
Planning Time: 3.260 ms
Execution Time: 0.444 ms
```

---

## 3. Locust Workload Scenarios & Acceptance Targets

Defined in `tests/perf/locustfile.py` (`tests/perf/requirements.txt`: `locust>=2.29`):

1. **Scenario 1 — `MixedWorkflow` (Steady State, 15m):** 20 concurrent users, spawn rate 2/s; 50% inbox/precedents, 20% thread, 10% metrics, 15% add message, 5% open/ruling. Target: p95 < 150 ms, error rate 0% (excluding expected `409` contention).
2. **Scenario 2 — `MixedWorkflow` (Peak Burst, 30m):** 50 concurrent users, spawn rate 5/s. Target: p95 < 300 ms, p99 < 600 ms, zero pool exhaustion.
3. **Scenario 3 — `ContentionWorkflow` (15m):** 20 concurrent users hammering identical `(project_id, dataset_id, frame_id, annotation_id, error_type)` opens and concurrent rulings on the same 5 cases. Target: 0 duplicate cases, 0 `500` errors, clean `200`/`409` serialization.
4. **Scenario 4 — `QCOverlayWorkflow` (15m):** 15 concurrent users restoring `bench-default` and fetching `/api/overlay/bench-default`. Target: p95 < 400 ms for PNG overlay rendering, zero corrupt images.

### Exact Execution Commands

```powershell
# 1. Install Locust in an isolated perf environment
pip install -r tests/perf/requirements.txt

# 2. Seed benchmark database
python tests/perf/seed.py --database-url "postgresql://t022:t022@127.0.0.1:5439/t022_test" --confirm-benchmark

# 3. Start FastAPI server against seeded PostgreSQL
$env:DATABASE_URL="postgresql://t022:t022@127.0.0.1:5439/t022_test"
uvicorn app.orca_server:app --host 127.0.0.1 --port 8000 --workers 2

# 4. Run Locust scenarios (headless)
locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000 --headless -u 20 -r 2 -t 15m MixedWorkflow
locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000 --headless -u 50 -r 5 -t 30m MixedWorkflow
locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000 --headless -u 20 -r 5 -t 15m ContentionWorkflow
locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000 --headless -u 15 -r 3 -t 15m QCOverlayWorkflow
```

---

## 4. Verification & Results Summary

| Check | Scope / Condition | Status | Measured Result |
| --- | --- | --- | --- |
| `tests/db/test_uat_escalation.py` | Local `t022-test-pg` (`TEST_DATABASE_URL`) | **PASSED** | Minh–Lan–Hưng UAT, `403` QC guard, `(1,1,0)->(1,0,1)` metrics, `gate_decision` unchanged, `uat-second` zero leakage, worker restart restore |
| `tests/db/` full suite | Local `t022-test-pg` (`TEST_DATABASE_URL`) | **PASSED** | All DB integration, concurrency, import, session-restart, and UAT tests pass |
| `EXPLAIN (ANALYZE, BUFFERS)` | `t022-test-pg` after 100k-scale seed | **MEASURED** | Inbox: **4.930 ms** (300 rows); Precedents: **1.903 ms** (top-3 of 200); Thread: **0.444 ms** (12 events) |
| Full 15m / 30m Locust runs | Staging multi-worker FastAPI + PG | **PENDING STAGING EXECUTION** | `locust` not installed in local dev env; full 15m/30m soak runs scheduled for staging |
