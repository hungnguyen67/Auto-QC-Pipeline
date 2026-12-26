<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/banner-light.svg">
  <img src="docs/banner-dark.svg" alt="T022 Auto-QC — pre-submission quality control for 2D labels" width="100%">
</picture>

<h3>Bắt lỗi nhãn trước khi nộp — không huấn luyện model, không sửa dữ liệu gốc.</h3>

<p>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-0B0E14?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-web%20app-0B0E14?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="pytest" src="https://img.shields.io/badge/pytest-34%20files-0B0E14?style=flat-square">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-optional-0B0E14?style=flat-square&logo=postgresql&logoColor=white">
  <img alt="Read-only" src="https://img.shields.io/badge/read--only-100%25-1A7F37?style=flat-square">
</p>

<p><code>N2-04A</code> · nhóm <code>T022</code> · <b>Rule-Based · Read-Only · Deterministic</b></p>

</div>

---

## Nó làm gì

Quét **CVAT XML 1.1** và **BDD100K** (`det_20`, `poly2d`, `10K ins_seg`) bằng bộ quy tắc tất định, rồi trả về **một** quyết định Gate duy nhất kèm bằng chứng từng lỗi.

- **Bắt lỗi mắt thường bỏ qua:** box tràn biên vài pixel, click nhầm 1–2 px, box trùng cùng class, thiếu `occluded`/`truncated`, polygon tự cắt, mask lệch box, chồng lấn class.
- **Trả bằng chứng, không trả lời chung chung:** `errors.csv` / `errors.json` ghi `frame_id`, `annotation_id`, `metrics`, `guideline_ref`; overlay 1280×720 khoanh đúng vùng sai.
- **Ba mặt tiền, một engine:** Web App 3 vai (QC · Annotation · Lead), CLI cho CI, MCP server cho Hermes Agent.
- **Read-Only tuyệt đối:** không sửa ảnh/nhãn, không đẩy annotation ngược lên CVAT; duyệt cảnh báo ghi riêng ở `reports/reviewed_warnings.json`.

## Cổng ra

| Mã thoát | Gate | Điều kiện |
| :---: | :--- | :--- |
| `0` | `RELEASE` | Không `ERROR`, `WARNING` chưa duyệt `< 10%` frame |
| `10` | `HOLD` | Không `ERROR` nhưng `WARNING` chưa duyệt `>= 10%` |
| `20` | `REWORK` | Còn ít nhất 1 `ERROR` |
| `1` | `RUNTIME_ERROR` | Sai tham số hoặc không đọc được đầu vào |

Ngưỡng nằm trong [`configs/qc_config.yaml`](./configs/qc_config.yaml) — BBox nhỏ nhất `8×8` px, IoU trùng `0,90`, mask–box lệch cạnh `> 12` px; luật route ca khó ở [`configs/triage.yaml`](./configs/triage.yaml).

## Profile dữ liệu

| Profile | Nội dung |
| :--- | :--- |
| `cvat_bbox_polygon_polyline` | 10 class BBox + 2 polygon + 8 polyline `lane/*`. **Luồng chủ lực.** |
| `cvat_semantic_seg` | 19 class kèm `color_map_hex`; chồng lấn theo `z_order`, pixel bỏ sót, trùng instance. |
| `bdd100k` | `det_20`, `poly2d` (Bezier `C`), bitmask RGBA; đối chiếu `MASK_BBOX_MISALIGNED`. |
| `bdd100k_ins_seg_pilot` | Biến thể pilot: bỏ kiểm thuộc tính vì `ins_seg` không cung cấp. |

## Chạy thử

```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1   # Linux/macOS: python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_demo.py                          # http://127.0.0.1:8000
```

Trong app: chọn vai **QC** → **Bộ dữ liệu & Presets** → **Tải dữ liệu của tôi** → thả ZIP/XML (bộ mẫu có sẵn ở `tests/fixtures/demo_sample/`) → **CHẠY QC**. PostgreSQL là tùy chọn: không đặt `DATABASE_URL` thì dữ liệu lưu bằng JSON cục bộ.

## Giao diện

Tổng quan sau một lượt quét: Gate, mật độ lỗi và phân bố theo quy tắc.

![Tổng quan QC](./docs/images/qc-overview.png)

Soi lỗi: overlay khoanh vùng sai, metrics, và payload Issue dán thẳng vào CVAT.

![Soi lỗi](./docs/images/qc-inspector.png)

- `/?role=QC` — quét batch/frame, đọc Gate, soi overlay, duyệt `WARNING`, chuyển ca khó.
- `/?role=Annotation` — nhận `SELF_FIX`, lấy tọa độ + payload CVAT Issue, quét thử job CVAT.
- `/?role=Lead` — Adjudication Inbox, tra tiền lệ, chốt `VALID` / `INVALID` / `NEEDS_CHANGE`.

Song ngữ VN/EN, Light/OLED Dark. Copilot dùng `HERMES_LLM_*` và tự fallback tất định khi không có LLM.

## CLI cho CI

```bash
export PYTHONPATH=src        # PowerShell: $env:PYTHONPATH = "src"
python -m qc_engine.cli --input annotations.xml --images images/ \
  --format cvat_xml --profile cvat_bbox_polygon_polyline --out reports/
```

Cờ khác: `--ins-seg-dir` (mask BDD100K), `--config`, `--reviewed` (tính lại Gate sau khi duyệt cảnh báo).

## Độ chính xác

Đối chiếu với kiểm thủ công trên 31 frame thật ([báo cáo](./docs/BASELINE_VS_T022_REPORT.md)):

| Precision | Recall | F1 | Tốc độ | So với kiểm tay |
| :---: | :---: | :---: | :---: | :---: |
| `95,65%` | `88,00%` | `91,67%` | `2,87 ms/frame` | nhanh `3,35×` |

```bash
pytest      # 34 tệp: rule, parser, API, UI assets, E2E, DB, MCP
```

## Cấu trúc

```text
app/            FastAPI (orca_server.py), db/, web/ (index, app.js, role-workspaces, landing)
src/qc_engine/  engine, parsers/, rules/, reporter, cli, mcp_server, hermes_copilot
configs/        qc_config.yaml, triage.yaml, baseline_protocol.yaml
migrations/     schema PostgreSQL (alembic)
scripts/        run_demo, create_demo_sample, compare_baselines, select_bdd100k_subset
deploy/zcloud/  t022.service, nginx-t022.conf
tests/          34 tệp test + perf (Locust)
docs/           demo, pilot runbook, baseline report, UI changelog
```

## Tài liệu

- [`PROJECT_REQUIREMENTS.md`](./PROJECT_REQUIREMENTS.md) — đặc tả `FR-00`…`FR-11`, NFR, pilot.
- [`PRODUCT.md`](./PRODUCT.md) · [`DESIGN.md`](./DESIGN.md) — hồ sơ sản phẩm và hệ thống thiết kế UI.
- [`docs/DEMO_SCRIPT_4MIN.md`](./docs/DEMO_SCRIPT_4MIN.md) — kịch bản demo 4 phút.
- [`docs/BDD100K_PILOT_RUNBOOK.md`](./docs/BDD100K_PILOT_RUNBOOK.md) — pilot 300 ảnh và sinh báo cáo.
- [`docs/HERMES_AGENT_GUIDE.md`](./docs/HERMES_AGENT_GUIDE.md) — cài MCP + Skill `t022-autoqc`.

## Triển khai

- **PostgreSQL:** đặt `DATABASE_URL` rồi `python -m alembic upgrade head` (10 bảng).
- **Render:** [`render.yaml`](./render.yaml) — health check `/api/config`, `ORCA_UPLOAD_ONLY=1`.
- **ZCloud VPS:** [`DEPLOYMENT_ZCLOUD.md`](./DEPLOYMENT_ZCLOUD.md) — systemd, nginx, secret ở `/etc/t022/t022.env`; cutover/rollback ở [`DEPLOYMENT.md`](./DEPLOYMENT.md).

## Giới hạn

- Không huấn luyện model AI; "repair preview" chỉ để xem, sửa thật diễn ra trên CVAT.
- `COCO` và `FR-11` ở `P2`; tab `Consistency` chưa nối backend.
- Pilot BDD100K dùng BBox suy từ polygon (proxy) — không dùng để kết luận recall BBox.
