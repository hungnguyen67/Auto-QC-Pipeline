# Hướng dẫn Tích hợp & Vận hành Hermes Agent cho T022 Auto-QC

## 1. Kiến trúc phân vai

- **T022 QC Engine (`src/qc_engine/mcp_server.py`):** Thực thi kiểm định hình học, taxonomy, thuộc tính và tính cổng `REWORK` / `HOLD` / `RELEASE` tất định 100%, **Read-Only** tuyệt đối (không sửa file ảnh/nhãn gốc) và sandbox đường dẫn.
- **Hermes Agent (`NousResearch/hermes-agent`):** Tầng hội thoại, giải thích lỗi theo Guideline Cohort 5A / BDD100K, soạn nội dung mở CVAT Issue, ghi nhớ mẫu lỗi lặp lại và kết nối Telegram/Discord Gateway.

---

## 2. Cài đặt nhanh (Linux / macOS / WSL2 / Windows)

### Bước 1: Cài Hermes Agent (nếu chưa có)
```bash
# Linux / macOS / WSL2
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
source ~/.bashrc
```

### Bước 2: Đăng ký T022 MCP Server & Skill `t022-autoqc` + Kết nối LLM

#### Phương án A — Kết nối LocalAI chạy trên máy khác trong mạng LAN (hoặc cùng máy)
Trên **máy chạy LocalAI**, đảm bảo LocalAI lắng nghe trên tất cả card mạng (`0.0.0.0`) và mở cổng tường lửa (tránh trùng cổng `8080` nếu CVAT Local đang chạy cùng máy):
```bash
# Ví dụ chạy LocalAI bằng Docker trên máy LAN (IP ví dụ: 192.168.1.50, cổng 8081)
docker run -d --name localai -p 0.0.0.0:8081:8080 \
  -e API_KEY="my-localai-key" \
  localai/localai:latest
```

Trên **máy local chứa repo T022**, chạy 1 lệnh kiểm tra kết nối (`--test-llm`) và ghi cấu hình vào `~/.hermes/config.yaml` (tự tạo bản sao lưu `config.yaml.bak`):
```bash
.venv/bin/python scripts/setup_hermes_agent.py \
  --provider-url http://192.168.1.50:8081/v1 \
  --model <ten-model-tren-localai> \
  --api-key "my-localai-key" \
  --context-length 32768 \
  --test-llm
```
*(Nếu LocalAI chạy không cần API key, bỏ `--api-key` — script tự đặt giá trị `"local"`. Nếu LocalAI chạy ngay trên máy hiện tại, thay URL thành `http://127.0.0.1:8081/v1`.)*

#### Phương án B — Dùng API Key (OpenRouter / OpenAI / Endpoint tương thích OpenAI)
```bash
export HERMES_API_KEY="sk-..."

.venv/bin/python scripts/setup_hermes_agent.py \
  --provider-url https://openrouter.ai/api/v1 \
  --model openai/gpt-4o-mini \
  --provider-name "OpenRouter" \
  --test-llm
```

#### Chỉ cài MCP + Skill (không đụng cấu hình model hiện tại của Hermes)
```bash
.venv/bin/python scripts/setup_hermes_agent.py --dry-run   # Xem trước
.venv/bin/python scripts/setup_hermes_agent.py             # Ghi thật
```

---

## 3. Kịch bản sử dụng trong `hermes`

Mở `hermes` và gọi kỹ năng `/t022-autoqc`:

1. **Annotator tự kiểm trước khi nộp job:**
   > `/t022-autoqc Chạy QC trên preset demo_a_sample, tóm tắt Gate và liệt kê 3 lỗi ERROR cần sửa đầu tiên trên CVAT.`
2. **Soạn nội dung mở CVAT Issue:**
   > `Kiểm tra chi tiết lỗi số 0 bằng t022_inspect_finding và soạn mẫu Issue tiếng Việt kèm tọa độ để tôi dán vào CVAT.`
3. **Duyệt `WARNING` để thoát `HOLD` (không sửa file gốc):**
   > `Xác nhận cảnh báo index 4 với lý do "Xe bị che khuất hợp lệ theo guideline" và kiểm tra lại Gate.`
4. **Kết hợp Telegram / Discord Gateway:**
   Chạy `hermes gateway` trên máy local/VPS để cả nhóm Cohort 5A nhắn tin hỏi trạng thái QC và nhận cảnh báo `REWORK`/`HOLD` ngay trên Telegram/Discord.

---

## 4. Lưu ý kỹ thuật khi dùng với LocalAI
- **Model cần hỗ trợ Function / Tool Calling:** Vì Hermes gọi 4 tool MCP (`t022_list_profiles`, `t022_run_qc`, `t022_inspect_finding`, `t022_acknowledge_warning`), nên chọn các model hỗ trợ tool calling tốt trên LocalAI (VD: `Qwen2.5-7B/14B-Instruct`, `Llama-3.1-8B-Instruct`, `Hermes-3`).
- **Mở rộng thư mục dữ liệu sandbox:** Mặc định MCP chỉ cho đọc `tests/fixtures/` và `private/`. Nếu muốn Hermes đọc thêm thư mục export CVAT cục bộ, truyền `--extra-data-roots /duong/dan/thu/muc/export` khi chạy `setup_hermes_agent.py`.
