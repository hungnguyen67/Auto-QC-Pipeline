# Kịch bản Demo 4 phút: Vòng lặp "Ca khó" (Minh – Lan – Hưng – Dũng)

## 1. Bối cảnh & Câu chuyện người dùng

**Nhân vật:** Minh (Annotator), Lan (QC Reviewer), Hưng (Lead), Dũng (Modeling).

### Trước (quy trình thủ công)
1. Minh gán nhãn một xe tải bị cột điện che, tách thành 2 polygon. Không chắc hợp lệ nhưng vẫn nộp.
2. Lan duyệt nhanh, thấy lạ nhưng không dám chốt; chụp màn hình gửi Hưng qua chat: "frame nào đó, có cái xe tải".
3. Hưng hỏi lại "frame nào, object nào?" rồi chuyển tiếp sang Dũng. Hai ngày sau mới có câu trả lời nằm trôi trong đoạn chat.
4. Tuần sau một bạn khác gặp đúng ca tương tự lại hỏi lại từ đầu. Job bị trả 2 vòng; không ai biết ai đã chốt và chốt khi nào.

### Sau (với Auto-QC + Vòng lặp Ca khó)
1. **Phút 0:00 – 1:00 (Phát hiện & Phân luồng):** Trước khi nộp, Minh chạy Auto-QC. Lỗi tự sửa được gắn luồng `SELF_FIX`; ca xe tải gắn luồng `ASK_MODELING`. Nếu đã có phán quyết tương tự, `#precedent-banner` hiện ngay: *"1 ca tương tự đã được chốt..."* — Minh không cần hỏi lại.
2. **Phút 1:00 – 2:00 (Mở Case Card & Thảo luận nội bộ):** Nếu chưa có tiền lệ, Minh nhập câu hỏi và bấm **Hỏi ý kiến** (`POST /api/cases`). Hệ thống tạo `case_id` duy nhất (idempotent) kèm ngữ cảnh frame, object, quy tắc, và mở luồng thảo luận nội bộ (`POST /api/cases/{case_id}/messages`).
3. **Phút 2:00 – 3:00 (Chốt phán quyết có trách nhiệm):** Dũng (Modeling) hoặc Hưng (Lead) xem hộp thư ca khó và chốt phán quyết (`VALID` / `INVALID` / `NEEDS_CHANGE`) kèm giải thích (`POST /api/cases/{case_id}/ruling`). Nhật ký kiểm toán ghi nhận tên, vai trò, thời điểm; `gate_decision` của phiên QC vẫn giữ nguyên tính tất định.
4. **Phút 3:00 – 4:00 (Tiền lệ & Chỉ số quy trình):** Lần sau gặp đúng `(error_type, class_name)` đó, tiền lệ tự động hiện trong Inspector. Hưng mở thẻ `#process-metrics` (`/api/process-metrics`) để theo dõi thời gian chốt ca trung vị và tỷ lệ ca có tiền lệ.

---

## 2. Giao thức đo Pilot & Bảng chỉ số

> **Lưu ý trung thực số liệu:** Các ô số liệu pilot bên dưới để trống để **điền sau khi đo** trên batch thực tế; không dùng số liệu ước lượng làm số liệu đo được.

| Chỉ số | Nguồn đo | Trước Pilot (Baseline) | Sau Pilot (Auto-QC + Escalation) |
| :--- | :--- | :--- | :--- |
| Số vòng trả / job (Return rounds/job) | Nhật ký giao nhận job CVAT | *điền sau khi đo* | *điền sau khi đo* |
| % lỗi bắt trước cross-review | Đối chiếu Auto-QC vs cross-review | *điền sau khi đo* | *điền sau khi đo* |
| Thời gian chốt ca trung vị (phút) | `median_time_to_ruling_min` (`/api/process-metrics`) | *điền sau khi đo* | *điền sau khi đo* |
| Tỷ lệ ca có tiền lệ (`precedent_hit_rate`) | `/api/process-metrics` | *điền sau khi đo* | *điền sau khi đo* |
| Số lượng ca theo luồng (`cases_by_lane`) | `/api/process-metrics` | *điền sau khi đo* | *điền sau khi đo* |

---

## 3. Hỏi – Đáp nhanh với Ban giám khảo

| Câu hỏi | Trả lời |
| :--- | :--- |
| Sao không chat bình thường? | Chat mất ngữ cảnh và không tái sử dụng. Case Card đủ ngữ cảnh, phán quyết thành tiền lệ tìm được. |
| Có thay AI/con người không? | Không. Máy kiểm quy tắc tất định, người kiểm ý nghĩa; hệ thống chỉ rút ngắn đường đi của ca khó. |
| Phán quyết có làm lọt lỗi không? | Không. `gate_decision` vẫn do quy tắc tất định quyết định; phán quyết chỉ mang tính tư vấn. |
| Đo hiệu quả bằng gì? | Số vòng trả/job, % lỗi bắt trước cross-review + thời gian chốt ca trung vị, tỷ lệ ca có tiền lệ. |
