// T022 Auto-QC — Lazy-Loaded Inspect View Module (Tabs, Findings List, Inspector Dock, Clipboard)
export function createInspectView(ctx) {
  const {
    $,
    state,
    t,
    escapeHtml,
    warningKey,
    showToast,
    selectError,
    selectCleanFrame,
    getActiveCaseIdForError,
    loadPrecedentsForError,
    syncInspectorCaseForError,
  } = ctx;

function renderViewportTabs() {
  const container = $("viewport-tabs");
  if (!container) return;
  if (!state.frameList.length) {
    container.innerHTML = `<span class="tab-placeholder">${t("no_frames")}</span>`;
    return;
  }

  container.innerHTML = state.frameList
    .map((f) => {
      const isActive = f.frame_id === state.activeFrameId;
      return `<button type="button" class="viewport-tab${isActive ? " is-active" : ""}" role="tab" aria-selected="${isActive ? "true" : "false"}" data-frame-id="${escapeHtml(f.frame_id)}">${escapeHtml(f.frame_id)}</button>`;
    })
    .join("");

  container.querySelectorAll(".viewport-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const frameId = btn.getAttribute("data-frame-id");
      if (!frameId) return;
      const matchingErrorIdx = state.filteredIndices.find(
        (idx) => state.errors[idx] && state.errors[idx].frame_id === frameId
      );
      if (matchingErrorIdx !== undefined) {
        selectError(matchingErrorIdx);
      } else {
        selectCleanFrame(frameId);
      }
    });
  });
}


function renderProblemsList() {
  const list = $("problems-list");
  const empty = $("problems-empty");
  const countEl = $("problems-count");
  if (!list || !empty) return;

  if (countEl) {
    countEl.textContent = String(state.filteredIndices.length);
  }

  if (state.filteredIndices.length === 0) {
    list.innerHTML = "";
    empty.classList.remove("is-hidden");
    const sub = empty.querySelector(".empty-sub");
    if (sub) {
      sub.textContent =
        state.errors.length === 0
          ? "0 QC findings (RELEASE). Clean frames are ready for inspection."
          : "No QC findings match the current filter.";
    }
    return;
  }

  empty.classList.add("is-hidden");
  const body = list.closest(".problems-body");
  const savedScrollTop = body ? body.scrollTop : 0;

  list.innerHTML = state.filteredIndices
    .map((origIdx) => {
      const err = state.errors[origIdx];
      const isSelected = origIdx === state.selectedErrorIndex;
      const isAcked = Boolean(state.reviewedWarnings[warningKey(err)]);
      const sevClass = err.severity === "ERROR" ? "sev-error" : isAcked ? "sev-ack" : "sev-warning";
      const sevText = isAcked ? "ACK" : err.severity === "ERROR" ? "ERR" : "WARN";

      return (
        `<div class="problem-row${isSelected ? " is-selected" : ""}" role="option" aria-selected="${isSelected ? "true" : "false"}" tabindex="0" ` +
        `data-error-index="${origIdx}">` +
        `<span class="sev-pill ${sevClass}">${escapeHtml(sevText)}</span>` +
        `<span class="problem-cell mono" title="${escapeHtml(err.error_type)}">${escapeHtml(err.error_type)}</span>` +
        `<span class="problem-cell mono" title="${escapeHtml(err.frame_id)}">${escapeHtml(err.frame_id)}</span>` +
        `<span class="problem-msg" title="${escapeHtml(err.message)}">${escapeHtml(err.class_name)} — ${escapeHtml(err.message)}</span>` +
        `</div>`
      );
    })
    .join("");

  if (body) {
    body.scrollTop = savedScrollTop;
  }

  list.querySelectorAll(".problem-row").forEach((row) => {
    const activate = () => {
      const idx = Number(row.getAttribute("data-error-index"));
      if (Number.isInteger(idx)) selectError(idx);
    };
    row.addEventListener("click", activate);
    row.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        activate();
      }
    });
  });
}

function formatIssuePayload(err, mode) {
  const frameErrors = state.errors.filter((e) => e.frame_id === err.frame_id);
  if (mode === "json") {
    return JSON.stringify(
      {
        frame_id: err.frame_id,
        annotation_id: err.annotation_id,
        class_name: err.class_name,
        error_type: err.error_type,
        severity: err.severity,
        cvat_issue_type: err.cvat_issue_type,
        guideline_ref: err.guideline_ref,
        message: err.message,
        frame_finding_count: frameErrors.length,
      },
      null,
      2
    );
  }

  const lines = [
    `[Auto-QC] ${err.severity} - ${err.error_type}`,
    `Frame: ${err.frame_id} | Annotation: ${err.annotation_id} | Class: ${err.class_name}`,
    `CVAT Issue Type: ${err.cvat_issue_type || "UNCERTAIN_BOUNDARY"}`,
    `Guideline: ${err.guideline_ref || "--"}`,
    `Detail: ${err.message}`,
  ];
  if (frameErrors.length > 1) {
    lines.push("", `All findings on frame ${err.frame_id} (${frameErrors.length}):`);
    for (const fe of frameErrors) {
      lines.push(`- [${fe.severity}] ${fe.error_type} (${fe.annotation_id}): ${fe.message}`);
    }
  }
  return lines.join("\n");
}

function renderInspector() {
  const empty = $("inspector-empty");
  const content = $("inspector-content");
  const reviewBox = $("warning-review-box");
  const reasonInput = $("input-review-reason");
  const codeBox = $("issue-code-box");
  const modeSelect = $("issue-copy-mode");
  if (!empty || !content) return;

  if (state.selectedErrorIndex === null || !state.errors[state.selectedErrorIndex]) {
    empty.classList.remove("is-hidden");
    content.classList.add("is-hidden");
    if (reasonInput) reasonInput.value = "";
    return;
  }

  const err = state.errors[state.selectedErrorIndex];
  empty.classList.add("is-hidden");
  content.classList.remove("is-hidden");

  let detailsBox = $("inspector-details");
  if (!detailsBox) {
    detailsBox = document.createElement("div");
    detailsBox.id = "inspector-details";
    detailsBox.className = "review-box";
    content.prepend(detailsBox);
  }

  const metricsStr = err.metrics ? JSON.stringify(err.metrics) : "{}";
  detailsBox.innerHTML =
    `<div class="review-header"><span class="inspector-rule-code mono">${escapeHtml(err.error_type)}</span>` +
    `<span class="sev-pill ${err.severity === "ERROR" ? "sev-error" : "sev-warning"}">${escapeHtml(err.severity)}</span></div>` +
    `<div class="inspector-meta-grid">` +
    `<span class="inspector-meta-key">${escapeHtml(t("lbl_frame"))}</span><span class="mono">${escapeHtml(err.frame_id)}</span>` +
    `<span class="inspector-meta-key">${escapeHtml(t("lbl_object"))}</span><span class="mono">${escapeHtml(err.annotation_id)} · ${escapeHtml(err.class_name)}</span>` +
    `<span class="inspector-meta-key">${escapeHtml(t("lbl_rule"))}</span><span>${escapeHtml(err.guideline_ref || err.cvat_issue_type || "--")}</span>` +
    `</div>` +
    `<div class="inspector-msg">${escapeHtml(err.message)}</div>` +
    `<details class="inspector-metrics-details"><summary>${escapeHtml(t("lbl_metrics"))}</summary><pre class="code-box mono">${escapeHtml(metricsStr)}</pre></details>`;

  if (reviewBox) {
    if (err.severity === "WARNING") {
      reviewBox.classList.remove("is-hidden");
      const existing = state.reviewedWarnings[warningKey(err)];
      const isAcked = Boolean(existing);
      if (reasonInput) {
        reasonInput.value = existing?.reason || "";
      }
      const ackBtn = $("btn-ack-warning");
      const unackBtn = $("btn-unack-warning");
      if (ackBtn) {
        ackBtn.classList.toggle("btn-primary", !isAcked);
        ackBtn.classList.toggle("btn-outline", isAcked);
        ackBtn.textContent = isAcked ? (state.lang === "vi" ? "Cập nhật ghi chú" : "Update note") : t("btn_ack");
      }
      if (unackBtn) {
        unackBtn.disabled = !isAcked;
        unackBtn.classList.toggle("is-hidden", !isAcked);
      }
    } else {
      reviewBox.classList.add("is-hidden");
      if (reasonInput) reasonInput.value = "";
    }
  }

  if (codeBox) {
    const mode = modeSelect?.value || "json";
    codeBox.textContent = formatIssuePayload(err, mode);
  }

  const laneChip = $("lane-chip");
  const lane = err.lane || "SELF_FIX";
  if (laneChip) {
    laneChip.textContent = lane;
    laneChip.classList.remove("lane-modeling", "lane-lead");
    if (lane === "ASK_MODELING") laneChip.classList.add("lane-modeling");
    else if (lane === "ASK_LEAD") laneChip.classList.add("lane-lead");
  }
  const escDisclosure = $("case-escalation-disclosure");
  if (escDisclosure) {
    const hasOpenCase = Boolean(getActiveCaseIdForError(err));
    escDisclosure.open = hasOpenCase;
  }
  loadPrecedentsForError(err);
  syncInspectorCaseForError(err);

  const openCvatBtn = $("btn-open-cvat-frame");
  if (openCvatBtn) {
    const activeFrameId = state.activeFrameId || err.frame_id;
    const rawUrl = activeFrameId ? state.cvatContext?.frame_urls?.[activeFrameId] : null;
    let safeHref = "";
    if (typeof rawUrl === "string" && rawUrl) {
      try {
        const parsed = new URL(rawUrl);
        if (parsed.protocol === "http:" || parsed.protocol === "https:") {
          safeHref = parsed.href;
        }
      } catch (_) {
        safeHref = "";
      }
    }
    if (safeHref) {
      openCvatBtn.href = safeHref;
      openCvatBtn.classList.remove("is-hidden");
    } else {
      openCvatBtn.removeAttribute("href");
      openCvatBtn.classList.add("is-hidden");
    }
  }
}


async function copyIssuePayload() {
  const codeBox = $("issue-code-box");
  if (!codeBox || !codeBox.textContent) return;
  const text = codeBox.textContent;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    showToast(state.lang === "vi" ? "Đã sao chép Issue vào clipboard." : "Issue payload copied to clipboard.", "info");
  } catch (_) {
    const disc = codeBox.closest("details");
    if (disc) disc.open = true;
    try {
      const range = document.createRange();
      range.selectNodeContents(codeBox);
      const sel = window.getSelection();
      if (sel) {
        sel.removeAllRanges();
        sel.addRange(range);
      }
    } catch (_) {
      // ignore selection error
    }
    showToast(t("toast_copy_fail"), "error");
  }
}


  return {
    renderViewportTabs,
    renderProblemsList,
    formatIssuePayload,
    renderInspector,
    copyIssuePayload,
  };
}
