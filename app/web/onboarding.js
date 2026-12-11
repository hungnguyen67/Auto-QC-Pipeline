const steps = [
  {
    label: "Bắt đầu", kicker: "01 / MỤC TIÊU", title: "Tạo một lượt QC trước khi nộp nhãn",
    copy: "Auto-QC rà soát bộ nhãn BDD100K để tìm lỗi hình học và lỗi thuộc tính, sau đó trả kết quả theo frame và ID annotation để nhóm xử lý.",
    detail: `<ul><li>QC thủ công: người kiểm tra tự rà nhãn và ghi nhận lỗi.</li><li>QC tự động: hệ thống quét các rule nhất quán trên cả lô.</li><li>Review lại: QC xác nhận cảnh báo; nhóm sửa và chạy lại nếu cần.</li></ul><div class="qc-guide-callout">Mục tiêu là đưa lỗi dễ phát hiện ra trước vòng review chéo, đồng thời giữ quyết định cuối ở người QC.</div>`
  },
  {
    label: "Chọn vai trò", kicker: "02 / PHÂN CÔNG", title: "Chọn vai trò bạn đang làm",
    copy: "Mỗi vai trò vào đúng phần việc của mình. QC là luồng chính để tạo và review kết quả Auto-QC.",
    detail: `<div class="qc-guide-role-grid"><button class="qc-guide-choice" data-role="QC" aria-pressed="true"><strong>QC · Vai trò chính</strong><span>Thiết lập lượt chạy, soi lỗi, duyệt cảnh báo và xuất báo cáo.</span></button><button class="qc-guide-choice" data-role="Annotation" aria-pressed="false"><strong>Annotation</strong><span>Kết nối CVAT, xem feedback và sửa nhãn được trả về.</span></button><button class="qc-guide-choice" data-role="Lead" aria-pressed="false"><strong>Lead</strong><span>Theo dõi ca khó, thống nhất guideline và chốt bất đồng.</span></button></div>`
  },
  {
    label: "Chọn loại nhãn", kicker: "03 / PHẠM VI QC", title: "Chọn loại annotation cần kiểm tra",
    copy: "Hồ sơ QC phải khớp với loại nhãn trong lượt dữ liệu. Có thể chạy riêng từng loại hoặc kiểm tra cả hai khi dữ liệu có đủ.",
    detail: `<div class="qc-guide-type-grid"><button class="qc-guide-choice" data-modality="bbox" aria-pressed="false"><strong>BBox</strong><span>Hộp nằm ngoài ảnh, quá nhỏ hoặc trùng class.</span></button><button class="qc-guide-choice" data-modality="segmentation" aria-pressed="true"><strong>Segmentation</strong><span>Polygon tự cắt, mask lệch box và tính hợp lệ của mask.</span></button><button class="qc-guide-choice" data-modality="both" aria-pressed="false"><strong>BBox + Seg</strong><span>Chạy hai nhóm rule trên dữ liệu có cả hai dạng nhãn.</span></button></div><div class="qc-guide-callout">Chọn theo dữ liệu thực tế của job; không suy ra rằng một bộ segmentation có sẵn bbox gốc.</div>`
  },
  {
    label: "Chọn dữ liệu", kicker: "04 / ĐẦU VÀO", title: "Chọn pilot BDD100K hoặc tải dữ liệu nhóm",
    copy: "Bắt đầu với bộ BDD100K pilot đã được chuẩn bị trong ứng dụng. Nếu nhóm có bộ riêng, Annotation hoặc QC có thể chọn thư mục ảnh và file annotation tương ứng.",
    detail: `<ul><li>Kiểm tra định dạng annotation và ánh xạ tên ảnh trước khi chạy.</li><li>Chọn hồ sơ QC đúng với BBox, Segmentation hoặc cả hai.</li><li>Với bộ segmentation, chỉ bật rule bbox nếu bộ dữ liệu có bbox thật đi kèm.</li></ul><div class="qc-guide-callout">Dữ liệu pilot hiện tập trung vào segmentation BDD100K. Profile cũ dùng để smoke test không đại diện cho một bộ bbox BDD100K riêng.</div>`
  },
  {
    label: "Áp dụng guideline", kicker: "05 / QUY TẮC", title: "Thống nhất guideline trước khi quét",
    copy: "Lead thống nhất tiêu chí xử lý với QC và Annotation. QC chọn các rule phù hợp, ngưỡng và thuộc tính bắt buộc cho lượt làm.",
    detail: `<ul><li>BBox: ngoài ảnh, kích thước quá nhỏ, box trùng cùng class.</li><li>Segmentation: polygon tự cắt, mask lệch box hoặc mask không hợp lệ.</li><li>Thuộc tính: thiếu trường bắt buộc như occluded hoặc truncated khi guideline yêu cầu.</li></ul><div class="qc-guide-callout">Không áp dụng rule của một loại nhãn lên dữ liệu không có loại nhãn đó.</div>`
  },
  {
    label: "Chạy và review", kicker: "06 / VÒNG QC", title: "Chạy Auto-QC, xác nhận rồi sửa lỗi",
    copy: "QC chạy kiểm tra trên lô. Mỗi cảnh báo dẫn tới frame và ID cụ thể; QC xác nhận lỗi, loại cảnh báo sai và chuyển feedback cho Annotation.",
    detail: `<ul><li>QC xem danh sách lỗi và các ca khó cần người quyết định.</li><li>Annotation sửa nhãn trong công cụ gốc rồi gửi lại phiên bản cập nhật.</li><li>QC chạy lại để kiểm tra lỗi đã được xử lý và chốt kết quả.</li></ul><div class="qc-guide-callout">Auto-QC chỉ tạo phát hiện và báo cáo; không tự sửa file nhãn gốc hoặc tải thay đổi lên CVAT.</div>`
  },
  {
    label: "Báo cáo kết quả", kicker: "07 / ĐẦU RA", title: "Đóng lượt QC bằng báo cáo có thể truy vết",
    copy: "Xuất kết quả theo frame, annotation ID, rule và mức độ để nhóm sửa lỗi và trao đổi cùng một bằng chứng.",
    detail: `<ul><li>QC ghi nhận số vòng bị trả lại trên từng job.</li><li>So sánh tỷ lệ lỗi được phát hiện trước review chéo.</li><li>Đo thời gian QC thủ công và thời gian dùng Auto-QC + review lại.</li></ul><div class="qc-guide-callout">Chỉ kết luận baseline → pilot khi đã có log thời gian, lượt trả job và nhãn đối chiếu đủ tin cậy.</div>`
  }
];

const guide = document.getElementById("qc-guide");
if (guide) {
  const title = document.getElementById("qc-guide-title");
  const copy = document.getElementById("qc-guide-copy");
  const kicker = document.getElementById("qc-guide-kicker");
  const detail = document.getElementById("qc-guide-detail");
  const rail = document.getElementById("qc-guide-steps");
  const progress = document.getElementById("qc-guide-progress");
  const count = document.getElementById("qc-guide-count");
  const next = document.getElementById("qc-guide-next");
  const back = document.getElementById("qc-guide-back");
  let index = 0;
  let selectedRole = "QC";
  let selectedModality = "segmentation";

  const railButtons = steps.map((step, i) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "qc-guide-step";
    button.innerHTML = `<b>${String(i + 1).padStart(2, "0")}</b><span>${step.label}</span>`;
    button.addEventListener("click", () => { index = i; render(); });
    rail.append(button);
    return button;
  });

  function render() {
    const step = steps[index];
    kicker.textContent = step.kicker;
    title.textContent = step.title;
    copy.textContent = step.copy;
    detail.innerHTML = step.detail;
    count.textContent = `${String(index + 1).padStart(2, "0")} / ${String(steps.length).padStart(2, "0")}`;
    progress.style.width = `${((index + 1) / steps.length) * 100}%`;
    back.disabled = index === 0;
    back.style.visibility = index === 0 ? "hidden" : "visible";
    next.innerHTML = index === steps.length - 1 ? `Vào khu vực ${selectedRole} <span aria-hidden="true">→</span>` : `Tiếp theo <span aria-hidden="true">→</span>`;
    railButtons.forEach((button, i) => {
      button.classList.toggle("is-current", i === index);
      button.classList.toggle("is-done", i < index);
      button.setAttribute("aria-current", i === index ? "step" : "false");
    });
    detail.querySelectorAll("[data-role]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.role === selectedRole));
      button.addEventListener("click", () => { selectedRole = button.dataset.role; render(); });
    });
    detail.querySelectorAll("[data-modality]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.modality === selectedModality));
      button.addEventListener("click", () => { selectedModality = button.dataset.modality; render(); });
    });
  }

  function openGuide() {
    index = 0;
    render();
    guide.hidden = false;
    document.body.classList.add("qc-guide-open");
    document.getElementById("qc-guide-skip")?.focus();
    guide.querySelector("[data-guide-skip]")?.focus();
  }
  function closeGuide() {
    guide.hidden = true;
    document.body.classList.remove("qc-guide-open");
    try { localStorage.setItem("t022-qc-guide-v1", "done"); } catch (_) {}
  }

  next.addEventListener("click", () => {
    if (index < steps.length - 1) { index += 1; render(); return; }
    try { localStorage.setItem("t022-qc-guide-v1", "done"); } catch (_) {}
    location.assign(`/?role=${encodeURIComponent(selectedRole)}`);
  });
  back.addEventListener("click", () => { if (index > 0) { index -= 1; render(); } });
  guide.querySelectorAll("[data-guide-skip]").forEach((button) => button.addEventListener("click", closeGuide));
  document.querySelectorAll("[data-open-qc-guide]").forEach((button) => button.addEventListener("click", openGuide));
  document.addEventListener("keydown", (event) => {
    if (guide.hidden) return;
    if (event.key === "Escape") closeGuide();
    if (event.key === "ArrowRight" && index < steps.length - 1) { index += 1; render(); }
    if (event.key === "ArrowLeft" && index > 0) { index -= 1; render(); }
  });

  const params = new URLSearchParams(location.search);
  let seen = false;
  try { seen = localStorage.getItem("t022-qc-guide-v1") === "done"; } catch (_) {}
  if (location.pathname === "/" && !params.has("role") && !seen) openGuide();
}
