# T022 — Auto-QC tiền nộp cho nhãn 2D (BBox & Segmentation)

Quét nhãn **CVAT XML 1.1** và **BDD100K** (`det_20`, `poly2d`, `10K ins_seg`) bằng bộ quy tắc tất định, trả Gate `REWORK` / `HOLD` / `RELEASE` kèm overlay lỗi và payload CVAT Issue — ngay trước khi Annotator bấm *Finish the job*.

`N2-04A` · nhóm `T022` · **Rule-Based · Read-Only · Deterministic** · không huấn luyện model AI, không bao giờ ghi đè ảnh/nhãn gốc.

## Chạy thử

```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1   # Linux/macOS: python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/create_demo_sample.py                # bộ demo 4 ảnh 1280×720, chỉ cần chạy 1 lần
python scripts/run_demo.py                          # http://127.0.0.1:8000
```

Chọn vai **QC** → **Bộ dữ liệu & Presets** → `Profile A · Built-in Demo Sample`. PostgreSQL là tùy chọn: không đặt `DATABASE_URL` thì dữ liệu lưu bằng JSON cục bộ.

## Nó làm gì

- Bắt các lỗi khó thấy bằng mắt: box tràn biên vài pixel, click nhầm 1–2 px, box trùng cùng class, thiếu `occluded`/`truncated`, polygon tự cắt (bowtie), mask lệch box, chồng lấn class.
- Trả `errors.csv` / `errors.json` truy vết từng lỗi (`frame_id`, `annotation_id`, `metrics`, `guideline_ref`) và một quyết định Gate duy nhất.
- Ba mặt tiền dùng chung một engine: **Web App 3 vai** (QC · Annotation · Lead), **CLI** cho CI, **MCP server** cho Hermes Agent.
- Read-Only tuyệt đối: không sửa ảnh/nhãn, không đẩy annotation ngược lên CVAT; duyệt cảnh báo ghi riêng ở `reports/reviewed_warnings.json`.

## Profile dữ liệu

| Profile | Nội dung |
| :--- | :--- |
| `cvat_bbox_polygon_polyline` | 10 class BBox + 2 polygon + 8 polyline `lane/*`; BBox bắt buộc `occluded`, `truncated`. **Luồng chủ lực.** |
| `cvat_semantic_seg` | 19 class kèm `color_map_hex`; chồng lấn theo `z_order`, pixel bỏ sót, trùng instance. |
| `bdd100k` | `det_20`, `poly2d` (Bezier `'C'`), bitmask RGBA; đối chiếu `MASK_BBOX_MISALIGNED`. |
| `bdd100k_ins_seg_pilot` | Biến thể pilot segmentation: bỏ kiểm thuộc tính vì nguồn `ins_seg` không cung cấp. |

## Quy tắc & Gate

| Mã | Kiểm tra |
| :--- | :--- |
| `FR-00` | Quy chuẩn ảnh, taxonomy (tên class nguyên văn), loại shape theo class, color map `<meta>` |
| `FR-01` | BBox tràn ảnh, `NaN`, tọa độ đảo ngược |
| `FR-02` | BBox quá nhỏ, nhiễu click `<= 2 px`, có `per_class_overrides` |
| `FR-03` | BBox trùng cùng class: IoU + lệch tâm + tỷ lệ diện tích, xét `track_id`/`occluded` |
| `FR-04` | Thuộc tính bắt buộc, nhất quán `truncated` khi chạm biên |
| `FR-05` | Polygon/polyline: tự giao cắt, tràn biên, đỉnh lặp, jump lane, rời rạc Bezier |
| `FR-06` | Mask ↔ BBox: IoU + lệch cạnh pixel, tách vật nhỏ `<= 1024 px²` |
| `FR-07` | Semantic Seg: chồng lấn khác class, pixel chưa gán nhãn, trùng instance |
| `FR-11` | Thống kê liên job — `P2`, đang thảo luận |

| Mã thoát | Gate | Điều kiện |
| :---: | :--- | :--- |
| `0` | `RELEASE` | Không `ERROR`, `WARNING` chưa duyệt `< 10%` frame |
| `10` | `HOLD` | Không `ERROR` nhưng `WARNING` chưa duyệt `>= 10%` |
| `20` | `REWORK` | Còn ít nhất 1 `ERROR` |
| `1` | `RUNTIME_ERROR` | Sai tham số hoặc không đọc được đầu vào |

Toàn bộ ngưỡng nằm trong [`configs/qc_config.yaml`](./configs/qc_config.yaml) (ví dụ: BBox nhỏ nhất `8×8` px, IoU trùng `0,90`, mask–box lệch cạnh `> 12` px); luật route ca khó ở [`configs/triage.yaml`](./configs/triage.yaml).

## CLI

```bash
export PYTHONPATH=src        # PowerShell: $env:PYTHONPATH = "src"
python -m qc_engine.cli --input annotations.xml --images images/ \
  --format cvat_xml --profile cvat_bbox_polygon_polyline --out reports/
```

Cờ khác: `--ins-seg-dir` (mask BDD100K), `--config`, `--reviewed` (tính lại Gate sau khi duyệt cảnh báo).

## Giao diện

- `/?role=QC` — quét batch/preset, đọc Gate, soi overlay `1280×720`, duyệt `WARNING`, chuyển ca khó.
- `/?role=Annotation` — nhận `SELF_FIX`, lấy tọa độ + payload CVAT Issue, quét thử job CVAT.
- `/?role=Lead` — Adjudication Inbox, tra tiền lệ, chốt `VALID` / `INVALID` / `NEEDS_CHANGE`, process metrics.

Song ngữ VN/EN, Light/OLED Dark. Copilot trong app dùng `HERMES_LLM_*` và tự fallback tất định khi không có LLM.

## Lưu trữ & triển khai

- **PostgreSQL:** đặt `DATABASE_URL` rồi `python -m alembic upgrade head` (10 bảng: `cases`, `case_events`, `warning_reviews`, `qc_runs`, `qc_findings`…). Không có DB thì dùng JSON.
- **Render:** [`render.yaml`](./render.yaml) — build kèm `scripts/prepare_render_benchmark.py`, start chạy migration rồi `uvicorn`, health check `/api/config`, `ORCA_UPLOAD_ONLY=1`.
- **ZCloud VPS:** [`DEPLOYMENT_ZCLOUD.md`](./DEPLOYMENT_ZCLOUD.md) — systemd `MemoryMax=1600M`, nginx, secret ở `/etc/t022/t022.env`; cutover/rollback PostgreSQL ở [`DEPLOYMENT.md`](./DEPLOYMENT.md).

## Kiểm thử & đo lường

```bash
pytest      # 34 tệp: rule, parser, API, UI assets, E2E, DB, MCP
```

Đối chiếu với kiểm thủ công trên 31 frame thật: Precision `95,65%`, Recall `88,00%`, F1 `91,67%`, `2,87 ms/frame`, nhanh `3,35×` ([báo cáo](./docs/BASELINE_VS_T022_REPORT.md)).

## Cấu trúc

```text
app/            FastAPI (orca_server.py), db/, web/ (index, app.js, role-workspaces, landing)
src/qc_engine/  engine, parsers/, rules/, reporter, cli, mcp_server, hermes_copilot
configs/        qc_config.yaml, triage.yaml, baseline_protocol.yaml
migrations/     schema PostgreSQL (alembic)
scripts/        run_demo, create_demo_sample, compare_baselines, select_bdd100k_subset
deploy/zcloud/  t022.service, nginx-t022.conf
tests/          34 tệp test + perf (Locust)
docs/           demo, pilot runbook, baseline report, UI changelog, plans
```

## Tài liệu

- [`PROJECT_REQUIREMENTS.md`](./PROJECT_REQUIREMENTS.md) — đặc tả `FR-00`…`FR-11`, NFR, pilot.
- [`PRODUCT.md`](./PRODUCT.md) · [`DESIGN.md`](./DESIGN.md) — hồ sơ sản phẩm và hệ thống thiết kế UI.
- [`docs/DEMO_SCRIPT_4MIN.md`](./docs/DEMO_SCRIPT_4MIN.md) — kịch bản demo 4 phút.
- [`docs/BDD100K_PILOT_RUNBOOK.md`](./docs/BDD100K_PILOT_RUNBOOK.md) — pilot 300 ảnh và sinh báo cáo.
- [`docs/HERMES_AGENT_GUIDE.md`](./docs/HERMES_AGENT_GUIDE.md) — cài MCP + Skill `t022-autoqc` cho Hermes.

## Giới hạn

- Không huấn luyện model AI; "repair preview" chỉ để xem, sửa thật diễn ra trên CVAT.
- `COCO` và `FR-11` ở `P2`; tab `Consistency` chưa nối backend.
- Pilot BDD100K dùng BBox suy từ polygon (proxy) — không dùng để kết luận recall BBox hay độ lệch box–mask.
