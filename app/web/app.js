/**
 * T022 ORCA — Interactive Auto-QC Web IDE Client
 * Zero-dependency ES6 module binding index.html landmarks to app/orca_server.py.
 */

const state = {
  sessionId: null,
  config: null,
  presets: [],
  activePresetId: "",
  useDemo: true,
  uploadedFile: null,
  profile: "",
  datasetFormat: "cvat_xml",
  configSha256: "",
  gateDecision: "IDLE",
  summary: {},
  errors: [],
  filteredIndices: [],
  selectedErrorIndex: null,
  activeFrameId: null,
  frameList: [],
  consistencyStats: [],
  reviewedWarnings: {},
  latencyMs: null,
  zoom: 1.0,
  panX: 0,
  panY: 0,
  isDragging: false,
  dragStartX: 0,
  dragStartY: 0,
  panStartX: 0,
  panStartY: 0,
  overlaySeq: 0,
};

function $(id) {
  return document.getElementById(id);
}

/**
 * Escape HTML special characters for strict XSS safety.
 * @param {unknown} value
 * @returns {string}
 */
export function escapeHtml(value) {
  if (value === null || value === undefined) {
    return "";
  }
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function warningKey(err) {
  return `${err.frame_id}|${err.annotation_id}|${err.error_type}`;
}

function showToast(message, kind = "info") {
  const container = $("toast-container");
  if (!container) return;
  const toast = document.createElement("div");
  toast.className = `toast toast-${kind}`;
  toast.textContent = message;
  container.appendChild(toast);
  window.setTimeout(() => {
    toast.style.opacity = "0";
    window.setTimeout(() => toast.remove(), 180);
  }, 3000);
}

function updateGateAndTelemetry() {
  const badge = $("gate-badge");
  if (badge) {
    const decision = String(state.gateDecision || "IDLE").toUpperCase();
    badge.textContent = decision;
    badge.className = "gate-badge";
    if (decision === "RELEASE") {
      badge.classList.add("gate-release");
    } else if (decision === "HOLD") {
      badge.classList.add("gate-hold");
    } else if (decision === "REWORK") {
      badge.classList.add("gate-rework");
    } else {
      badge.classList.add("gate-idle");
    }
  }

  const totalFrames = state.summary?.total_frames ?? state.frameList.length ?? 0;
  const totalAnnotations = state.summary?.total_annotations ?? 0;
  const errCount = state.errors.filter((e) => e.severity === "ERROR").length;
  const unreviewedWarnCount = state.errors.filter(
    (e) => e.severity === "WARNING" && !state.reviewedWarnings[warningKey(e)]
  ).length;

  const strip = $("telemetry-strip");
  if (strip) {
    const setTele = (key, val) => {
      const el = strip.querySelector(`[data-tele="${key}"]`);
      if (el) el.textContent = String(val);
    };
    setTele("frames", totalFrames);
    setTele("annotations", totalAnnotations);
    setTele("errors", errCount);
    setTele("warnings", unreviewedWarnCount);
    setTele("latency", state.latencyMs !== null ? `${Math.round(state.latencyMs)} ms` : "-- ms");
  }

  const statusProfile = $("status-profile");
  if (statusProfile) {
    statusProfile.textContent = `profile: ${state.profile || "--"}`;
  }
  const statusSha = $("status-sha");
  if (statusSha) {
    const shortSha = state.configSha256 ? state.configSha256.slice(0, 12) : "--";
    statusSha.textContent = `sha: ${shortSha}`;
  }

  const navProb = $("nav-problems-pill");
  if (navProb) navProb.textContent = String(state.errors.length);
  const navWarn = $("nav-warnings-pill");
  if (navWarn) navWarn.textContent = String(unreviewedWarnCount);

  const ovEyebrow = $("ov-profile-eyebrow");
  if (ovEyebrow && state.profile) {
    ovEyebrow.textContent = `${state.profile} · ${state.datasetFormat || "cvat_xml"}`;
  }
  const ovTitle = $("ov-batch-title");
  if (ovTitle) {
    const srcText = ($("active-source-label")?.textContent || "").replace(/^Source:\s*/i, "").trim();
    ovTitle.textContent = srcText || "Dataset Overview";
  }

  renderDecisionView(errCount, unreviewedWarnCount, totalFrames);
}

function renderDecisionView(errCount, unreviewedWarnCount, totalFrames) {
  const verdict = $("decision-verdict");
  const summaryLine = $("decision-summary-line");
  const warnMeta = $("decision-warn-meta");
  const listEl = $("decision-warnings-list");

  const decision = String(state.gateDecision || "IDLE").toUpperCase();
  if (verdict) {
    verdict.textContent = decision;
    verdict.className = "decision-verdict";
    if (decision === "REWORK") verdict.classList.add("is-rework");
    else if (decision === "HOLD") verdict.classList.add("is-hold");
    else if (decision === "RELEASE") verdict.classList.add("is-release");
  }
  if (summaryLine) {
    summaryLine.textContent =
      decision === "IDLE"
        ? "Run QC to evaluate release readiness."
        : `${totalFrames} frames · ${errCount} blocking errors · ${unreviewedWarnCount} open warnings`;
  }
  if (warnMeta) {
    warnMeta.textContent = `${unreviewedWarnCount} open`;
  }
  if (!listEl) return;

  const warnings = state.errors
    .map((err, idx) => ({ err, idx }))
    .filter(({ err }) => err.severity === "WARNING");

  if (!warnings.length) {
    listEl.innerHTML =
      '<div class="empty-state empty-compact"><p class="empty-sub">No warnings pending review.</p></div>';
    return;
  }

  listEl.innerHTML = warnings
    .map(({ err, idx }) => {
      const acked = Boolean(state.reviewedWarnings[warningKey(err)]);
      return (
        `<div class="decision-row">` +
        `<span class="sev-pill sev-warning">${acked ? "ACK" : "WARN"}</span>` +
        `<div class="decision-row-main">` +
        `<span class="decision-row-title">${escapeHtml(err.error_type)} · ${escapeHtml(err.frame_id)}</span>` +
        `<span class="decision-row-sub">${escapeHtml(err.class_name)} (${escapeHtml(err.annotation_id)}) — ${escapeHtml(err.message)}</span>` +
        `</div>` +
        `<div style="display:flex;gap:8px;align-items:center;">` +
        `<button type="button" class="link-action" data-dec-inspect="${idx}">Inspect</button>` +
        `<button type="button" class="${acked ? "btn-secondary-pill" : "btn-apple-primary"} btn-sm" data-dec-ack="${idx}" data-acked="${acked ? "1" : "0"}">${acked ? "Undo" : "Acknowledge"}</button>` +
        `</div>` +
        `</div>`
      );
    })
    .join("");

  listEl.querySelectorAll("[data-dec-inspect]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.getAttribute("data-dec-inspect"));
      if (Number.isInteger(idx)) {
        switchView("workbench");
        selectError(idx, { scrollIntoView: true });
      }
    });
  });

  listEl.querySelectorAll("[data-dec-ack]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.getAttribute("data-dec-ack"));
      const wasAcked = btn.getAttribute("data-acked") === "1";
      if (Number.isInteger(idx)) {
        state.selectedErrorIndex = idx;
        await submitWarningReview(!wasAcked);
      }
    });
  });
}

function updateStatusProblemPos() {
  const el = $("status-problem-pos");
  if (!el) return;
  const total = state.filteredIndices.length;
  if (total === 0 || state.selectedErrorIndex === null) {
    el.textContent = `0 / ${total}`;
    return;
  }
  const pos = state.filteredIndices.indexOf(state.selectedErrorIndex);
  el.textContent = pos >= 0 ? `${pos + 1} / ${total}` : `0 / ${total}`;
}

function syncInsSegVisibility() {
  const formatEl = $("select-format");
  const field = $("field-ins-seg-dir");
  if (!formatEl || !field) return;
  if (formatEl.value === "bdd100k") {
    field.classList.remove("is-hidden");
  } else {
    field.classList.add("is-hidden");
  }
}

function bindSliderDisplays() {
  const pairs = [
    ["slider-tol", "val-tol", (v) => Number(v).toFixed(1)],
    ["slider-min-w", "val-min-w", (v) => String(Math.round(Number(v)))],
    ["slider-dup-iou", "val-dup-iou", (v) => Number(v).toFixed(2)],
    ["slider-warn-hold", "val-warn-hold", (v) => String(Math.round(Number(v)))],
  ];
  for (const [sliderId, valId, fmt] of pairs) {
    const slider = $(sliderId);
    const label = $(valId);
    if (!slider || !label) continue;
    const sync = () => {
      label.textContent = fmt(slider.value);
    };
    slider.addEventListener("input", sync);
    sync();
  }
}

function applyTransform() {
  const img = $("overlay-img");
  const indicator = $("zoom-indicator");
  if (img) {
    img.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
  }
  if (indicator) {
    indicator.textContent = `${Math.round(state.zoom * 100)}%`;
  }
}

function resetZoom() {
  state.zoom = 1.0;
  state.panX = 0;
  state.panY = 0;
  applyTransform();
}

function bindViewportPanZoom() {
  const wrap = $("viewport-canvas-wrap");
  const img = $("overlay-img");
  const coordsEl = $("status-coords");
  const resetBtn = $("btn-zoom-reset");

  if (resetBtn) {
    resetBtn.addEventListener("click", resetZoom);
  }
  if (img) {
    img.addEventListener("dragstart", (e) => e.preventDefault());
  }
  if (!wrap) return;

  wrap.addEventListener(
    "wheel",
    (e) => {
      if (!img || img.classList.contains("is-hidden")) return;
      e.preventDefault();
      const delta = e.deltaY < 0 ? 0.15 : -0.15;
      state.zoom = Math.min(5.0, Math.max(0.5, Number((state.zoom + delta).toFixed(2))));
      applyTransform();
    },
    { passive: false }
  );

  wrap.addEventListener("pointerdown", (e) => {
    if (!img || img.classList.contains("is-hidden")) return;
    if (e.button !== 0) return;
    state.isDragging = true;
    state.dragStartX = e.clientX;
    state.dragStartY = e.clientY;
    state.panStartX = state.panX;
    state.panStartY = state.panY;
    wrap.style.cursor = "grabbing";
  });

  window.addEventListener("pointermove", (e) => {
    if (coordsEl && img && !img.classList.contains("is-hidden")) {
      const rect = img.getBoundingClientRect();
      if (
        e.clientX >= rect.left &&
        e.clientX <= rect.right &&
        e.clientY >= rect.top &&
        e.clientY <= rect.bottom
      ) {
        const rx = Math.round(((e.clientX - rect.left) / Math.max(1, rect.width)) * (img.naturalWidth || rect.width));
        const ry = Math.round(((e.clientY - rect.top) / Math.max(1, rect.height)) * (img.naturalHeight || rect.height));
        coordsEl.textContent = `x: ${rx}, y: ${ry}`;
      }
    }
    if (!state.isDragging) return;
    state.panX = state.panStartX + (e.clientX - state.dragStartX);
    state.panY = state.panStartY + (e.clientY - state.dragStartY);
    applyTransform();
  });

  const endDrag = () => {
    if (!state.isDragging) return;
    state.isDragging = false;
    wrap.style.cursor = "";
  };
  window.addEventListener("pointerup", endDrag);
  window.addEventListener("pointercancel", endDrag);
}

function renderViewportTabs() {
  const container = $("viewport-tabs");
  if (!container) return;
  if (!state.frameList.length) {
    container.innerHTML = '<span class="tab-placeholder">No frames loaded</span>';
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

function loadOverlay({ errorIndex = null, frameId = null }) {
  const img = $("overlay-img");
  const empty = $("viewport-empty");
  if (!img || !state.sessionId) return;

  const showAll = Boolean($("toggle-show-all")?.checked);
  const zoomCrop = Boolean($("toggle-zoom-crop")?.checked);
  const showRepair = Boolean($("toggle-show-repair")?.checked);

  const params = new URLSearchParams({
    show_all: String(showAll),
    zoom_crop: String(zoomCrop),
    show_repair: String(showRepair),
  });
  if (errorIndex !== null && errorIndex !== undefined) {
    params.set("error_index", String(errorIndex));
  } else if (frameId) {
    params.set("frame_id", String(frameId));
  }

  const seq = ++state.overlaySeq;
  const url = `/api/overlay/${encodeURIComponent(state.sessionId)}?${params.toString()}`;
  img.onload = () => {
    if (seq !== state.overlaySeq) return;
    img.classList.remove("is-hidden");
    if (empty) empty.classList.add("is-hidden");
  };
  img.onerror = () => {
    if (seq !== state.overlaySeq) return;
    img.classList.add("is-hidden");
    if (empty) empty.classList.remove("is-hidden");
  };
  img.src = url;
}

function refreshCurrentOverlay() {
  if (!state.sessionId) return;
  if (state.selectedErrorIndex !== null) {
    loadOverlay({ errorIndex: state.selectedErrorIndex });
  } else if (state.activeFrameId) {
    loadOverlay({ frameId: state.activeFrameId });
  }
}

function selectCleanFrame(frameId) {
  state.selectedErrorIndex = null;
  state.activeFrameId = frameId;
  renderViewportTabs();
  renderProblemsList();
  renderInspector();
  updateStatusProblemPos();
  loadOverlay({ frameId });
}

function selectError(origIndex, { scrollIntoView = false } = {}) {
  const err = state.errors[origIndex];
  if (!err) return;
  state.selectedErrorIndex = origIndex;
  state.activeFrameId = err.frame_id;
  renderViewportTabs();
  renderProblemsList();
  renderInspector();
  updateStatusProblemPos();
  loadOverlay({ errorIndex: origIndex });

  if (scrollIntoView) {
    const row = document.querySelector(`.problem-row[data-error-index="${origIndex}"]`);
    if (row && typeof row.scrollIntoView === "function") {
      row.scrollIntoView({ block: "nearest" });
    }
  }
}

function populateCategoryFilter() {
  const select = $("filter-category");
  if (!select) return;
  const prev = select.value;
  const categories = Array.from(
    new Set(state.errors.map((e) => e.qc_category).filter(Boolean))
  ).sort();

  select.innerHTML =
    '<option value="ALL">All Categories</option>' +
    categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");

  if (categories.includes(prev)) {
    select.value = prev;
  }
}

function applyFiltersAndRender() {
  const sev = $("filter-severity")?.value || "ALL";
  const cat = $("filter-category")?.value || "ALL";
  const query = ($("input-search")?.value || "").trim().toLowerCase();

  const indices = [];
  for (let i = 0; i < state.errors.length; i += 1) {
    const err = state.errors[i];
    if (sev !== "ALL" && err.severity !== sev) continue;
    if (cat !== "ALL" && err.qc_category !== cat) continue;
    if (query) {
      const hay = `${err.frame_id} ${err.annotation_id} ${err.error_type} ${err.class_name} ${err.message}`.toLowerCase();
      if (!hay.includes(query)) continue;
    }
    indices.push(i);
  }
  state.filteredIndices = indices;

  const prevSelected = state.selectedErrorIndex;
  if (prevSelected !== null && !indices.includes(prevSelected)) {
    if (indices.length > 0) {
      selectError(indices[0]);
      return;
    }
    state.selectedErrorIndex = null;
    if (state.frameList.length > 0) {
      selectCleanFrame(state.frameList[0].frame_id);
      return;
    }
    renderProblemsList();
    renderInspector();
    renderViewportTabs();
    updateStatusProblemPos();
    return;
  }

  renderProblemsList();
  updateStatusProblemPos();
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
      const sevClass = err.severity === "ERROR" ? "sev-error" : "sev-warning";
      const sevText = isAcked ? `${err.severity} ACK` : err.severity;

      return (
        `<div class="problem-row${isSelected ? " is-selected" : ""}" role="row" tabindex="0" ` +
        `data-error-index="${origIdx}" aria-selected="${isSelected ? "true" : "false"}">` +
        `<span class="sev-pill ${sevClass}">${escapeHtml(sevText)}</span>` +
        `<span class="problem-cell mono" title="${escapeHtml(err.error_type)}">${escapeHtml(err.error_type)}</span>` +
        `<span class="problem-cell mono" title="${escapeHtml(err.frame_id)}">${escapeHtml(err.frame_id)}</span>` +
        `<span class="problem-cell" title="${escapeHtml(err.class_name)}">${escapeHtml(err.class_name)}</span>` +
        `<span class="problem-cell" title="${escapeHtml(err.message)}">${escapeHtml(err.message)}</span>` +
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
    `<div class="review-header"><span class="mono" style="font-size:12px;font-weight:600;color:var(--apple-ink);">${escapeHtml(err.error_type)}</span>` +
    `<span class="sev-pill ${err.severity === "ERROR" ? "sev-error" : "sev-warning"}">${escapeHtml(err.severity)}</span></div>` +
    `<div style="display:grid;grid-template-columns:68px minmax(0,1fr);gap:4px 8px;font-size:12px;">` +
    `<span style="color:var(--apple-muted);">Frame</span><span class="mono">${escapeHtml(err.frame_id)}</span>` +
    `<span style="color:var(--apple-muted);">Object</span><span class="mono">${escapeHtml(err.annotation_id)} · ${escapeHtml(err.class_name)}</span>` +
    `<span style="color:var(--apple-muted);">Rule</span><span>${escapeHtml(err.guideline_ref || err.cvat_issue_type || "--")}</span>` +
    `</div>` +
    `<div style="font-size:12px;color:var(--apple-muted);margin-top:2px;">${escapeHtml(err.message)}</div>` +
    `<details style="margin-top:2px;"><summary style="font-size:11.5px;color:var(--apple-blue);cursor:pointer;">Metrics</summary><pre class="code-box mono" style="margin-top:6px;">${escapeHtml(metricsStr)}</pre></details>`;

  if (reviewBox) {
    if (err.severity === "WARNING") {
      reviewBox.classList.remove("is-hidden");
      const existing = state.reviewedWarnings[warningKey(err)];
      if (reasonInput) {
        reasonInput.value = existing?.reason || "";
      }
    } else {
      reviewBox.classList.add("is-hidden");
    }
  }

  if (codeBox) {
    const mode = modeSelect?.value || "json";
    codeBox.textContent = formatIssuePayload(err, mode);
  }
}

function renderBarChart(containerId, countsMap, barColor) {
  const el = $(containerId);
  if (!el) return;
  const entries = Object.entries(countsMap).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) {
    el.innerHTML = '<div class="empty-state empty-compact"><p class="empty-sub">No findings recorded.</p></div>';
    return;
  }
  const maxVal = Math.max(1, ...entries.map(([, v]) => v));
  el.innerHTML = entries
    .map(([label, count]) => {
      const pct = Math.round((count / maxVal) * 100);
      return (
        `<div style="display:grid;grid-template-columns:150px 1fr 40px;align-items:center;gap:12px;font-size:12.5px;">` +
        `<span class="mono" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--apple-ink);" title="${escapeHtml(label)}">${escapeHtml(label)}</span>` +
        `<div style="height:8px;background:var(--apple-bg);border-radius:980px;overflow:hidden;">` +
        `<div style="height:100%;width:${pct}%;background:${barColor};border-radius:980px;"></div></div>` +
        `<span class="mono" style="text-align:right;color:var(--apple-muted);">${count}</span>` +
        `</div>`
      );
    })
    .join("");
}

function renderAnalytics() {
  const byType = {};
  const byClass = {};
  for (const err of state.errors) {
    const t = err.error_type || "UNKNOWN";
    const c = err.class_name || "(none)";
    byType[t] = (byType[t] || 0) + 1;
    byClass[c] = (byClass[c] || 0) + 1;
  }
  renderBarChart("chart-by-type", byType, "var(--orca-error)");
  renderBarChart("chart-by-class", byClass, "var(--orca-accent)");
}

function renderConsistency() {
  const tbody = $("consistency-tbody");
  if (!tbody) return;
  const table = tbody.closest("table");
  const thead = table?.querySelector("thead");
  if (thead) {
    thead.innerHTML =
      "<tr><th>Class</th><th>Count</th><th>Median Area (px2)</th><th>Occluded Rate</th><th>Truncated Rate</th></tr>";
  }

  if (!state.consistencyStats.length) {
    tbody.innerHTML =
      '<tr><td colspan="5" style="text-align:center;color:var(--orca-text-dim);">No consistency statistics available.</td></tr>';
    return;
  }

  tbody.innerHTML = state.consistencyStats
    .map((row) => {
      const area = row.median_area_px2 !== null && row.median_area_px2 !== undefined ? Number(row.median_area_px2).toFixed(1) : "--";
      const occ = row.occluded_rate !== null && row.occluded_rate !== undefined ? `${Math.round(Number(row.occluded_rate) * 100)}%` : "--";
      const trunc = row.truncated_rate !== null && row.truncated_rate !== undefined ? `${Math.round(Number(row.truncated_rate) * 100)}%` : "--";
      return (
        `<tr>` +
        `<td class="mono">${escapeHtml(row.class_name)}</td>` +
        `<td class="mono">${escapeHtml(row.count)}</td>` +
        `<td class="mono">${escapeHtml(area)}</td>` +
        `<td class="mono">${escapeHtml(occ)}</td>` +
        `<td class="mono">${escapeHtml(trunc)}</td>` +
        `</tr>`
      );
    })
    .join("");
}

async function runQC() {
  const btn = $("btn-run-qc");
  if (btn) btn.disabled = true;

  try {
    const fd = new FormData();
    fd.append("profile", $("select-profile")?.value || "cvat_bbox_polygon_polyline");
    fd.append("dataset_format", $("select-format")?.value || "cvat_xml");
    fd.append("use_demo", String(state.useDemo));
    fd.append("images_dir", $("input-images-dir")?.value || "");
    fd.append("ins_seg_dir", $("input-ins-seg-dir")?.value || "");
    fd.append("tolerance_px", $("slider-tol")?.value || "1.0");
    fd.append("min_width_px", $("slider-min-w")?.value || "8");
    fd.append("iou_error_threshold", $("slider-dup-iou")?.value || "0.90");
    fd.append("warn_ratio_hold_pct", $("slider-warn-hold")?.value || "10");

    if (state.activePresetId) {
      fd.append("preset_id", state.activePresetId);
    } else if (!state.useDemo && state.uploadedFile) {
      fd.append("file", state.uploadedFile);
    }

    const t0 = performance.now();
    const resp = await fetch("/api/run", { method: "POST", body: fd });
    const t1 = performance.now();

    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try {
        const errBody = await resp.json();
        detail = errBody.detail || detail;
      } catch (_) {
        // ignore JSON parse errors
      }
      showToast(`Run QC failed: ${detail}`, "error");
      return;
    }

    const data = await resp.json();
    state.sessionId = data.session_id;
    state.profile = data.profile;
    state.datasetFormat = data.dataset_format;
    state.configSha256 = data.config_sha256 || "";
    state.gateDecision = data.gate_decision || "IDLE";
    state.summary = data.summary || {};
    state.errors = Array.isArray(data.errors) ? data.errors : [];
    state.frameList = Array.isArray(data.frame_list) ? data.frame_list : [];
    state.consistencyStats = Array.isArray(data.consistency_stats) ? data.consistency_stats : [];
    state.reviewedWarnings = data.reviewed_warnings || {};
    state.latencyMs = t1 - t0;
    state.selectedErrorIndex = null;
    state.activeFrameId = state.frameList[0]?.frame_id || null;

    const warnBanner = $("images-dir-warning");
    if (warnBanner) {
      if (data.images_dir_warning) {
        warnBanner.textContent = data.images_dir_warning;
        warnBanner.classList.remove("is-hidden");
      } else {
        warnBanner.textContent = "";
        warnBanner.classList.add("is-hidden");
      }
    }

    if ($("btn-export-csv")) $("btn-export-csv").disabled = false;
    if ($("btn-export-json")) $("btn-export-json").disabled = false;

    populateCategoryFilter();
    updateGateAndTelemetry();
    renderAnalytics();
    renderConsistency();
    applyFiltersAndRender();

    if (state.filteredIndices.length > 0) {
      selectError(state.filteredIndices[0]);
    } else if (state.frameList.length > 0) {
      selectCleanFrame(state.frameList[0].frame_id);
    } else {
      renderViewportTabs();
      renderInspector();
      const img = $("overlay-img");
      const empty = $("viewport-empty");
      if (img) img.classList.add("is-hidden");
      if (empty) empty.classList.remove("is-hidden");
    }

    showToast(`QC completed: ${state.gateDecision}`, "info");
  } catch (err) {
    showToast(`Run QC error: ${err?.message || err}`, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function submitWarningReview(acknowledged) {
  if (!state.sessionId || state.selectedErrorIndex === null) return;
  const err = state.errors[state.selectedErrorIndex];
  if (!err || err.severity !== "WARNING") return;

  const reason = ($("input-review-reason")?.value || "").trim();
  try {
    const resp = await fetch("/api/reviewed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: state.sessionId,
        frame_id: err.frame_id,
        annotation_id: err.annotation_id,
        error_type: err.error_type,
        acknowledged,
        reason,
      }),
    });
    if (!resp.ok) {
      showToast(`Review update failed (HTTP ${resp.status})`, "error");
      return;
    }
    const data = await resp.json();
    state.reviewedWarnings = data.reviewed_warnings || {};
    state.gateDecision = data.gate_decision || state.gateDecision;
    updateGateAndTelemetry();
    renderProblemsList();
    renderInspector();
    showToast(
      acknowledged ? `Warning acknowledged. Gate: ${state.gateDecision}` : `Warning unacknowledged. Gate: ${state.gateDecision}`,
      "info"
    );
  } catch (e) {
    showToast(`Review update error: ${e?.message || e}`, "error");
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
    showToast("Issue payload copied to clipboard.", "info");
  } catch (_) {
    showToast("Failed to copy to clipboard.", "error");
  }
}

function triggerExport(kind) {
  if (!state.sessionId) return;
  const url = `/api/export/${encodeURIComponent(state.sessionId)}/errors.${kind}`;
  const link = document.createElement("a");
  link.href = url;
  link.download = `errors.${kind}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
}

function switchView(view) {
  if (!view) return;
  document.querySelectorAll("[data-view]").forEach((b) => {
    const match = b.getAttribute("data-view") === view;
    const isAnalysisTab = view === "consistency" && b.classList.contains("nav-link") && b.getAttribute("data-view") === "analytics";
    b.classList.toggle("is-active", match || isAnalysisTab);
    if (b.classList.contains("nav-link")) {
      if (match || isAnalysisTab) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    }
  });
  document.querySelectorAll(".workspace-view").forEach((v) => v.classList.remove("is-active"));
  const target = $(`view-${view}`);
  if (target) target.classList.add("is-active");
}

function setSidebarOpen(open) {
  const shell = $("orca-shell");
  const sidebar = $("sidebar");
  if (!shell || !sidebar) return;
  shell.classList.toggle("sidebar-collapsed", !open);
  sidebar.classList.toggle("is-collapsed", !open);
}

function bindNavigationAndActions() {
  document.querySelectorAll("[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.getAttribute("data-view")));
  });

  document.querySelectorAll("[data-view-jump]").forEach((el) => {
    el.addEventListener("click", (e) => {
      e.preventDefault();
      switchView(el.getAttribute("data-view-jump"));
    });
  });

  $("btn-toggle-sidebar")?.addEventListener("click", () => {
    const isCollapsed = $("sidebar")?.classList.contains("is-collapsed");
    setSidebarOpen(Boolean(isCollapsed));
  });
  $("btn-close-sidebar")?.addEventListener("click", () => setSidebarOpen(false));
  $("drawer-backdrop")?.addEventListener("click", () => setSidebarOpen(false));

  $("btn-overview-upload")?.addEventListener("click", () => {
    setSidebarOpen(true);
    $("input-file")?.focus();
  });

  $("btn-theme-toggle")?.addEventListener("click", () => {
    const root = document.documentElement;
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
  });

  $("select-format")?.addEventListener("change", syncInsSegVisibility);

  $("input-file")?.addEventListener("change", (e) => {
    const file = e.target?.files?.[0] || null;
    if (file) {
      state.activePresetId = "";
      const presetSel = $("select-preset");
      if (presetSel) presetSel.value = "";
      state.uploadedFile = file;
      state.useDemo = false;
      const label = $("active-source-label");
      if (label) label.textContent = `Source: ${file.name}`;
    }
  });

  $("btn-use-demo")?.addEventListener("click", () => {
    state.activePresetId = "";
    const presetSel = $("select-preset");
    if (presetSel) presetSel.value = "";
    state.useDemo = true;
    state.uploadedFile = null;
    const fileInput = $("input-file");
    if (fileInput) fileInput.value = "";
    const label = $("active-source-label");
    if (label) label.textContent = "Source: Demo Sample";
    const imgDir = $("input-images-dir");
    if (imgDir && state.config?.default_demo_images_dir) {
      imgDir.value = state.config.default_demo_images_dir;
    }
    const fmtSelect = $("select-format");
    if (fmtSelect) fmtSelect.value = "cvat_xml";
    syncInsSegVisibility();
  });

  $("select-preset")?.addEventListener("change", runSelectedPreset);
  $("btn-run-preset")?.addEventListener("click", runSelectedPreset);
  $("btn-run-qc")?.addEventListener("click", runQC);
  $("btn-export-csv")?.addEventListener("click", () => triggerExport("csv"));
  $("btn-export-json")?.addEventListener("click", () => triggerExport("json"));

  $("filter-severity")?.addEventListener("change", applyFiltersAndRender);
  $("filter-category")?.addEventListener("change", applyFiltersAndRender);
  $("input-search")?.addEventListener("input", applyFiltersAndRender);

  $("toggle-show-all")?.addEventListener("change", refreshCurrentOverlay);
  $("toggle-zoom-crop")?.addEventListener("change", refreshCurrentOverlay);
  $("toggle-show-repair")?.addEventListener("change", refreshCurrentOverlay);

  $("btn-ack-warning")?.addEventListener("click", () => submitWarningReview(true));
  $("btn-unack-warning")?.addEventListener("click", () => submitWarningReview(false));

  $("issue-copy-mode")?.addEventListener("change", () => {
    if (state.selectedErrorIndex === null) return;
    const err = state.errors[state.selectedErrorIndex];
    const codeBox = $("issue-code-box");
    if (err && codeBox) {
      codeBox.textContent = formatIssuePayload(err, $("issue-copy-mode")?.value || "json");
    }
  });
  $("btn-copy-issue")?.addEventListener("click", copyIssuePayload);
}

function bindKeyboardShortcuts() {
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      setSidebarOpen(false);
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      runQC();
      return;
    }

    const active = document.activeElement;
    const tag = active?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || active?.isContentEditable) {
      return;
    }

    if (e.key === "ArrowDown") {
      if (!state.filteredIndices.length) return;
      e.preventDefault();
      const pos = state.filteredIndices.indexOf(state.selectedErrorIndex);
      const nextPos = pos < 0 ? 0 : Math.min(state.filteredIndices.length - 1, pos + 1);
      selectError(state.filteredIndices[nextPos], { scrollIntoView: true });
    } else if (e.key === "ArrowUp") {
      if (!state.filteredIndices.length) return;
      e.preventDefault();
      const pos = state.filteredIndices.indexOf(state.selectedErrorIndex);
      const prevPos = pos <= 0 ? 0 : pos - 1;
      selectError(state.filteredIndices[prevPos], { scrollIntoView: true });
    } else if (e.key === "z" || e.key === "Z") {
      const cb = $("toggle-zoom-crop");
      if (cb) {
        cb.checked = !cb.checked;
        refreshCurrentOverlay();
      }
    } else if (e.key === "r" || e.key === "R") {
      const cb = $("toggle-show-repair");
      if (cb) {
        cb.checked = !cb.checked;
        refreshCurrentOverlay();
      }
    } else if (e.key === "a" || e.key === "A") {
      const cb = $("toggle-show-all");
      if (cb) {
        cb.checked = !cb.checked;
        refreshCurrentOverlay();
      }
    }
  });
}

async function loadPresets() {
  try {
    const resp = await fetch("/api/presets");
    if (!resp.ok) return;
    const data = await resp.json();
    const presets = Array.isArray(data.presets) ? data.presets : [];
    state.presets = presets;

    const presetSel = $("select-preset");
    if (presetSel) {
      const options = ['<option value="">-- Select Preset --</option>'];
      for (const p of presets) {
        options.push(`<option value="${escapeHtml(p.id)}">${escapeHtml(p.label)}</option>`);
      }
      presetSel.innerHTML = options.join("");
    }

    const grid = $("overview-presets-grid");
    if (grid && presets.length > 0) {
      grid.innerHTML = presets
        .map(
          (p) =>
            `<div class="preset-tile">` +
            `<div class="preset-tile-top">` +
            `<span class="preset-eyebrow">${escapeHtml(p.profile || "")}</span>` +
            `<h3 class="preset-title">${escapeHtml(p.label)}</h3>` +
            `<p class="preset-meta mono">${escapeHtml(p.dataset_format || "")}</p>` +
            `</div>` +
            `<div class="preset-tile-foot">` +
            `<button type="button" class="link-action" data-preset-run="${escapeHtml(p.id)}">Load &amp; Inspect</button>` +
            `</div>` +
            `</div>`
        )
        .join("");

      grid.querySelectorAll("[data-preset-run]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = btn.getAttribute("data-preset-run");
          if (!id) return;
          if ($("select-preset")) $("select-preset").value = id;
          await runSelectedPreset();
          switchView("workbench");
        });
      });
    }
  } catch (err) {
    showToast(`Failed to load presets: ${err?.message || err}`, "error");
  }
}

async function runSelectedPreset() {
  const presetId = $("select-preset")?.value || "";
  const preset = state.presets.find((p) => p.id === presetId);
  if (!preset) {
    showToast("Select a preset first.", "info");
    return;
  }

  const profileSel = $("select-profile");
  if (profileSel && preset.profile) {
    profileSel.value = preset.profile;
  }
  const formatSel = $("select-format");
  if (formatSel && preset.dataset_format) {
    formatSel.value = preset.dataset_format;
  }
  syncInsSegVisibility();

  state.uploadedFile = null;
  state.useDemo = false;
  state.activePresetId = preset.id;
  const fileInput = $("input-file");
  if (fileInput) fileInput.value = "";
  const label = $("active-source-label");
  if (label) label.textContent = `Source: ${preset.label}`;

  await runQC();
}

async function boot() {
  bindSliderDisplays();
  bindViewportPanZoom();
  bindNavigationAndActions();
  bindKeyboardShortcuts();

  try {
    const resp = await fetch("/api/config");
    if (!resp.ok) {
      showToast(`Failed to load /api/config (HTTP ${resp.status})`, "error");
      return;
    }
    const cfg = await resp.json();
    state.config = cfg;

    const profileSel = $("select-profile");
    if (profileSel && Array.isArray(cfg.profiles) && cfg.profiles.length > 0) {
      profileSel.innerHTML = cfg.profiles
        .map((p) => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`)
        .join("");
    }

    const formatSel = $("select-format");
    if (formatSel && Array.isArray(cfg.formats) && cfg.formats.length > 0) {
      formatSel.innerHTML = cfg.formats
        .map((f) => `<option value="${escapeHtml(f)}">${escapeHtml(f)}</option>`)
        .join("");
    }
    syncInsSegVisibility();

    const defs = cfg.defaults || {};
    if ($("slider-tol") && defs.tolerance_px !== undefined) {
      $("slider-tol").value = String(defs.tolerance_px);
      if ($("val-tol")) $("val-tol").textContent = Number(defs.tolerance_px).toFixed(1);
    }
    if ($("slider-min-w") && defs.min_width_px !== undefined) {
      $("slider-min-w").value = String(defs.min_width_px);
      if ($("val-min-w")) $("val-min-w").textContent = String(Math.round(Number(defs.min_width_px)));
    }
    if ($("slider-dup-iou") && defs.iou_error_threshold !== undefined) {
      $("slider-dup-iou").value = String(defs.iou_error_threshold);
      if ($("val-dup-iou")) $("val-dup-iou").textContent = Number(defs.iou_error_threshold).toFixed(2);
    }
    if ($("slider-warn-hold") && defs.warn_ratio_hold_pct !== undefined) {
      $("slider-warn-hold").value = String(defs.warn_ratio_hold_pct);
      if ($("val-warn-hold")) $("val-warn-hold").textContent = String(Math.round(Number(defs.warn_ratio_hold_pct)));
    }
    if ($("input-images-dir") && cfg.default_demo_images_dir) {
      $("input-images-dir").value = cfg.default_demo_images_dir;
    }

    await loadPresets();

    if (cfg.demo_available) {
      await runQC();
    }
  } catch (err) {
    showToast(`Boot error: ${err?.message || err}`, "error");
  }
}

document.addEventListener("DOMContentLoaded", boot);
