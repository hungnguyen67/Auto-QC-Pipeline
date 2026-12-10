/**
 * T022 Auto-QC — Interactive Pre-Submission QC Client
 * Zero-dependency ES6 module binding index.html landmarks to app/orca_server.py.
 */

import { PROFILE_LABELS, FORMAT_LABELS, I18N } from "/static/modules/i18n.js";
import { createSpatialAtlas } from "/static/modules/spatial_atlas.js";
const LAST_SESSION_STORAGE_KEY = "t022_last_qc_session";
const UPLOAD_DB_NAME = "t022_qc_uploads";
const UPLOAD_DB_STORE = "files";
const SAVED_UPLOAD_KEY = "last";
const SAVED_GUIDELINE_KEY = "guideline";

const state = {
  lang: "vi",
  sessionId: null,
  config: null,
  presets: [],
  activePresetId: "",
  useDemo: true,
  uploadedFile: null,
  uploadSavePromise: null,
  activeGuideline: null,
  pendingGuideline: null,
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
  warningFilter: "all",
  filterExactRule: "",
  filterExactClass: "",
  lastRunWarnHoldPct: 10,
  lastDrawerTrigger: null,
  loupeCache: new Map(),
  loupeTimer: null,
  loupeActiveFrame: null,
  spatialHoverIdx: null,
  spatialFilter: null,
  spatialHitBoxes: [],
  spatialInView: false,
  spatialRafId: null,
  latencyMs: null,
  settingsDirty: false,
  runController: null,
  zoom: 1.0,
  zoomMode: "fit",
  panX: 0,
  panY: 0,
  isDragging: false,
  dragStartX: 0,
  dragStartY: 0,
  panStartX: 0,
  panStartY: 0,
  overlaySeq: 0,
  cvatContext: null,
};

function openUploadDatabase() {
  return new Promise((resolve, reject) => {
    if (!window.indexedDB) {
      reject(new Error("IndexedDB is unavailable"));
      return;
    }
    const request = window.indexedDB.open(UPLOAD_DB_NAME, 1);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(UPLOAD_DB_STORE)) {
        db.createObjectStore(UPLOAD_DB_STORE);
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("Could not open upload storage"));
  });
}

async function saveUploadedFile(file) {
  const db = await openUploadDatabase();
  try {
    await new Promise((resolve, reject) => {
      const tx = db.transaction(UPLOAD_DB_STORE, "readwrite");
      tx.objectStore(UPLOAD_DB_STORE).put(
        {
          blob: file,
          name: file.name,
          type: file.type,
          lastModified: file.lastModified,
          profile: $("select-profile")?.value || "cvat_bbox_polygon_polyline",
          datasetFormat: $("select-format")?.value || "cvat_xml",
        },
        SAVED_UPLOAD_KEY
      );
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error || new Error("Could not save uploaded file"));
      tx.onabort = () => reject(tx.error || new Error("Upload save was aborted"));
    });
  } finally {
    db.close();
  }
}

async function loadSavedUpload() {
  const db = await openUploadDatabase();
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(UPLOAD_DB_STORE, "readonly");
      const request = tx.objectStore(UPLOAD_DB_STORE).get(SAVED_UPLOAD_KEY);
      request.onsuccess = () => resolve(request.result || null);
      request.onerror = () => reject(request.error || new Error("Could not restore uploaded file"));
    });
  } finally {
    db.close();
  }
}

async function clearSavedUpload() {
  const db = await openUploadDatabase();
  try {
    await new Promise((resolve, reject) => {
      const tx = db.transaction(UPLOAD_DB_STORE, "readwrite");
      tx.objectStore(UPLOAD_DB_STORE).delete(SAVED_UPLOAD_KEY);
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error || new Error("Could not clear saved upload"));
      tx.onabort = () => reject(tx.error || new Error("Upload removal was aborted"));
    });
  } finally {
    db.close();
  }
}

async function saveConfirmedGuideline(guideline) {
  const db = await openUploadDatabase();
  try {
    await new Promise((resolve, reject) => {
      const tx = db.transaction(UPLOAD_DB_STORE, "readwrite");
      tx.objectStore(UPLOAD_DB_STORE).put(guideline, SAVED_GUIDELINE_KEY);
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error || new Error("Could not save guideline settings"));
      tx.onabort = () => reject(tx.error || new Error("Guideline save was aborted"));
    });
  } finally {
    db.close();
  }
}

async function loadSavedGuideline() {
  const db = await openUploadDatabase();
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(UPLOAD_DB_STORE, "readonly");
      const request = tx.objectStore(UPLOAD_DB_STORE).get(SAVED_GUIDELINE_KEY);
      request.onsuccess = () => resolve(request.result || null);
      request.onerror = () => reject(request.error || new Error("Could not restore guideline settings"));
    });
  } finally {
    db.close();
  }
}

async function clearSavedGuideline() {
  const db = await openUploadDatabase();
  try {
    await new Promise((resolve, reject) => {
      const tx = db.transaction(UPLOAD_DB_STORE, "readwrite");
      tx.objectStore(UPLOAD_DB_STORE).delete(SAVED_GUIDELINE_KEY);
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error || new Error("Could not clear guideline settings"));
      tx.onabort = () => reject(tx.error || new Error("Guideline removal was aborted"));
    });
  } finally {
    db.close();
  }
}

function setThresholdValues(defaults) {
  const values = defaults || {};
  if ($("slider-tol")) {
    $("slider-tol").value = String(values.tolerance_px ?? 1.0);
    if ($("val-tol")) $("val-tol").textContent = Number(values.tolerance_px ?? 1.0).toFixed(1);
  }
  if ($("slider-min-w")) {
    $("slider-min-w").value = String(values.min_width_px ?? 8);
    if ($("val-min-w")) $("val-min-w").textContent = String(Math.round(Number(values.min_width_px ?? 8)));
  }
  if ($("slider-dup-iou")) {
    $("slider-dup-iou").value = String(values.iou_error_threshold ?? 0.9);
    if ($("val-dup-iou")) $("val-dup-iou").textContent = Number(values.iou_error_threshold ?? 0.9).toFixed(2);
  }
  if ($("slider-warn-hold")) {
    $("slider-warn-hold").value = String(values.warn_ratio_hold_pct ?? 10);
    if ($("val-warn-hold")) $("val-warn-hold").textContent = String(Math.round(Number(values.warn_ratio_hold_pct ?? 10)));
  }
}

function setActiveGuideline(guideline, { markDirty = true } = {}) {
  state.activeGuideline = guideline;
  state.pendingGuideline = null;
  const profileSelect = $("select-profile");
  const formatSelect = $("select-format");
  if (profileSelect) {
    profileSelect.value = guideline.config.dataset.profile;
    profileSelect.disabled = true;
  }
  if (formatSelect) {
    formatSelect.value = guideline.config.dataset.format;
    formatSelect.disabled = true;
  }
  setThresholdValues(guideline.defaults);

  const active = $("guideline-active");
  const activeLabel = $("guideline-active-label");
  if (activeLabel) {
    activeLabel.textContent = `Đang dùng: ${guideline.guideline.id} v${guideline.guideline.version}`;
  }
  active?.classList.remove("is-hidden");
  $("guideline-preview")?.classList.add("is-hidden");
  $("btn-apply-guideline")?.setAttribute("disabled", "disabled");
  $("guideline-upload-status")?.replaceChildren();
  if (markDirty) {
    try {
      window.localStorage.removeItem(LAST_SESSION_STORAGE_KEY);
    } catch (_) {
      // The confirmed guideline remains available in IndexedDB.
    }
    setSettingsDirty(true);
  }
  syncInsSegVisibility();
}

function clearActiveGuideline({ clearStored = true, markDirty = true } = {}) {
  state.activeGuideline = null;
  state.pendingGuideline = null;
  const profileSelect = $("select-profile");
  const formatSelect = $("select-format");
  if (profileSelect) {
    profileSelect.disabled = false;
    profileSelect.value = state.config?.default_profile || "cvat_bbox_polygon_polyline";
  }
  if (formatSelect) {
    formatSelect.disabled = false;
    formatSelect.value = state.config?.default_format || "cvat_xml";
  }
  setThresholdValues(state.config?.defaults);
  $("guideline-active")?.classList.add("is-hidden");
  $("guideline-preview")?.classList.add("is-hidden");
  $("btn-apply-guideline")?.setAttribute("disabled", "disabled");
  $("guideline-upload-status")?.replaceChildren();
  syncInsSegVisibility();
  if (clearStored) {
    clearSavedGuideline().catch((err) =>
      showToast(`Could not clear saved guideline: ${err?.message || err}`, "error")
    );
  }
  if (markDirty) setSettingsDirty(true);
}

function renderGuidelinePreview(data) {
  const metadata = data.guideline;
  const title = $("guideline-preview-title");
  const details = $("guideline-preview-meta");
  const list = $("guideline-preview-thresholds");
  if (title) title.textContent = `${metadata.id} v${metadata.version}`;
  if (details) {
    details.textContent = `${metadata.approval_status} · ${data.profile} · ${data.dataset_format}`;
  }
  if (list) {
    list.replaceChildren();
    for (const item of data.thresholds || []) {
      const row = document.createElement("li");
      row.textContent = `${item.label}: ${item.value}`;
      list.appendChild(row);
    }
  }
  $("guideline-preview")?.classList.remove("is-hidden");
  $("btn-apply-guideline")?.removeAttribute("disabled");
}

async function previewGuidelineFile(file) {
  const status = $("guideline-upload-status");
  state.pendingGuideline = null;
  $("guideline-preview")?.classList.add("is-hidden");
  $("btn-apply-guideline")?.setAttribute("disabled", "disabled");
  if (status) status.textContent = `Đang đọc ${file.name}...`;

  try {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch("/api/guideline/preview", { method: "POST", body });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || `HTTP ${response.status}`);
    if (!data.config || !data.guideline || !data.defaults) {
      throw new Error("Máy chủ trả về bản xem trước guideline không hợp lệ.");
    }
    state.pendingGuideline = data;
    renderGuidelinePreview(data);
    if (status) status.textContent = `Đã trích xuất: ${file.name}. Kiểm tra giá trị rồi xác nhận.`;
  } catch (err) {
    if (status) status.textContent = `Không đọc được guideline: ${err?.message || err}`;
    showToast(`Guideline preview failed: ${err?.message || err}`, "error");
  }
}

async function restoreSavedGuideline() {
  try {
    const saved = await loadSavedGuideline();
    if (!saved) return false;
    if (!saved.config?.dataset || !saved.guideline?.id || !saved.guideline?.version || !saved.defaults) {
      throw new Error("Saved guideline settings are incomplete.");
    }
    setActiveGuideline(saved, { markDirty: false });
    return true;
  } catch (err) {
    showToast(`Could not restore saved guideline: ${err?.message || err}`, "error");
    return false;
  }
}

async function restoreSavedUpload() {
  try {
    const saved = await loadSavedUpload();
    if (!saved?.blob) return false;
    state.uploadedFile = new File([saved.blob], saved.name, {
      type: saved.type || "application/octet-stream",
      lastModified: saved.lastModified || Date.now(),
    });
    state.useDemo = false;
    state.activePresetId = "";
    state.profile = saved.profile;
    state.datasetFormat = saved.datasetFormat;
    if ($("select-profile")) $("select-profile").value = saved.profile;
    if ($("select-format")) $("select-format").value = saved.datasetFormat;
    setActiveSourceDisplay(saved.name);
    if ($("input-file")) $("input-file").value = "";
    syncInsSegVisibility();
    return true;
  } catch (err) {
    showToast(`Could not restore uploaded file: ${err?.message || err}`, "error");
    return false;
  }
}

function t(key) {
  return (I18N[state.lang] && I18N[state.lang][key]) || I18N.vi[key] || key;
}

function setActiveSourceDisplay(name) {
  state.sourceDisplayName = (name || "").trim();
  const label = $("active-source-label");
  if (label) {
    const shown = state.sourceDisplayName || (state.lang === "vi" ? "Mẫu Demo" : "Demo Sample");
    label.textContent = `${t("source_prefix")} ${shown}`;
  }
}

function applyLanguage(lang) {
  state.lang = lang === "en" ? "en" : "vi";
  document.documentElement.lang = state.lang;
  const langBtn = $("btn-lang-toggle");
  if (langBtn) {
    langBtn.textContent = state.lang.toUpperCase();
    langBtn.setAttribute("aria-label", state.lang === "vi" ? "Ngôn ngữ: Tiếng Việt (bấm để đổi sang English)" : "Language: English (click to switch to Vietnamese)");
  }
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (!key) return;
    const translated = (I18N[state.lang] && I18N[state.lang][key]) || I18N.vi[key];
    if (translated) el.textContent = translated;
  });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => {
    const key = el.getAttribute("data-i18n-ph");
    if (key) el.placeholder = t(key);
  });
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
    const key = el.getAttribute("data-i18n-aria");
    if (key) el.setAttribute("aria-label", t(key));
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    const key = el.getAttribute("data-i18n-title");
    if (key) el.title = t(key);
  });
  setActiveSourceDisplay(state.sourceDisplayName);
  try {
    window.localStorage.setItem("t022_lang", state.lang);
  } catch (_) {
    // ignore storage errors
  }
  const spatialCanvas = $("spatial-defect-canvas");
  if (spatialCanvas) {
    spatialCanvas.setAttribute("aria-label", t("spatial_aria"));
  }
  if (state.sessionId) {
    updateGateAndTelemetry();
    renderAnalytics();
    renderSpatialMap();
    highlightActivePresetCard();
    loadCasesInbox();
  }
  populateCategoryFilter();
  renderProblemsList();
  renderInspector();
}

function initLanguage() {
  let saved = "vi";
  try {
    const stored = window.localStorage.getItem("t022_lang");
    if (stored === "en" || stored === "vi") saved = stored;
  } catch (_) {
    // ignore storage errors
  }
  applyLanguage(saved);
}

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

function humanProfile(profileId) {
  return PROFILE_LABELS[profileId] || profileId || "--";
}

function humanFormat(formatId) {
  return FORMAT_LABELS[formatId] || formatId || "--";
}

function displayRelativePath(rawPath) {
  if (!rawPath) return "";
  const normalized = String(rawPath).replace(/\\/g, "/");
  const markers = ["/tests/fixtures/", "/private/"];
  for (const m of markers) {
    const idx = normalized.indexOf(m);
    if (idx >= 0) {
      return normalized.slice(idx + 1);
    }
  }
  return normalized;
}

function showToast(message, kind = "info") {
  if (document.body.classList.contains("mode-landing")) return;
  const container = $("toast-container");
  if (!container) return;
  const toast = document.createElement("div");
  toast.className = `toast toast-${kind}`;
  if (kind === "error") {
    toast.setAttribute("role", "alert");
  }

  const textSpan = document.createElement("span");
  textSpan.textContent = message;
  toast.appendChild(textSpan);

  if (kind === "error") {
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "toast-close";
    closeBtn.textContent = t("btn_dismiss");
    closeBtn.addEventListener("click", () => toast.remove());
    toast.appendChild(closeBtn);
    container.appendChild(toast);
    return;
  }

  container.appendChild(toast);
  window.setTimeout(() => {
    toast.style.opacity = "0";
    window.setTimeout(() => toast.remove(), 180);
  }, 3200);
}

function setSettingsDirty(dirty) {
  state.settingsDirty = Boolean(dirty);
  const dot = $("settings-dirty-dot");
  const note = $("drawer-dirty-note");
  const runBtn = $("btn-run-qc");
  if (dot) dot.classList.toggle("is-hidden", !state.settingsDirty);
  if (note) note.classList.toggle("is-hidden", !state.settingsDirty);
  if (runBtn) runBtn.classList.toggle("is-dirty", state.settingsDirty);
}

function applyTheme(theme) {
  const next = theme === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  const btn = $("btn-theme-toggle");
  const sun = $("theme-icon-sun");
  const moon = $("theme-icon-moon");
  if (btn) btn.setAttribute("aria-pressed", next === "dark" ? "true" : "false");
  if (sun) sun.classList.toggle("is-hidden", next === "dark");
  if (moon) moon.classList.toggle("is-hidden", next !== "dark");
  try {
    window.localStorage.setItem("t022_atlas_theme", next);
  } catch (_) {
    // ignore storage errors
  }
  window.requestAnimationFrame(() => renderSpatialMap());
}

function initTheme() {
  let saved = "dark";
  try {
    const stored = window.localStorage.getItem("t022_atlas_theme");
    if (stored === "dark" || stored === "light") saved = stored;
  } catch (_) {
    // ignore storage errors
  }
  applyTheme(saved);
}

function updateGateAndTelemetry() {
  const decision = String(state.gateDecision || "IDLE").toUpperCase();
  const gateClass =
    decision === "RELEASE"
      ? "gate-release"
      : decision === "HOLD"
      ? "gate-hold"
      : decision === "REWORK"
      ? "gate-rework"
      : "gate-idle";

  const badge = $("gate-badge");
  if (badge) {
    badge.textContent = decision;
    badge.className = `gate-badge ${gateClass}`;
  }

  const ovStamp = $("ov-gate-stamp");
  if (ovStamp) {
    ovStamp.textContent = decision;
    ovStamp.className = `gate-stamp ${gateClass}`;
  }

  const totalFrames = state.summary?.total_frames ?? state.frameList.length ?? 0;
  const totalAnnotations = state.summary?.total_annotations ?? 0;
  const errCount = state.errors.filter((e) => e.severity === "ERROR").length;
  const unreviewedWarnCount = state.errors.filter(
    (e) => e.severity === "WARNING" && !state.reviewedWarnings[warningKey(e)]
  ).length;
  const latencyText = state.latencyMs !== null ? `${Math.round(state.latencyMs)} ms` : "-- ms";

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
    setTele("latency", latencyText);
  }

  const latInline = $("ov-latency-inline");
  if (latInline) latInline.textContent = latencyText;

  // Sync Left Command Rail live telemetry ledger
  const railSub = $("rail-gate-sub");
  if (railSub) {
    if (decision === "REWORK") {
      railSub.textContent =
        state.lang === "vi" ? `EXIT 20 · ${errCount} LỖI CHẶN` : `EXIT 20 · ${errCount} BLOCKING`;
    } else if (decision === "HOLD") {
      railSub.textContent =
        state.lang === "vi" ? `EXIT 10 · ${unreviewedWarnCount} CẢNH BÁO MỞ` : `EXIT 10 · ${unreviewedWarnCount} OPEN WARN`;
    } else if (decision === "RELEASE") {
      railSub.textContent = state.lang === "vi" ? "EXIT 0 · SẴN SÀNG NỘP" : "EXIT 0 · CLEARED";
    } else {
      railSub.textContent = "PRE-FLIGHT · READ-ONLY";
    }
    railSub.className = `rail-gate-sub mono ${gateClass}`;
  }
  if ($("rail-tele-frames")) $("rail-tele-frames").textContent = String(totalFrames);
  if ($("rail-tele-errors")) $("rail-tele-errors").textContent = String(errCount);
  if ($("rail-tele-warnings")) $("rail-tele-warnings").textContent = String(unreviewedWarnCount);
  if ($("rail-tele-latency")) $("rail-tele-latency").textContent = latencyText;

  const ovRationale = $("ov-gate-rationale");
  const ovPrimary = $("btn-ov-primary");
  if (ovRationale) {
    if (decision === "REWORK") {
      ovRationale.textContent =
        state.lang === "vi"
          ? `Chặn nộp bài CVAT: phát hiện ${errCount} lỗi chặn (ERROR) trên ${totalFrames} frame — cần sửa trên CVAT và quét lại.`
          : `Blocked for CVAT submission: ${errCount} blocking error${errCount === 1 ? "" : "s"} across ${totalFrames} frames — fix in CVAT and re-scan.`;
    } else if (decision === "HOLD") {
      ovRationale.textContent =
        state.lang === "vi"
          ? `0 lỗi chặn, nhưng còn ${unreviewedWarnCount} cảnh báo mở vượt ngưỡng giữ bài. Hãy rà soát và duyệt cảnh báo bên dưới.`
          : `0 blocking errors, but ${unreviewedWarnCount} open warning${unreviewedWarnCount === 1 ? "" : "s"} exceed the hold threshold. Review and sign off below.`;
    } else if (decision === "RELEASE") {
      ovRationale.textContent =
        state.lang === "vi"
          ? `Đạt chuẩn nộp CVAT (Finish the job): 0 lỗi chặn và cảnh báo nằm trong ngưỡng cho phép trên ${totalFrames} frame.`
          : `Cleared for CVAT Finish the job: 0 blocking errors and warnings within release threshold across ${totalFrames} frames.`;
    } else {
      ovRationale.textContent =
        state.lang === "vi"
          ? "Bấm Chạy QC để đánh giá mức độ sẵn sàng nộp bài CVAT."
          : "Run QC to evaluate pre-submission readiness for CVAT.";
    }
  }

  if (ovPrimary) {
    if (decision === "REWORK") {
      ovPrimary.textContent =
        state.lang === "vi"
          ? `Sửa ${errCount} Lỗi chặn ngay`
          : `Fix ${errCount} Blocking Error${errCount === 1 ? "" : "s"}`;
      ovPrimary.dataset.gateAction = "inspect-errors";
      ovPrimary.className = "btn-primary";
    } else if (decision === "HOLD") {
      ovPrimary.textContent =
        state.lang === "vi"
          ? `Duyệt ${unreviewedWarnCount} Cảnh báo`
          : `Review ${unreviewedWarnCount} Warning${unreviewedWarnCount === 1 ? "" : "s"}`;
      ovPrimary.dataset.gateAction = "scroll-warnings";
      ovPrimary.className = "btn-primary";
    } else if (decision === "RELEASE") {
      ovPrimary.textContent = t("btn_inspect");
      ovPrimary.dataset.gateAction = "open-inspect";
      ovPrimary.className = "btn-outline";
    } else {
      ovPrimary.textContent = t("btn_inspect");
      ovPrimary.dataset.gateAction = "open-inspect";
      ovPrimary.className = "btn-primary";
    }
  }

  // Gate-adaptive Dashboard emphasis
  const warnSection = $("warning-signoff-section");
  const warnReworkNote = $("warn-rework-note");
  if (warnSection) {
    warnSection.classList.toggle("is-secondary", decision === "REWORK");
  }
  if (warnReworkNote) {
    warnReworkNote.classList.toggle("is-hidden", decision !== "REWORK" || unreviewedWarnCount === 0);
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
  if (navProb) {
    navProb.textContent = String(state.errors.length);
    navProb.className = `nav-pill mono${errCount > 0 ? " pill-error" : ""}`;
    const probAria = state.lang === "vi"
      ? `${state.errors.length} kết quả lỗi (${errCount} lỗi chặn)`
      : `${state.errors.length} findings (${errCount} errors)`;
    navProb.setAttribute("aria-label", probAria);
    navProb.title = probAria;
  }

  const navWarn = $("nav-warnings-pill");
  if (navWarn) {
    navWarn.textContent = String(unreviewedWarnCount);
    navWarn.className = `nav-pill mono${unreviewedWarnCount > 0 ? " pill-warn" : ""}`;
    const warnAria = state.lang === "vi"
      ? `${unreviewedWarnCount} cảnh báo mở`
      : `${unreviewedWarnCount} open warnings`;
    const warnTitle = state.lang === "vi"
      ? `${unreviewedWarnCount} cảnh báo mở chờ duyệt`
      : `${unreviewedWarnCount} open warnings pending sign-off`;
    navWarn.setAttribute("aria-label", warnAria);
    navWarn.title = warnTitle;
  }

  const ovEyebrow = $("ov-profile-eyebrow");
  if (ovEyebrow && state.profile) {
    ovEyebrow.textContent = `${humanProfile(state.profile)} · ${state.datasetFormat || "cvat_xml"}`;
  }
  const ovTitle = $("ov-batch-title");
  if (ovTitle) {
    const srcText = ($("active-source-label")?.textContent || "").replace(/^(Source|Nguồn):\s*/i, "").trim();
    ovTitle.textContent = srcText || t("nav_dashboard");
  }

  highlightActivePresetCard();
  renderVisualTelemetry(totalFrames, errCount, unreviewedWarnCount);
  renderDecisionView(errCount, unreviewedWarnCount, totalFrames);
}

function renderVisualTelemetry(totalFrames, errCount, unreviewedWarnCount) {
  const frames = state.frameList.length
    ? state.frameList
    : Array.from({ length: totalFrames }, (_, i) => ({ frame_id: `F${i + 1}` }));

  const frameStatusMap = new Map();
  for (const f of frames) {
    frameStatusMap.set(f.frame_id, "pass");
  }
  for (const err of state.errors) {
    const fid = err.frame_id;
    const prev = frameStatusMap.get(fid) || "pass";
    if (err.severity === "ERROR") {
      frameStatusMap.set(fid, "error");
    } else if (err.severity === "WARNING" && !state.reviewedWarnings[warningKey(err)] && prev !== "error") {
      frameStatusMap.set(fid, "warn");
    }
  }

  let errorFrames = 0;
  let warnFrames = 0;
  let cleanFrames = 0;
  for (const status of frameStatusMap.values()) {
    if (status === "error") errorFrames += 1;
    else if (status === "warn") warnFrames += 1;
    else cleanFrames += 1;
  }

  const denom = Math.max(1, frames.length);
  const cleanPct = frames.length ? Math.round((cleanFrames / denom) * 100) : 0;

  const pctEl = $("donut-pct");
  if (pctEl) pctEl.textContent = `${cleanPct}%`;
  const legErr = $("legend-error-val");
  if (legErr) legErr.textContent = String(errorFrames);
  const legWarn = $("legend-warn-val");
  if (legWarn) legWarn.textContent = String(warnFrames);
  const legClean = $("legend-clean-val");
  if (legClean) legClean.textContent = String(cleanFrames);

  // Animate SVG Batch Health Donut (circumference = 2 * pi * 38 = 238.76)
  const C = 238.76;
  const passLen = frames.length ? (cleanFrames / denom) * C : 0;
  const warnLen = frames.length ? (warnFrames / denom) * C : 0;
  const errLen = frames.length ? (errorFrames / denom) * C : 0;

  const setArc = (id, len, offset) => {
    const el = $(id);
    if (!el) return;
    el.style.strokeDasharray = `${len.toFixed(2)} ${(C - len).toFixed(2)}`;
    el.style.strokeDashoffset = `${(-offset).toFixed(2)}`;
  };

  window.requestAnimationFrame(() => {
    setArc("donut-arc-pass", passLen, 0);
    setArc("donut-arc-warn", warnLen, passLen);
    setArc("donut-arc-error", errLen, passLen + warnLen);
  });

  // Render clickable Frame QC Strip Map with WCAG 1.4.1 SVG status marks
  const stripEl = $("frame-qc-strip");
  const stripSummary = $("frame-strip-summary");
  if (stripSummary) {
    stripSummary.textContent = frames.length
      ? state.lang === "vi"
        ? `${cleanFrames}/${frames.length} đạt · bấm frame để soi`
        : `${cleanFrames}/${frames.length} clean · click frame`
      : state.lang === "vi"
      ? "Chưa tải frame"
      : "No frames loaded";
  }

  const tileIconSvg = (st) => {
    if (st === "error") {
      return '<svg width="10" height="10" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 3l6 6M9 3l-6 6"/></svg>';
    }
    if (st === "warn") {
      return '<svg width="10" height="10" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M6 2.5v4.2"/><circle cx="6" cy="9.4" r="0.8" fill="currentColor" stroke="none"/></svg>';
    }
    return '<svg width="10" height="10" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M2.5 6.3l2.2 2.2L9.5 3.5"/></svg>';
  };

  if (stripEl) {
    if (!frames.length) {
      stripEl.innerHTML = `<span class="viz-hint">${state.lang === "vi" ? "Chạy QC để vẽ bản đồ frame." : "Run QC to plot frames."}</span>`;
      stripEl.dataset.frameKey = "";
    } else {
      const nextKey = frames.map((f) => f.frame_id).join("|");
      const sameFrames = stripEl.dataset.frameKey === nextKey && stripEl.children.length === frames.length;

      if (sameFrames) {
        frames.forEach((f, idx) => {
          const st = frameStatusMap.get(f.frame_id) || "pass";
          const statusLabel = st === "error" ? t("status_error") : st === "warn" ? t("status_warn") : t("status_clean");
          const btn = stripEl.children[idx];
          if (btn) {
            btn.title = `${f.frame_id} — ${statusLabel}`;
            btn.setAttribute("aria-label", `${f.frame_id} — ${statusLabel}`);
            const bar = btn.querySelector(".frame-tile-bar");
            if (bar) {
              bar.className = `frame-tile-bar tile-${st}`;
              bar.innerHTML = tileIconSvg(st);
            }
          }
        });
      } else {
        stripEl.dataset.frameKey = nextKey;
        stripEl.innerHTML = frames
          .map((f, idx) => {
            const st = frameStatusMap.get(f.frame_id) || "pass";
            const shortName = String(f.frame_id).replace(/\.[^.]+$/, "");
            const delay = Math.min(idx * 35, 240);
            const statusLabel = st === "error" ? t("status_error") : st === "warn" ? t("status_warn") : t("status_clean");
            return (
              `<button type="button" class="frame-tile-btn" data-strip-frame="${escapeHtml(f.frame_id)}" title="${escapeHtml(f.frame_id)} — ${escapeHtml(statusLabel)}" aria-label="${escapeHtml(f.frame_id)} — ${escapeHtml(statusLabel)}">` +
              `<span class="frame-tile-bar tile-${st} is-entering" style="--stagger:${delay}ms;">${tileIconSvg(st)}</span>` +
              `<span class="frame-tile-tick mono">${escapeHtml(shortName)}</span>` +
              `</button>`
            );
          })
          .join("");

        stripEl.querySelectorAll("[data-strip-frame]").forEach((btn) => {
          btn.addEventListener("mouseenter", () => scheduleFrameLoupe(btn));
          btn.addEventListener("focus", () => showFrameLoupe(btn));
          btn.addEventListener("mouseleave", hideFrameLoupe);
          btn.addEventListener("blur", hideFrameLoupe);
          btn.addEventListener("click", () => {
            const fid = btn.getAttribute("data-strip-frame");
            if (!fid) return;
            const loupeImg = $("loupe-img");
            const morphEl = loupeImg && !loupeImg.classList.contains("is-hidden") ? loupeImg : null;
            hideFrameLoupe();
            state.filterExactRule = "";
            state.filterExactClass = "";
            withViewTransition(
              () => {
                switchView("workbench", { animate: false });
                const matchIdx = state.errors.findIndex((e) => e.frame_id === fid);
                if (matchIdx >= 0) {
                  if ($("filter-severity")) $("filter-severity").value = "ALL";
                  if ($("filter-category")) $("filter-category").value = "ALL";
                  if ($("input-search")) $("input-search").value = "";
                  applyFiltersAndRender();
                  selectError(matchIdx, { scrollIntoView: true });
                } else {
                  selectCleanFrame(fid);
                }
              },
              { morphSourceEl: morphEl }
            );
          });
        });
      }
    }
  }

  // Animate Warning Hold Threshold Gauge (synced to lastRunWarnHoldPct + clamped tag)
  const holdLimitPct = Math.max(1, Math.min(100, Number(state.lastRunWarnHoldPct || 10)));
  const warnFrameRatioPct = frames.length ? Math.round((warnFrames / denom) * 100) : 0;
  const fillEl = $("threshold-fill");
  const markerRail = $("threshold-marker-rail");
  const markerLabel = $("threshold-marker-label");
  const readoutEl = $("warn-gauge-readout");
  const gaugeEl = $("threshold-gauge");

  if (markerRail) {
    markerRail.style.transform = `translateX(${holdLimitPct}%)`;
    markerRail.classList.toggle("is-near-start", holdLimitPct <= 6);
    markerRail.classList.toggle("is-near-end", holdLimitPct >= 94);
  }
  if (markerLabel) markerLabel.textContent = `${holdLimitPct}%`;
  if (readoutEl) {
    readoutEl.textContent =
      state.lang === "vi"
        ? `${warnFrameRatioPct}% / ngưỡng ${holdLimitPct}%`
        : `${warnFrameRatioPct}% / ${holdLimitPct}% limit`;
  }
  if (gaugeEl) {
    gaugeEl.setAttribute("aria-valuenow", String(warnFrameRatioPct));
  }
  if (fillEl) {
    const ratio = Math.min(1, warnFrameRatioPct / 100);
    fillEl.className = "threshold-fill";
    if (warnFrameRatioPct === 0) fillEl.classList.add("is-clear");
    else if (warnFrameRatioPct >= holdLimitPct) fillEl.classList.add("is-exceeded");
    window.requestAnimationFrame(() => {
      fillEl.style.transform = `scaleX(${ratio.toFixed(3)})`;
    });
  }
}


let _spatialAtlas = null;
function getSpatialAtlas() {
  if (!_spatialAtlas) {
    _spatialAtlas = createSpatialAtlas({
      $,
      state,
      t,
      warningKey,
      prefersReducedMotion,
      jumpToInspectWithFilter,
      selectError,
      selectCleanFrame,
      switchView,
      withViewTransition,
    });
  }
  return _spatialAtlas;
}
function scheduleFrameLoupe(btn) { return getSpatialAtlas().scheduleFrameLoupe(btn); }
function hideFrameLoupe() { return getSpatialAtlas().hideFrameLoupe(); }
function showFrameLoupe(btn) { return getSpatialAtlas().showFrameLoupe(btn); }
function updateSpatialHudAndCrossLit() { return getSpatialAtlas().updateSpatialHudAndCrossLit(); }
function renderSpatialMap(pulseTime = 0) { return getSpatialAtlas().renderSpatialMap(pulseTime); }
function initSpatialCanvas() { return getSpatialAtlas().initSpatialCanvas(); }

let _inspectMod = null;
let _inspectModPromise = null;
function ensureInspectModule() {
  if (_inspectMod) return Promise.resolve(_inspectMod);
  if (!_inspectModPromise) {
    _inspectModPromise = import("/static/modules/inspect_view.js").then(({ createInspectView }) => {
      _inspectMod = createInspectView({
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
      });
      return _inspectMod;
    });
  }
  return _inspectModPromise;
}

let _triageMod = null;
let _triageModPromise = null;
function ensureTriageModule() {
  if (_triageMod) return Promise.resolve(_triageMod);
  if (!_triageModPromise) {
    _triageModPromise = import("/static/modules/triage_view.js").then(({ createTriageView }) => {
      _triageMod = createTriageView({ $, state, t, escapeHtml, warningKey });
      return _triageMod;
    });
  }
  return _triageModPromise;
}

let _lastDecisionArgs = null;
function renderDecisionView(errCount, unreviewedWarnCount, totalFrames) {
  _lastDecisionArgs = [errCount, unreviewedWarnCount, totalFrames];
  // Always keep Overview RELEASE rule summary & Export JSON button emphasis fresh synchronously
  const summaryLine = $("decision-summary-line");
  const exportJsonBtn = $("btn-export-json");
  const decision = String(state.gateDecision || "IDLE").toUpperCase();
  const limitPct = Math.max(1, Math.min(100, Number(state.lastRunWarnHoldPct || 10)));
  if (summaryLine) {
    summaryLine.textContent =
      state.lang === "vi"
        ? `Tiêu chí RELEASE: 0 ERROR · <${limitPct}% frame WARNING chưa duyệt (${totalFrames} frame)`
        : `RELEASE rule: 0 ERROR · <${limitPct}% unreviewed WARNING frames (${totalFrames} frames)`;
  }
  if (exportJsonBtn) {
    exportJsonBtn.className = decision === "RELEASE" ? "btn-primary" : "btn-outline";
  }
  const activeView = $("orca-shell")?.getAttribute("data-active-view");
  if (_triageMod) {
    _triageMod.renderDecisionView(errCount, unreviewedWarnCount, totalFrames);
  } else if (activeView === "triage") {
    ensureTriageModule().then((m) => m.renderDecisionView(errCount, unreviewedWarnCount, totalFrames));
  }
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
    const sync = (markDirty = false) => {
      label.textContent = fmt(slider.value);
      if (markDirty && state.sessionId) setSettingsDirty(true);
    };
    slider.addEventListener("input", () => sync(true));
    sync(false);
  }
}

function applyTransform() {
  const img = $("overlay-img");
  const indicator = $("zoom-indicator");
  if (img) {
    img.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
  }
  if (indicator) {
    const actualSizeScale = getActualSizeScale();
    if (state.zoomMode === "fit") {
      const fitPct = actualSizeScale ? Math.round((1 / actualSizeScale) * 100) : 100;
      indicator.textContent = `${Math.max(10, Math.min(400, fitPct))}%`;
    } else if (state.zoomMode === "actual") {
      indicator.textContent = "100%";
    } else {
      const zoomPercent = actualSizeScale ? (state.zoom / actualSizeScale) * 100 : state.zoom * 100;
      indicator.textContent = `${Math.round(zoomPercent)}%`;
    }
  }
}

function getActualSizeScale() {
  const img = $("overlay-img");
  if (!img || !img.naturalWidth || !img.clientWidth) return null;
  return img.naturalWidth / img.clientWidth;
}

function resetZoom() {
  state.zoom = 1.0;
  state.zoomMode = "fit";
  state.panX = 0;
  state.panY = 0;
  applyTransform();
}

function zoomToActualSize() {
  const actualSizeScale = getActualSizeScale();
  if (!actualSizeScale) return;
  state.zoom = actualSizeScale;
  state.zoomMode = "actual";
  state.panX = 0;
  state.panY = 0;
  applyTransform();
}

function toggleFitAndActualSize() {
  if (state.zoomMode === "actual") {
    resetZoom();
  } else {
    zoomToActualSize();
  }
}

function bindViewportPanZoom() {
  const wrap = $("viewport-canvas-wrap");
  const img = $("overlay-img");
  const coordsEl = $("status-coords");
  const resetBtn = $("btn-zoom-reset");

  if (wrap && typeof ResizeObserver === "function") {
    const vpRo = new ResizeObserver(() => applyTransform());
    vpRo.observe(wrap);
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", resetZoom);
    resetBtn.addEventListener("dblclick", zoomToActualSize);
  }
  if (img) {
    img.addEventListener("dragstart", (e) => e.preventDefault());
    img.addEventListener("dblclick", (e) => {
      e.preventDefault();
      toggleFitAndActualSize();
    });
  }
  if (!wrap) return;

  wrap.addEventListener(
    "wheel",
    (e) => {
      if (!img || img.classList.contains("is-hidden")) return;
      e.preventDefault();
      const delta = e.deltaY < 0 ? 0.15 : -0.15;
      state.zoom = Math.min(5.0, Math.max(0.5, Number((state.zoom + delta).toFixed(2))));
      state.zoomMode = "custom";
      applyTransform();
    },
    { passive: false }
  );

  let activePointerId = null;

  wrap.addEventListener("pointerdown", (e) => {
    if (!img || img.classList.contains("is-hidden")) return;
    if (e.button !== 0 || activePointerId !== null) return;
    activePointerId = e.pointerId;
    state.isDragging = true;
    state.dragStartX = e.clientX;
    state.dragStartY = e.clientY;
    state.panStartX = state.panX;
    state.panStartY = state.panY;
    try {
      wrap.setPointerCapture?.(e.pointerId);
    } catch (_) {
      // ignore if capture is unsupported
    }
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
    if (!state.isDragging || (activePointerId !== null && e.pointerId !== activePointerId)) return;
    state.panX = state.panStartX + (e.clientX - state.dragStartX);
    state.panY = state.panStartY + (e.clientY - state.dragStartY);
    applyTransform();
  });

  const endDrag = (e) => {
    if (!state.isDragging) return;
    if (e && typeof e.pointerId === "number" && activePointerId !== null && e.pointerId !== activePointerId) {
      return;
    }
    const pid = activePointerId;
    activePointerId = null;
    state.isDragging = false;
    wrap.style.cursor = "";
    if (pid !== null) {
      try {
        if (wrap.hasPointerCapture?.(pid)) wrap.releasePointerCapture(pid);
      } catch (_) {
        // ignore release errors
      }
    }
  };
  window.addEventListener("pointerup", endDrag);
  window.addEventListener("pointercancel", endDrag);
  wrap.addEventListener("lostpointercapture", endDrag);
  window.addEventListener("blur", () => endDrag());
}

function renderViewportTabs() {
  if (_inspectMod) {
    _inspectMod.renderViewportTabs();
  } else if ($("orca-shell")?.getAttribute("data-active-view") === "workbench") {
    ensureInspectModule().then((m) => m.renderViewportTabs());
  }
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
    if (empty) {
      empty.classList.add("is-hidden");
      const titleEl = empty.querySelector(".empty-title");
      const subEl = empty.querySelector(".empty-sub");
      if (titleEl) titleEl.textContent = t("empty_frame_title");
      if (subEl) subEl.textContent = t("empty_frame_sub");
    }
    if (state.zoomMode === "actual") {
      state.zoom = getActualSizeScale() || state.zoom;
    }
    applyTransform();
  };
  img.onerror = () => {
    if (seq !== state.overlaySeq) return;
    img.classList.add("is-hidden");
    if (empty) {
      const titleEl = empty.querySelector(".empty-title");
      const subEl = empty.querySelector(".empty-sub");
      if (titleEl) titleEl.textContent = t("overlay_err_title");
      if (subEl) subEl.textContent = t("overlay_err_sub");
      empty.classList.remove("is-hidden");
    }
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

function selectError(origIndex, { scrollIntoView = true } = {}) {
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
    `<option value="ALL">${escapeHtml(t("opt_all_cats"))}</option>` +
    categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");

  if (categories.includes(prev)) {
    select.value = prev;
  }
}

function applyFiltersAndRender() {
  const sev = $("filter-severity")?.value || "ALL";
  const cat = $("filter-category")?.value || "ALL";
  const query = ($("input-search")?.value || "").trim().toLowerCase();

  const clearBtn = $("btn-clear-filters");
  if (clearBtn) {
    clearBtn.classList.toggle(
      "is-hidden",
      sev === "ALL" && cat === "ALL" && !query && !state.filterExactRule && !state.filterExactClass
    );
  }

  const indices = [];
  for (let i = 0; i < state.errors.length; i += 1) {
    const err = state.errors[i];
    if (sev !== "ALL" && err.severity !== sev) continue;
    if (cat !== "ALL" && err.qc_category !== cat) continue;
    if (state.filterExactRule && err.error_type !== state.filterExactRule) continue;
    if (state.filterExactClass && err.class_name !== state.filterExactClass) continue;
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

function jumpToInspectWithFilter({ severity = "ALL", search = "", exactRule = "", exactClass = "" } = {}) {
  const sevEl = $("filter-severity");
  const catEl = $("filter-category");
  const searchEl = $("input-search");
  state.filterExactRule = exactRule;
  state.filterExactClass = exactClass;
  if (sevEl) sevEl.value = severity;
  if (catEl) catEl.value = "ALL";
  if (searchEl) searchEl.value = search;

  switchView("workbench");
  applyFiltersAndRender();
  if (state.filteredIndices.length > 0) {
    selectError(state.filteredIndices[0], { scrollIntoView: true });
  }
}

function renderProblemsList() {
  const countEl = $("problems-count");
  if (countEl) countEl.textContent = String(state.filteredIndices.length);
  if (_inspectMod) {
    _inspectMod.renderProblemsList();
  } else if ($("orca-shell")?.getAttribute("data-active-view") === "workbench") {
    ensureInspectModule().then((m) => m.renderProblemsList());
  }
}

function renderInspector() {
  if (_inspectMod) {
    _inspectMod.renderInspector();
  } else if ($("orca-shell")?.getAttribute("data-active-view") === "workbench") {
    ensureInspectModule().then((m) => m.renderInspector());
  }
}

function renderBarChart(containerId, items, { filterKind }) {
  const el = $(containerId);
  if (!el) return;
  if (!items.length) {
    el.innerHTML = `<div class="empty-state empty-compact"><p class="empty-sub">${state.lang === "vi" ? "Chưa ghi nhận lỗi nào." : "No findings recorded."}</p></div>`;
    return;
  }
  const totalCount = Math.max(1, items.reduce((acc, item) => acc + item.count, 0));
  el.innerHTML = items
    .map((item, idx) => {
      const sharePct = Math.round((item.count / totalCount) * 100);
      const barPct = Math.max(6, sharePct);
      const delay = Math.min(idx * 45, 225);
      const fillClass =
        item.severity === "ERROR"
          ? "fill-error"
          : item.severity === "WARNING"
          ? "fill-warn"
          : "fill-accent";
      const sevBadge =
        item.severity === "ERROR"
          ? '<span class="sev-pill sev-error">ERROR</span>'
          : item.severity === "WARNING"
          ? '<span class="sev-pill sev-warning">WARN</span>'
          : "";
      const wrappedLabel = escapeHtml(item.label).replace(/_/g, "_<wbr>");
      return (
        `<button type="button" class="bar-queue-btn" data-chart-filter="${escapeHtml(item.label)}" data-chart-kind="${escapeHtml(filterKind)}" title="Filter Inspect by ${escapeHtml(item.label)}">` +
        `<div class="bar-queue-head">` +
        `<span class="bar-queue-label mono">${wrappedLabel}</span>` +
        `<span class="bar-queue-right">${sevBadge}<span class="bar-queue-count mono">${item.count} · ${sharePct}%</span></span>` +
        `</div>` +
        `<div class="bar-track"><div class="bar-fill ${fillClass}" style="width:${barPct}%;--stagger:${delay}ms;"></div></div>` +
        `</button>`
      );
    })
    .join("");

  el.querySelectorAll("[data-chart-filter]").forEach((btn) => {
    const value = btn.getAttribute("data-chart-filter") || "";
    const kind = btn.getAttribute("data-chart-kind") || "";
    const setFilter = () => {
      state.spatialFilter = { kind, value };
      renderSpatialMap();
    };
    const clearFilter = () => {
      if (state.spatialFilter && state.spatialFilter.value === value && state.spatialFilter.kind === kind) {
        state.spatialFilter = null;
        renderSpatialMap();
      }
    };
    btn.addEventListener("mouseenter", setFilter);
    btn.addEventListener("focus", setFilter);
    btn.addEventListener("mouseleave", clearFilter);
    btn.addEventListener("blur", clearFilter);
    btn.addEventListener("click", () => {
      state.spatialFilter = null;
      if (kind === "rule") {
        jumpToInspectWithFilter({ severity: "ALL", exactRule: value });
      } else if (kind === "class") {
        jumpToInspectWithFilter({ severity: "ALL", exactClass: value });
      } else {
        jumpToInspectWithFilter({ severity: "ALL", search: value });
      }
    });
  });
}

function renderAnalytics() {
  const byTypeMap = new Map();
  const byClassMap = new Map();

  for (const err of state.errors) {
    const t = err.error_type || "UNKNOWN";
    const c = err.class_name || "(none)";

    const existingType = byTypeMap.get(t) || { label: t, count: 0, hasError: false };
    existingType.count += 1;
    if (err.severity === "ERROR") existingType.hasError = true;
    byTypeMap.set(t, existingType);

    const existingClass = byClassMap.get(c) || { label: c, count: 0 };
    existingClass.count += 1;
    byClassMap.set(c, existingClass);
  }

  const byTypeItems = Array.from(byTypeMap.values())
    .map((item) => ({
      label: item.label,
      count: item.count,
      severity: item.hasError ? "ERROR" : "WARNING",
    }))
    .sort((a, b) => b.count - a.count);

  const byClassItems = Array.from(byClassMap.values())
    .map((item) => ({ label: item.label, count: item.count, severity: "ACCENT" }))
    .sort((a, b) => b.count - a.count);

  const propBar = $("severity-proportion-bar");
  const legRuleErr = $("legend-rule-err");
  const legRuleWarn = $("legend-rule-warn");
  const errTotal = state.errors.filter((e) => e.severity === "ERROR").length;
  const warnTotal = state.errors.filter((e) => e.severity === "WARNING").length;
  const sum = errTotal + warnTotal;
  const errPct = sum > 0 ? Math.round((errTotal / sum) * 100) : 0;
  const warnPct = sum > 0 ? 100 - errPct : 0;

  if (legRuleErr) legRuleErr.textContent = sum > 0 ? `ERROR ${errTotal} (${errPct}%)` : "ERROR 0";
  if (legRuleWarn) legRuleWarn.textContent = sum > 0 ? `WARNING ${warnTotal} (${warnPct}%)` : "WARNING 0";

  if (propBar) {
    if (sum === 0) {
      propBar.setAttribute("aria-label", "0 errors, 0 warnings (clean)");
      propBar.innerHTML = '<div class="prop-seg seg-pass" style="width:100%;"></div>';
    } else {
      propBar.setAttribute("aria-label", `${errTotal} errors (${errPct}%), ${warnTotal} warnings (${warnPct}%)`);
      propBar.innerHTML =
        (errPct > 0 ? `<div class="prop-seg seg-error" style="width:${errPct}%;" title="${errTotal} errors (${errPct}%)"></div>` : "") +
        (warnPct > 0 ? `<div class="prop-seg seg-warn" style="width:${warnPct}%;" title="${warnTotal} warnings (${warnPct}%)"></div>` : "");
    }
  }

  renderBarChart("chart-by-type", byTypeItems, { filterKind: "rule" });
  renderBarChart("chart-by-class", byClassItems, { filterKind: "class" });
  renderSpatialMap();
}

/* ==========================================================================
   Overdrive 1: View Transitions & Optical Film-Loupe
   ========================================================================== */
function prefersReducedMotion() {
  return Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

function withViewTransition(updateFn, { morphSourceEl = null } = {}) {
  if (typeof document.startViewTransition !== "function" || prefersReducedMotion()) {
    updateFn();
    return;
  }
  const targetStage = $("viewport-canvas-wrap");
  if (morphSourceEl) {
    morphSourceEl.style.viewTransitionName = "overlay-stage";
  }
  const transition = document.startViewTransition(() => {
    if (morphSourceEl) {
      morphSourceEl.style.viewTransitionName = "";
    }
    updateFn();
    if (morphSourceEl && targetStage) {
      targetStage.style.viewTransitionName = "overlay-stage";
    }
  });
  transition.ready?.catch(() => {});
  transition.finished
    .catch(() => {})
    .finally(() => {
      if (targetStage) targetStage.style.viewTransitionName = "";
      if (morphSourceEl) morphSourceEl.style.viewTransitionName = "";
    });
}

function renderConsistency() {
  const tbody = $("consistency-tbody");
  if (!tbody) return;

  if (!state.consistencyStats.length) {
    tbody.innerHTML =
      '<tr><td colspan="5" style="text-align:center;color:var(--survey-ink-dim);">No consistency statistics available.</td></tr>';
    return;
  }

  const maxArea = Math.max(
    1,
    ...state.consistencyStats.map((r) => Number(r.median_area_px2) || 0)
  );

  const meterHtml = (pct, label, delay, warn = false) =>
    `<div class="meter-cell">` +
    `<div class="meter-track"><div class="meter-fill${warn ? " meter-warn" : ""}" style="width:${pct}%;--stagger:${delay}ms;"></div></div>` +
    `<span class="meter-val mono${warn ? " text-warn" : ""}">${warn ? "! " : ""}${escapeHtml(label)}</span>` +
    `</div>`;

  tbody.innerHTML = state.consistencyStats
    .map((row, idx) => {
      const delay = Math.min(idx * 35, 210);
      const rawArea = row.median_area_px2;
      let areaHtml = '<span class="muted-cell">--</span>';
      if (rawArea !== null && rawArea !== undefined) {
        const num = Number(rawArea);
        if (num === 0) {
          areaHtml = '<span class="muted-cell">N/A (polygon/mask)</span>';
        } else {
          const areaPct = Math.max(4, Math.round((num / maxArea) * 100));
          areaHtml = meterHtml(areaPct, num.toLocaleString("en-US", { maximumFractionDigits: 0 }), delay, false);
        }
      }
      const occPct =
        row.occluded_rate !== null && row.occluded_rate !== undefined
          ? Math.round(Number(row.occluded_rate) * 100)
          : null;
      const truncPct =
        row.truncated_rate !== null && row.truncated_rate !== undefined
          ? Math.round(Number(row.truncated_rate) * 100)
          : null;

      const occHtml = occPct === null ? '<span class="muted-cell">--</span>' : meterHtml(occPct, `${occPct}%`, delay, occPct >= 50);
      const truncHtml = truncPct === null ? '<span class="muted-cell">--</span>' : meterHtml(truncPct, `${truncPct}%`, delay, truncPct >= 50);

      return (
        `<tr>` +
        `<td class="mono">${escapeHtml(row.class_name)}</td>` +
        `<td class="mono num-col">${escapeHtml(Number(row.count).toLocaleString("en-US"))}</td>` +
        `<td>${areaHtml}</td>` +
        `<td>${occHtml}</td>` +
        `<td>${truncHtml}</td>` +
        `</tr>`
      );
    })
    .join("");
}

let spinnerDelayTimer = null;

function setRunningUi(running) {
  const btn = $("btn-run-qc");
  const drawerBtn = $("btn-drawer-run-qc");
  const cancelBtn = $("btn-cancel-qc");
  const spinner = $("run-qc-spinner");
  const label = $("run-qc-label");
  if (spinnerDelayTimer) {
    window.clearTimeout(spinnerDelayTimer);
    spinnerDelayTimer = null;
  }
  if (btn) {
    btn.disabled = running;
    btn.setAttribute("aria-busy", running ? "true" : "false");
  }
  if (drawerBtn) drawerBtn.disabled = running;
  if (cancelBtn) cancelBtn.classList.toggle("is-hidden", !running);
  if (spinner) {
    if (running) {
      spinnerDelayTimer = window.setTimeout(() => {
        spinner.classList.remove("is-hidden");
      }, 150);
    } else {
      spinner.classList.add("is-hidden");
    }
  }
  if (label) label.textContent = running ? t("nav_running") : t("nav_run_qc");
}

async function hydrateInspectSelection() {
  state.inspectPendingHydrate = false;
  await ensureInspectModule();
  renderProblemsList();
  if (state.selectedErrorIndex !== null && state.errors[state.selectedErrorIndex]) {
    renderViewportTabs();
    renderInspector();
    loadOverlay({ errorIndex: state.selectedErrorIndex });
  } else if (state.filteredIndices.length > 0) {
    selectError(state.filteredIndices[0], { scrollIntoView: false });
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
}

function renderQCResult(data, latencyMs, { silent = false, restored = false } = {}) {
  state.sessionId = data.session_id;
  state.cvatContext = data.cvat_context || null;
  state.loupeCache.clear();
  state.spatialHoverIdx = null;
  state.spatialFilter = null;
  state.profile = data.profile;
  state.datasetFormat = data.dataset_format;
  state.configSha256 = data.config_sha256 || "";
  state.gateDecision = data.gate_decision || "IDLE";
  state.summary = data.summary || {};
  state.errors = Array.isArray(data.errors) ? data.errors : [];
  state.frameList = Array.isArray(data.frame_list) ? data.frame_list : [];
  state.consistencyStats = Array.isArray(data.consistency_stats) ? data.consistency_stats : [];
  state.reviewedWarnings = data.reviewed_warnings || {};
  state.latencyMs = latencyMs;
  state.lastRunWarnHoldPct = Number($("slider-warn-hold")?.value || 10);
  state.selectedErrorIndex = null;
  state.activeFrameId = state.frameList[0]?.frame_id || null;
  setSettingsDirty(false);

  if (!restored) {
    try {
      window.localStorage.setItem(LAST_SESSION_STORAGE_KEY, state.sessionId);
    } catch (_) {
      // Session restoration is best-effort when browser storage is unavailable.
    }
  }
  if ($("select-profile")) $("select-profile").value = state.profile;
  if ($("select-format")) $("select-format").value = state.datasetFormat;
  syncInsSegVisibility();

  const srcLabel = $("active-source-label");
  if (srcLabel && typeof data.source_name === "string" && data.source_name) {
    if (data.source_name.startsWith("cvat://")) {
      setActiveSourceDisplay(data.source_name);
    } else if (data.source_name === "demo_sample") {
      setActiveSourceDisplay("");
    } else {
      const matchedPreset = state.presets.find((p) => p.id === state.activePresetId);
      setActiveSourceDisplay(matchedPreset?.label || data.source_name);
    }
  }

  const warnBanner = $("images-dir-warning");
  const globalWarn = $("global-images-warning");
  const globalWarnText = $("global-images-warning-text");
  if (data.images_dir_warning) {
    if (warnBanner) {
      warnBanner.textContent = data.images_dir_warning;
      warnBanner.classList.remove("is-hidden");
    }
    if (globalWarn && globalWarnText) {
      globalWarnText.textContent = data.images_dir_warning;
      globalWarn.classList.remove("is-hidden");
    }
  } else {
    if (warnBanner) {
      warnBanner.textContent = "";
      warnBanner.classList.add("is-hidden");
    }
    if (globalWarn) globalWarn.classList.add("is-hidden");
  }

  if ($("btn-export-csv")) $("btn-export-csv").disabled = false;
  if ($("btn-export-json")) $("btn-export-json").disabled = false;
  if ($("btn-cvat-disconnect")) $("btn-cvat-disconnect").disabled = !Boolean(state.cvatContext);

  populateCategoryFilter();
  updateGateAndTelemetry();
  renderAnalytics();
  renderConsistency();
  const activeView = $("orca-shell")?.getAttribute("data-active-view") || "overview";
  applyFiltersAndRender();
  if (activeView === "triage") {
    loadCasesInbox();
  }
  if (activeView === "workbench") {
    hydrateInspectSelection();
  } else {
    state.inspectPendingHydrate = true;
  }

  window.dispatchEvent(
    new CustomEvent("orca:session-updated", {
      detail: {
        sessionId: state.sessionId,
        sourceName: data.source_name || "",
        gateDecision: state.gateDecision,
        errors: state.errors,
        frameList: state.frameList,
      },
    })
  );

  if (!silent) {
    showToast(`${t("toast_qc_done")} ${state.gateDecision}`, "info");
  } else if (restored) {
    showToast(t("toast_restored_run"), "info");
  }
}

async function restoreLastRun() {
  let sessionId = "";
  try {
    sessionId = window.localStorage.getItem(LAST_SESSION_STORAGE_KEY) || "";
  } catch (_) {
    return false;
  }
  if (!sessionId) return false;

  try {
    const startedAt = performance.now();
    const response = await fetch(`/api/session/${encodeURIComponent(sessionId)}`);
    if (response.status === 404) {
      window.localStorage.removeItem(LAST_SESSION_STORAGE_KEY);
      return false;
    }
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    renderQCResult(await response.json(), performance.now() - startedAt, { silent: true, restored: true });
    return true;
  } catch (err) {
    showToast(`Could not restore previous QC run: ${err?.message || err}`, "error");
    return true;
  }
}

async function runQC({ silent = false } = {}) {
  if (!silent && state.cvatContext && state.cvatContext.job_id) {
    if ($("input-cvat-job-id") && !$("input-cvat-job-id").value) {
      $("input-cvat-job-id").value = String(state.cvatContext.job_id);
    }
    if ($("input-cvat-url") && state.cvatContext.base_url) {
      $("input-cvat-url").value = state.cvatContext.base_url;
    }
    await pullCvatAndRunQC();
    return;
  }
  if (state.runController) {
    state.runController.abort();
  }
  state.cvatContext = null;
  const controller = new AbortController();
  state.runController = controller;
  setRunningUi(true);

  try {
    if (!state.useDemo && state.uploadedFile && state.uploadSavePromise) {
      const uploadSaved = await state.uploadSavePromise;
      if (!uploadSaved) {
        throw new Error("Cannot start QC because the uploaded file was not saved for recovery.");
      }
    }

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

    if (state.activeGuideline) {
      fd.append("guideline_config", JSON.stringify(state.activeGuideline.config));
      fd.append("guideline_id", state.activeGuideline.guideline.id);
      fd.append("guideline_version", state.activeGuideline.guideline.version);
    }

    if (state.activePresetId) {
      fd.append("preset_id", state.activePresetId);
    } else if (!state.useDemo && state.uploadedFile) {
      fd.append("file", state.uploadedFile);
    }

    const t0 = performance.now();
    const resp = await fetch("/api/run", {
      method: "POST",
      body: fd,
      signal: controller.signal,
    });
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

    renderQCResult(await resp.json(), t1 - t0, { silent });
  } catch (err) {
    if (err?.name === "AbortError") {
      showToast("QC run cancelled.", "info");
    } else {
      showToast(`Run QC error: ${err?.message || err}`, "error");
    }
  } finally {
    if (state.runController === controller) {
      state.runController = null;
    }
    setRunningUi(false);
  }
}

const CVAT_HISTORY_KEY = "t022_cvat_history";
const CVAT_TOKEN_KEY = "t022_cvat_token";
const CVAT_REMEMBER_KEY = "t022_cvat_remember";

function syncCvatTokenPersistence() {
  const remember = Boolean($("chk-cvat-remember")?.checked);
  const token = ($("input-cvat-token")?.value || "").trim();
  const baseUrl = ($("input-cvat-url")?.value || "").trim();
  try {
    window.localStorage.setItem(CVAT_REMEMBER_KEY, remember ? "1" : "0");
    if (remember) {
      if (token) window.localStorage.setItem(CVAT_TOKEN_KEY, token);
      if (baseUrl) window.localStorage.setItem("t022_cvat_last_url", baseUrl);
    } else {
      window.localStorage.removeItem(CVAT_TOKEN_KEY);
    }
  } catch (_) {
    // ignore storage errors
  }
}

function loadCvatHistory() {
  try {
    const raw = window.localStorage.getItem(CVAT_HISTORY_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function renderCvatHistory() {
  const wrap = $("cvat-history-wrap");
  const list = $("cvat-history-list");
  if (!wrap || !list) return;

  const items = loadCvatHistory();
  if (!items.length) {
    wrap.classList.add("is-hidden");
    list.innerHTML = "";
    return;
  }

  wrap.classList.remove("is-hidden");
  list.innerHTML = items
    .map(
      (item, idx) =>
        `<button type="button" class="cvat-history-item" data-cvat-hist-idx="${idx}">` +
        `<span class="mono">Job #${escapeHtml(item.jobId)}</span>` +
        `<span class="cvat-history-sub mono">${escapeHtml(item.gateDecision || item.profile || "")}</span>` +
        `</button>`
    )
    .join("");

  list.querySelectorAll("[data-cvat-hist-idx]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.getAttribute("data-cvat-hist-idx"));
      const item = items[idx];
      if (!item) return;
      if ($("input-cvat-url") && item.baseUrl) $("input-cvat-url").value = item.baseUrl;
      if ($("input-cvat-job-id") && item.jobId) $("input-cvat-job-id").value = String(item.jobId);
      if ($("select-profile") && item.profile) $("select-profile").value = item.profile;
      await pullCvatAndRunQC();
    });
  });
}

function saveCvatHistoryEntry({ baseUrl, jobId, profile, gateDecision }) {
  syncCvatTokenPersistence();
  const existing = loadCvatHistory().filter(
    (entry) => !(String(entry.jobId) === String(jobId) && entry.baseUrl === baseUrl)
  );
  const updated = [{ baseUrl, jobId, profile, gateDecision }, ...existing].slice(0, 8);
  try {
    window.localStorage.setItem(CVAT_HISTORY_KEY, JSON.stringify(updated));
  } catch (_) {
    // ignore storage errors
  }
  renderCvatHistory();
}

function clearCvatHistory() {
  try {
    window.localStorage.removeItem(CVAT_HISTORY_KEY);
    window.localStorage.removeItem(CVAT_TOKEN_KEY);
  } catch (_) {
    // ignore storage errors
  }
  if ($("input-cvat-token")) $("input-cvat-token").value = "";
  renderCvatHistory();
  showToast("Cleared CVAT session history.", "info");
}

function restoreCvatSessionPrefs() {
  try {
    const rememberRaw = window.localStorage.getItem(CVAT_REMEMBER_KEY);
    const remember = rememberRaw !== "0";
    if ($("chk-cvat-remember")) $("chk-cvat-remember").checked = remember;

    const lastUrl = window.localStorage.getItem("t022_cvat_last_url");
    if (lastUrl && $("input-cvat-url")) $("input-cvat-url").value = lastUrl;

    if (remember) {
      const savedToken = window.localStorage.getItem(CVAT_TOKEN_KEY);
      if (savedToken && $("input-cvat-token")) $("input-cvat-token").value = savedToken;
    }

    const hist = loadCvatHistory();
    if (hist[0] && $("input-cvat-job-id") && !$("input-cvat-job-id").value) {
      $("input-cvat-job-id").value = String(hist[0].jobId);
    }
  } catch (_) {
    // ignore storage errors
  }
  renderCvatHistory();
}

async function disconnectCvatToDemo() {
  state.cvatContext = null;
  state.activePresetId = "";
  state.uploadedFile = null;
  state.useDemo = true;
  if ($("select-preset")) $("select-preset").value = "";
  if ($("input-file")) $("input-file").value = "";
  setActiveSourceDisplay("");
  if ($("select-format")) $("select-format").value = "cvat_xml";
  syncInsSegVisibility();
  if ($("btn-cvat-disconnect")) $("btn-cvat-disconnect").disabled = true;
  setCvatStatus("Disconnected — reverted to Demo Sample");
  setSidebarOpen(false);
  await runQC();
}

function buildCvatHeaders() {
  const headers = { "Content-Type": "application/json" };
  const token = ($("input-cvat-token")?.value || "").trim();
  if (token) {
    headers["X-CVAT-Token"] = token;
  }
  return headers;
}

function setCvatStatus(message, kind = "") {
  const el = $("cvat-conn-status");
  if (!el) return;
  el.textContent = message;
  el.classList.remove("cvat-status-ok", "cvat-status-error");
  if (kind === "ok") el.classList.add("cvat-status-ok");
  if (kind === "error") el.classList.add("cvat-status-error");
}

async function testCvatConnection() {
  const baseUrl = ($("input-cvat-url")?.value || "http://localhost:8080").trim();
  const btn = $("btn-cvat-test");
  if (btn) btn.disabled = true;
  setCvatStatus("Testing CVAT connection...");

  try {
    const resp = await fetch("/api/cvat/test", {
      method: "POST",
      headers: buildCvatHeaders(),
      body: JSON.stringify({ base_url: baseUrl }),
    });
    const body = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const detail = body.detail || `HTTP ${resp.status}`;
      setCvatStatus(`Error: ${detail}`, "error");
      showToast(`CVAT test failed: ${detail}`, "error");
      return;
    }
    syncCvatTokenPersistence();
    const ver = body.cvat_version ? ` (v${body.cvat_version})` : "";
    setCvatStatus(`Connected: ${body.base_url || baseUrl}${ver}`, "ok");
    showToast("CVAT connection OK.", "info");
  } catch (err) {
    const msg = err?.message || String(err);
    setCvatStatus(`Error: ${msg}`, "error");
    showToast(`CVAT test error: ${msg}`, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function pullCvatAndRunQC() {
  const baseUrl = ($("input-cvat-url")?.value || "http://localhost:8080").trim();
  const jobIdRaw = ($("input-cvat-job-id")?.value || "").trim();
  const jobId = Number.parseInt(jobIdRaw, 10);
  if (!Number.isInteger(jobId) || jobId < 1) {
    setCvatStatus("Enter a valid Job ID (>= 1).", "error");
    showToast("Please enter a valid CVAT Job ID (>= 1).", "error");
    $("input-cvat-job-id")?.focus();
    return;
  }

  if (state.runController) {
    state.runController.abort();
  }
  const controller = new AbortController();
  state.runController = controller;
  setRunningUi(true);
  const btn = $("btn-cvat-pull");
  if (btn) btn.disabled = true;
  setCvatStatus(`Pulling job #${jobId}...`);

  try {
    const payload = {
      base_url: baseUrl,
      job_id: jobId,
      profile: $("select-profile")?.value || "cvat_bbox_polygon_polyline",
      fetch_images: true,
      tolerance_px: Number($("slider-tol")?.value || "1.0"),
      min_width_px: Number($("slider-min-w")?.value || "8"),
      iou_error_threshold: Number($("slider-dup-iou")?.value || "0.90"),
      warn_ratio_hold_pct: Number($("slider-warn-hold")?.value || "10"),
    };

    const t0 = performance.now();
    const resp = await fetch("/api/cvat/pull", {
      method: "POST",
      headers: buildCvatHeaders(),
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    const t1 = performance.now();

    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try {
        const errBody = await resp.json();
        detail = errBody.detail || detail;
      } catch (_) {
        // ignore JSON parse errors
      }
      setCvatStatus(`Pull failed: ${detail}`, "error");
      showToast(`CVAT pull failed: ${detail}`, "error");
      return;
    }

    const data = await resp.json();
    setCvatStatus(`Loaded job #${jobId}`, "ok");
    saveCvatHistoryEntry({
      baseUrl,
      jobId,
      profile: payload.profile,
      gateDecision: data.gate_decision || "",
    });
    setSidebarOpen(false);
    renderQCResult(data, t1 - t0, { silent: false });
  } catch (err) {
    if (err?.name === "AbortError") {
      setCvatStatus("Cancelled.");
      showToast("CVAT pull cancelled.", "info");
    } else {
      const msg = err?.message || String(err);
      setCvatStatus(`Error: ${msg}`, "error");
      showToast(`CVAT pull error: ${msg}`, "error");
    }
  } finally {
    if (state.runController === controller) {
      state.runController = null;
    }
    if (btn) btn.disabled = false;
    setRunningUi(false);
  }
}

async function submitWarningReview(acknowledged, explicitReason = null, { deferRender = false, explicitIndex = null } = {}) {
  const targetIdx = explicitIndex !== null ? explicitIndex : state.selectedErrorIndex;
  if (!state.sessionId || targetIdx === null) return;
  const err = state.errors[targetIdx];
  if (!err || err.severity !== "WARNING") return;

  const reason =
    explicitReason !== null
      ? String(explicitReason).trim()
      : ($("input-review-reason")?.value || "").trim();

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
    if (!deferRender) {
      updateGateAndTelemetry();
      renderProblemsList();
      renderInspector();
      showToast(
        acknowledged
          ? `Warning acknowledged. Gate: ${state.gateDecision}`
          : `Warning unacknowledged. Gate: ${state.gateDecision}`,
        "info"
      );
    }
  } catch (e) {
    showToast(`Review update error: ${e?.message || e}`, "error");
  }
}

async function acknowledgeAllOpenWarnings() {
  if (!state.sessionId) return;
  const confirmBtn = $("btn-ack-all-confirm");
  const cancelBtn = $("btn-ack-all-cancel");
  const openWarnings = state.errors
    .map((err, idx) => ({ err, idx }))
    .filter(({ err }) => err.severity === "WARNING" && !state.reviewedWarnings[warningKey(err)]);

  if (!openWarnings.length) return;
  if (confirmBtn) confirmBtn.disabled = true;
  if (cancelBtn) cancelBtn.disabled = true;
  try {
    for (let i = 0; i < openWarnings.length; i += 1) {
      if (confirmBtn) confirmBtn.textContent = `${i + 1}/${openWarnings.length}...`;
      await submitWarningReview(true, "Batch acknowledged after review", {
        deferRender: true,
        explicitIndex: openWarnings[i].idx,
      });
    }
    $("ack-all-confirm-bar")?.classList.add("is-hidden");
    updateGateAndTelemetry();
    renderProblemsList();
    renderInspector();
    showToast(
      state.lang === "vi"
        ? `Đã duyệt ${openWarnings.length} cảnh báo. Gate: ${state.gateDecision}`
        : `Acknowledged ${openWarnings.length} warnings. Gate: ${state.gateDecision}`,
      "info"
    );
  } finally {
    if (confirmBtn) {
      confirmBtn.disabled = false;
      confirmBtn.textContent = t("btn_confirm_ack_all");
    }
    if (cancelBtn) cancelBtn.disabled = false;
  }
}

async function unacknowledgeAllWarnings() {
  if (!state.sessionId) return;
  const btn = $("btn-unack-all-warnings");
  const ackedWarnings = state.errors
    .map((err, idx) => ({ err, idx }))
    .filter(({ err }) => err.severity === "WARNING" && Boolean(state.reviewedWarnings[warningKey(err)]));
  if (!ackedWarnings.length) return;
  if (btn) btn.disabled = true;
  try {
    for (const { idx } of ackedWarnings) {
      await submitWarningReview(false, "", { deferRender: true, explicitIndex: idx });
    }
    updateGateAndTelemetry();
    renderProblemsList();
    renderInspector();
    showToast(
      state.lang === "vi"
        ? `Đã hoàn tác ${ackedWarnings.length} cảnh báo. Gate: ${state.gateDecision}`
        : `Reverted ${ackedWarnings.length} warnings. Gate: ${state.gateDecision}`,
      "info"
    );
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function copyIssuePayload() {
  const mod = await ensureInspectModule();
  return mod.copyIssuePayload();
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

function switchView(view, { animate = true } = {}) {
  if (!view) return;
  hideFrameLoupe();
  const apply = () => {
    const isDashboardSub = view === "overview" || view === "analytics" || view === "consistency";
    const activeTop = isDashboardSub ? "overview" : view;
    const shell = $("orca-shell");
    if (shell) shell.setAttribute("data-active-view", activeTop);

    document.querySelectorAll(".nav-link[data-view]").forEach((b) => {
      const isActive = b.getAttribute("data-view") === activeTop;
      b.classList.toggle("is-active", isActive);
      if (isActive) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });

    document.querySelectorAll(".workspace-view").forEach((v) => v.classList.remove("is-active"));
    $(`view-${activeTop}`)?.classList.add("is-active");

    if (view === "analytics" || view === "consistency") {
      document.querySelectorAll(".seg-btn[data-view]").forEach((b) => {
        const match = b.getAttribute("data-view") === view;
        b.classList.toggle("is-active", match);
        b.setAttribute("aria-selected", match ? "true" : "false");
      });
      $("view-analytics")?.classList.toggle("is-active", view === "analytics");
      $("view-consistency")?.classList.toggle("is-active", view === "consistency");
    }
    if (isDashboardSub) {
      window.requestAnimationFrame(() => renderSpatialMap());
    }
    if (activeTop === "workbench") {
      if (state.inspectPendingHydrate || !_inspectMod) {
        hydrateInspectSelection().then(() => window.requestAnimationFrame(() => applyTransform()));
      } else {
        window.requestAnimationFrame(() => applyTransform());
      }
    }
    if (activeTop === "triage") {
      ensureTriageModule().then((m) => {
        if (_lastDecisionArgs) m.renderDecisionView(..._lastDecisionArgs);
      });
      loadCasesInbox();
    }
  };
  if (animate) {
    withViewTransition(apply);
  } else {
    apply();
  }
}

function setSidebarOpen(open) {
  const shell = $("orca-shell");
  const sidebar = $("sidebar");
  const toggleBtn = $("btn-toggle-sidebar");
  if (!shell || !sidebar) return;

  shell.classList.toggle("sidebar-collapsed", !open);
  sidebar.classList.toggle("is-collapsed", !open);
  sidebar.setAttribute("aria-hidden", open ? "false" : "true");

  // Focus trap via inert on background landmarks when Settings dialog is open
  const bgLandmarks = [
    shell.querySelector("header.survey-nav"),
    $("main-workspace"),
    shell.querySelector("footer.survey-footer"),
  ];
  for (const el of bgLandmarks) {
    if (!el) continue;
    if (open) el.setAttribute("inert", "");
    else el.removeAttribute("inert");
  }

  if (open) {
    state.lastDrawerTrigger = document.activeElement instanceof HTMLElement ? document.activeElement : toggleBtn;
    sidebar.removeAttribute("inert");
    $("btn-close-sidebar")?.focus();
  } else {
    sidebar.setAttribute("inert", "");
    const restoreEl = state.lastDrawerTrigger || toggleBtn;
    if (restoreEl && typeof restoreEl.focus === "function") restoreEl.focus();
  }
  if (toggleBtn) {
    toggleBtn.setAttribute("aria-expanded", open ? "true" : "false");
  }
}

function highlightActivePresetCard() {
  const navSel = $("nav-preset-select");
  if (navSel) {
    if (state.activePresetId) {
      navSel.value = state.activePresetId;
    } else if (state.useDemo) {
      const demoPreset = state.presets.find((p) => p.id.toLowerCase().includes("demo"));
      navSel.value = demoPreset ? demoPreset.id : "__demo__";
    }
  }
  const grid = $("overview-presets-grid");
  if (!grid) return;
  grid.querySelectorAll(".preset-row").forEach((card) => {
    const id = card.getAttribute("data-preset-id") || "";
    const isDemoCard = id.toLowerCase().includes("demo");
    const isActive = state.activePresetId
      ? id === state.activePresetId
      : state.useDemo && isDemoCard;
    card.classList.toggle("is-active", isActive);
    const badge = card.querySelector(".preset-badge");
    if (badge) {
      const baseLabel = badge.getAttribute("data-base-label") || badge.textContent;
      badge.textContent = isActive ? t("badge_active") : baseLabel;
    }
    const loadBtn = card.querySelector("[data-preset-run]");
    if (loadBtn && !loadBtn.disabled) {
      loadBtn.textContent = isActive ? t("btn_rerun") : t("btn_load");
    }
    const inspectBtn = card.querySelector("[data-preset-inspect]");
    if (inspectBtn && !inspectBtn.disabled) {
      inspectBtn.textContent = t("btn_inspect");
    }
  });
}

function bindNavigationAndActions() {
  document.querySelectorAll("[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.getAttribute("data-view")));
  });

  // WAI-ARIA Tabs ArrowLeft/ArrowRight navigation for Analysis tablist
  document.querySelectorAll('.segmented-control[role="tablist"]').forEach((tablist) => {
    tablist.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
      if (!tabs.length) return;
      const idx = tabs.indexOf(document.activeElement);
      if (idx < 0) return;
      e.preventDefault();
      const next = tabs[(idx + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
      next.focus();
      switchView(next.getAttribute("data-view"));
    });
  });

  // Delegated click handler for Warning Sign-off list (avoids per-render listener rebinding)
  $("decision-warnings-list")?.addEventListener("click", async (e) => {
    const inspectBtn = e.target.closest("[data-dec-inspect]");
    if (inspectBtn) {
      const idx = Number(inspectBtn.getAttribute("data-dec-inspect"));
      if (Number.isInteger(idx)) {
        switchView("workbench");
        selectError(idx, { scrollIntoView: true });
      }
      return;
    }
    const ackBtn = e.target.closest("[data-dec-ack]");
    if (ackBtn) {
      const idx = Number(ackBtn.getAttribute("data-dec-ack"));
      const wasAcked = ackBtn.getAttribute("data-acked") === "1";
      const reasonInput = $("decision-warnings-list")?.querySelector(`[data-dec-reason="${idx}"]`);
      const explicitReason = (reasonInput?.value || "").trim();
      if (Number.isInteger(idx)) {
        state.selectedErrorIndex = idx;
        await submitWarningReview(!wasAcked, explicitReason);
      }
    }
  });

  document.querySelectorAll("[data-view-jump]").forEach((el) => {
    el.addEventListener("click", (e) => {
      if (el.id === "btn-ov-primary") return;
      e.preventDefault();
      switchView(el.getAttribute("data-view-jump"));
    });
  });

  $("btn-legend-error")?.addEventListener("click", () => {
    jumpToInspectWithFilter({ severity: "ERROR", search: "" });
  });
  $("btn-legend-warn")?.addEventListener("click", () => {
    jumpToInspectWithFilter({ severity: "WARNING", search: "" });
  });

  $("btn-ov-primary")?.addEventListener("click", () => {
    const action = $("btn-ov-primary")?.dataset.gateAction || "open-inspect";
    if (action === "inspect-errors") {
      jumpToInspectWithFilter({ severity: "ERROR", search: "" });
    } else if (action === "scroll-warnings") {
      switchView("triage");
    } else {
      switchView("workbench");
    }
  });

  $("btn-toggle-sidebar")?.addEventListener("click", () => {
    const isCollapsed = $("sidebar")?.classList.contains("is-collapsed");
    setSidebarOpen(Boolean(isCollapsed));
  });
  $("btn-close-sidebar")?.addEventListener("click", () => setSidebarOpen(false));
  $("drawer-backdrop")?.addEventListener("click", () => setSidebarOpen(false));

  $("btn-drawer-run-qc")?.addEventListener("click", async () => {
    setSidebarOpen(false);
    await runQC();
  });

  $("btn-cvat-test")?.addEventListener("click", async () => {
    await testCvatConnection();
  });

  $("btn-cvat-pull")?.addEventListener("click", async () => {
    await pullCvatAndRunQC();
  });

  $("btn-cvat-disconnect")?.addEventListener("click", async () => {
    await disconnectCvatToDemo();
  });

  $("chk-cvat-remember")?.addEventListener("change", () => {
    syncCvatTokenPersistence();
  });

  $("btn-cvat-clear-history")?.addEventListener("click", () => {
    clearCvatHistory();
  });

  $("btn-cancel-qc")?.addEventListener("click", () => {
    if (state.runController) state.runController.abort();
  });

  $("btn-dismiss-global-warn")?.addEventListener("click", () => {
    $("global-images-warning")?.classList.add("is-hidden");
  });

  $("btn-overview-upload")?.addEventListener("click", () => {
    setSidebarOpen(true);
    $("input-file")?.focus();
  });

  $("btn-lang-toggle")?.addEventListener("click", () => {
    applyLanguage(state.lang === "vi" ? "en" : "vi");
  });

  $("btn-reset-thresholds")?.addEventListener("click", () => {
    const defs = state.activeGuideline?.defaults || state.config?.defaults || {
      tolerance_px: 1.0,
      min_width_px: 8,
      iou_error_threshold: 0.9,
      warn_ratio_hold_pct: 10,
    };
    setThresholdValues(defs);
    setSettingsDirty(true);
    showToast(state.lang === "vi" ? "Đã khôi phục ngưỡng mặc định." : "Thresholds reset to defaults.", "info");
  });

  $("btn-theme-toggle")?.addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme");
    applyTheme(cur === "dark" ? "light" : "dark");
  });

  const helpDialog = $("help-dialog");
  $("btn-help-open")?.addEventListener("click", () => {
    if (helpDialog && typeof helpDialog.showModal === "function") {
      helpDialog.showModal();
    }
  });
  $("btn-help-close")?.addEventListener("click", () => helpDialog?.close());
  helpDialog?.addEventListener("click", (e) => {
    if (e.target === helpDialog) helpDialog.close();
  });

  $("select-profile")?.addEventListener("change", () => {
    setSettingsDirty(true);
    if (state.uploadedFile) {
      saveUploadedFile(state.uploadedFile).catch((err) =>
        showToast(`Could not save uploaded file settings: ${err?.message || err}`, "error")
      );
    }
  });
  $("select-format")?.addEventListener("change", () => {
    syncInsSegVisibility();
    setSettingsDirty(true);
    if (state.uploadedFile) {
      saveUploadedFile(state.uploadedFile).catch((err) =>
        showToast(`Could not save uploaded file settings: ${err?.message || err}`, "error")
      );
    }
  });

  const guidelineInput = $("input-guideline-file");
  const guidelineDropZone = $("guideline-drop-zone");
  guidelineDropZone?.addEventListener("click", () => guidelineInput?.click());
  guidelineDropZone?.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      guidelineInput?.click();
    }
  });
  for (const eventName of ["dragenter", "dragover"]) {
    guidelineDropZone?.addEventListener(eventName, (event) => {
      event.preventDefault();
      guidelineDropZone.classList.add("is-dragover");
    });
  }
  for (const eventName of ["dragleave", "drop"]) {
    guidelineDropZone?.addEventListener(eventName, (event) => {
      event.preventDefault();
      guidelineDropZone.classList.remove("is-dragover");
    });
  }
  guidelineDropZone?.addEventListener("drop", (event) => {
    const file = event.dataTransfer?.files?.[0];
    if (file) previewGuidelineFile(file);
  });
  guidelineInput?.addEventListener("change", (event) => {
    const file = event.target?.files?.[0];
    if (file) previewGuidelineFile(file);
    guidelineInput.value = "";
  });
  $("btn-apply-guideline")?.addEventListener("click", async () => {
    const guideline = state.pendingGuideline;
    if (!guideline) return;
    setActiveGuideline(guideline);
    try {
      await saveConfirmedGuideline(guideline);
      $("guideline-upload-status").textContent = "Đã xác nhận và lưu guideline cho các lượt QC tiếp theo.";
      showToast("Guideline confirmed for the next QC run.", "info");
    } catch (err) {
      $("guideline-upload-status").textContent =
        `Đã áp dụng, nhưng không lưu được sau khi tải lại: ${err?.message || err}`;
      showToast(`Guideline is active but could not be persisted: ${err?.message || err}`, "error");
    }
  });
  $("btn-clear-guideline")?.addEventListener("click", () => clearActiveGuideline());

  $("input-file")?.addEventListener("change", (e) => {
    const file = e.target?.files?.[0] || null;
    if (file) {
      try {
        window.localStorage.removeItem(LAST_SESSION_STORAGE_KEY);
      } catch (_) {
        // The upload is still saved in IndexedDB when local storage is unavailable.
      }
      state.activePresetId = "";
      const presetSel = $("select-preset");
      if (presetSel) presetSel.value = "";
      state.uploadedFile = file;
      state.useDemo = false;
      const lower = file.name.toLowerCase();
      const fmtSelect = $("select-format");
      if (fmtSelect) {
        if (lower.endsWith(".json")) {
          fmtSelect.value = "bdd100k";
          syncInsSegVisibility();
        } else if (lower.endsWith(".xml")) {
          fmtSelect.value = "cvat_xml";
          syncInsSegVisibility();
        }
      }
      setActiveSourceDisplay(file.name);
      setSettingsDirty(true);
      state.uploadSavePromise = saveUploadedFile(file)
        .then(() => true)
        .catch((err) => {
          showToast(`Uploaded file will not survive refresh: ${err?.message || err}`, "error");
          return false;
        });
    }
  });

  $("btn-use-demo")?.addEventListener("click", () => {
    if (state.activeGuideline && state.activeGuideline.config.dataset.format !== "cvat_xml") {
      showToast("Demo Sample only supports CVAT XML. Choose a matching CVAT guideline or clear the current one.", "error");
      return;
    }
    state.activePresetId = "";
    const presetSel = $("select-preset");
    if (presetSel) presetSel.value = "";
    state.useDemo = true;
    state.uploadedFile = null;
    const fileInput = $("input-file");
    if (fileInput) fileInput.value = "";
    setActiveSourceDisplay("");
    const imgDir = $("input-images-dir");
    if (imgDir && state.config?.default_demo_images_dir) {
      imgDir.value = displayRelativePath(state.config.default_demo_images_dir);
    }
    const fmtSelect = $("select-format");
    if (!state.activeGuideline) {
      if (fmtSelect) fmtSelect.value = "cvat_xml";
      const profileSelect = $("select-profile");
      if (profileSelect) profileSelect.value = state.config?.default_profile || "cvat_bbox_polygon_polyline";
    }
    syncInsSegVisibility();
    setSettingsDirty(true);
    clearSavedUpload().catch((err) =>
      showToast(`Could not clear saved upload: ${err?.message || err}`, "error")
    );
  });

  $("select-preset")?.addEventListener("change", runSelectedPreset);
  $("btn-run-preset")?.addEventListener("click", runSelectedPreset);
  $("btn-run-qc")?.addEventListener("click", () => runQC());
  $("btn-export-csv")?.addEventListener("click", () => triggerExport("csv"));
  $("btn-export-json")?.addEventListener("click", () => triggerExport("json"));

  $("filter-severity")?.addEventListener("change", applyFiltersAndRender);
  $("filter-category")?.addEventListener("change", applyFiltersAndRender);
  $("input-search")?.addEventListener("input", () => {
    state.filterExactRule = "";
    state.filterExactClass = "";
    applyFiltersAndRender();
  });
  $("btn-clear-filters")?.addEventListener("click", () => {
    state.filterExactRule = "";
    state.filterExactClass = "";
    if ($("filter-severity")) $("filter-severity").value = "ALL";
    if ($("filter-category")) $("filter-category").value = "ALL";
    if ($("input-search")) $("input-search").value = "";
    applyFiltersAndRender();
  });

  document.querySelectorAll("[data-warn-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.warningFilter = btn.getAttribute("data-warn-filter") || "all";
      document.querySelectorAll("[data-warn-filter]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-pressed", active ? "true" : "false");
      });
      const errCount = state.errors.filter((e) => e.severity === "ERROR").length;
      const unrev = state.errors.filter(
        (e) => e.severity === "WARNING" && !state.reviewedWarnings[warningKey(e)]
      ).length;
      renderDecisionView(errCount, unrev, state.summary?.total_frames ?? state.frameList.length ?? 0);
    });
  });

  $("btn-ack-all-warnings")?.addEventListener("click", () => {
    $("btn-ack-all-warnings")?.classList.add("is-hidden");
    $("ack-all-confirm-bar")?.classList.remove("is-hidden");
    $("btn-ack-all-confirm")?.focus();
  });
  $("btn-ack-all-cancel")?.addEventListener("click", () => {
    $("ack-all-confirm-bar")?.classList.add("is-hidden");
    $("btn-ack-all-warnings")?.classList.remove("is-hidden");
    $("btn-ack-all-warnings")?.focus();
  });
  $("btn-ack-all-confirm")?.addEventListener("click", acknowledgeAllOpenWarnings);
  $("btn-unack-all-warnings")?.addEventListener("click", unacknowledgeAllWarnings);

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
      hideFrameLoupe();
      if (!$("sidebar")?.classList.contains("is-collapsed")) {
        setSidebarOpen(false);
      }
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

    if (e.key === "1") {
      switchView("overview");
      return;
    }
    if (e.key === "2") {
      switchView("workbench");
      return;
    }
    if (e.key === "3") {
      switchView("triage");
      return;
    }
    if (e.key === "?") {
      const dlg = $("help-dialog");
      if (dlg && typeof dlg.showModal === "function" && !dlg.open) dlg.showModal();
      return;
    }

    const isInspectActive = $("view-workbench")?.classList.contains("is-active");
    if (!isInspectActive) return;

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
    } else if ((e.key === "c" || e.key === "C") && !e.ctrlKey && !e.metaKey && !e.altKey) {
      copyIssuePayload();
    } else if (e.key === "/") {
      e.preventDefault();
      $("input-search")?.focus();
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
      const options = [`<option value="">${t("preset_placeholder")}</option>`];
      for (const p of presets) {
        options.push(`<option value="${escapeHtml(p.id)}">${escapeHtml(p.label)}</option>`);
      }
      presetSel.innerHTML = options.join("");
    }

    const navPresetSel = $("nav-preset-select");
    if (navPresetSel) {
      const navOpts = [];
      if (!presets.some((p) => p.id.toLowerCase().includes("demo"))) {
        navOpts.push(`<option value="__demo__">Demo Sample</option>`);
      }
      for (const p of presets) {
        navOpts.push(`<option value="${escapeHtml(p.id)}">${escapeHtml(p.label)}</option>`);
      }
      navPresetSel.innerHTML = navOpts.join("");
      if (!navPresetSel.dataset.bound) {
        navPresetSel.dataset.bound = "1";
        navPresetSel.addEventListener("change", async () => {
          const val = navPresetSel.value;
          if (!val || val === "__demo__") {
            $("btn-use-demo")?.click();
            await runQC();
            return;
          }
          if ($("select-preset")) $("select-preset").value = val;
          await runSelectedPreset();
        });
      }
    }

    const grid = $("overview-presets-grid");
    if (grid && presets.length > 0) {
      grid.innerHTML = presets
        .map((p) => {
          const shortTag =
            p.profile === "cvat_semantic_seg"
              ? "Profile B"
              : p.profile === "bdd100k"
              ? "Profile C"
              : "Profile A";
          return (
            `<div class="preset-row" data-preset-id="${escapeHtml(p.id)}">` +
            `<div class="preset-row-head">` +
            `<h3 class="preset-title">${escapeHtml(p.label)}</h3>` +
            `<span class="preset-badge mono" data-base-label="${escapeHtml(shortTag)}">${escapeHtml(shortTag)}</span>` +
            `</div>` +
            `<div class="preset-row-foot">` +
            `<span class="preset-meta mono">${escapeHtml(p.dataset_format || "")}</span>` +
            `<div class="preset-actions">` +
            `<button type="button" class="link-action" data-preset-run="${escapeHtml(p.id)}">${escapeHtml(t("btn_load"))}</button>` +
            `<button type="button" class="link-action link-muted" data-preset-inspect="${escapeHtml(p.id)}">${escapeHtml(t("btn_inspect"))}</button>` +
            `</div>` +
            `</div>` +
            `</div>`
          );
        })
        .join("");

      const runPresetFromCard = async (btn, id, openInspect) => {
        if (!id) return;
        btn.disabled = true;
        btn.textContent = t("btn_loading");
        try {
          if ($("select-preset")) $("select-preset").value = id;
          await runSelectedPreset();
          if (openInspect) {
            switchView("workbench");
          } else {
            $("overview-gate-plate")?.scrollIntoView({ behavior: "smooth", block: "start" });
          }
        } finally {
          btn.disabled = false;
          highlightActivePresetCard();
        }
      };

      grid.querySelectorAll("[data-preset-run]").forEach((btn) => {
        btn.addEventListener("click", () => runPresetFromCard(btn, btn.getAttribute("data-preset-run"), false));
      });
      grid.querySelectorAll("[data-preset-inspect]").forEach((btn) => {
        btn.addEventListener("click", () => runPresetFromCard(btn, btn.getAttribute("data-preset-inspect"), true));
      });

      highlightActivePresetCard();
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

  if (
    state.activeGuideline &&
    (preset.profile !== state.activeGuideline.config.dataset.profile ||
      preset.dataset_format !== state.activeGuideline.config.dataset.format)
  ) {
    if ($("select-preset")) $("select-preset").value = "";
    showToast("This preset does not match the confirmed guideline profile and format.", "error");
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
  clearSavedUpload().catch((err) =>
    showToast(`Could not clear saved upload: ${err?.message || err}`, "error")
  );
  const fileInput = $("input-file");
  if (fileInput) fileInput.value = "";
  setActiveSourceDisplay(preset.label);

  await runQC();
}

const _caseIdByFindingKey = new Map();

function findingCaseKey(err) {
  if (!err) return "";
  return `${err.frame_id || ""}|${err.annotation_id ?? ""}|${err.error_type || ""}`;
}

function getActiveCaseIdForError(err) {
  const key = findingCaseKey(err);
  return key ? (_caseIdByFindingKey.get(key) || null) : null;
}

function syncInspectorCaseButtons(caseId) {
  const sendBtn = $("btn-send-message");
  const openBtn = $("btn-open-case");
  const hasCase = Boolean(caseId);
  if (sendBtn) {
    sendBtn.disabled = !hasCase;
    sendBtn.classList.toggle("is-hidden", !hasCase);
  }
  if (openBtn) {
    openBtn.classList.toggle("is-hidden", hasCase);
  }
}

async function syncInspectorCaseForError(err) {
  const threadEl = $("case-discussion-thread");
  const caseId = getActiveCaseIdForError(err);
  syncInspectorCaseButtons(caseId);
  if (!caseId) {
    if (threadEl) {
      threadEl.classList.add("is-hidden");
      threadEl.innerHTML = "";
    }
    return;
  }
  await renderCaseDiscussionThread(caseId);
}

function getActorInfo() {
  const role = $("select-actor-role")?.value || "Annotator";
  const actor = ($("input-actor-name")?.value || "Minh").trim() || "Minh";
  return { actor, role };
}

function syncRulingFormVisibility() {
  const form = $("case-ruling-form");
  if (!form) return;
  const { role } = getActorInfo();
  if (role === "Lead" || role === "Modeling") {
    form.classList.remove("is-hidden");
  } else {
    form.classList.add("is-hidden");
  }
}

async function loadPrecedentsForError(err) {
  const banner = $("precedent-banner");
  if (!banner || !err) return;
  try {
    const params = new URLSearchParams({
      error_type: err.error_type || "",
      class_name: err.class_name || "",
      limit: "3",
    });
    const resp = await fetch(`/api/precedents?${params.toString()}`);
    if (!resp.ok) {
      banner.classList.add("is-hidden");
      return;
    }
    const data = await resp.json();
    const precedents = Array.isArray(data.precedents) ? data.precedents : [];
    if (precedents.length === 0) {
      banner.classList.add("is-hidden");
      banner.innerHTML = "";
      return;
    }
    const latest = precedents[0];
    const label = state.lang === "vi"
      ? `${precedents.length} ca tương tự đã được chốt (${escapeHtml(latest.decision || "")}): ${escapeHtml(latest.answer || "")}`
      : `${precedents.length} similar case(s) ruled (${escapeHtml(latest.decision || "")}): ${escapeHtml(latest.answer || "")}`;
    banner.innerHTML = label;
    banner.classList.remove("is-hidden");
  } catch (_) {
    banner.classList.add("is-hidden");
  }
}

async function renderCaseDiscussionThread(caseId) {
  const threadEl = $("case-discussion-thread");
  if (!threadEl || !caseId) return;
  try {
    const resp = await fetch(`/api/cases/${encodeURIComponent(caseId)}/messages`);
    if (!resp.ok) return;
    const data = await resp.json();
    const msgs = Array.isArray(data.messages) ? data.messages : [];
    if (msgs.length === 0) {
      threadEl.classList.add("is-hidden");
      threadEl.innerHTML = "";
      return;
    }
    threadEl.innerHTML = msgs
      .map(
        (m) =>
          `<div class="case-msg-item"><strong>${escapeHtml(m.actor)} (${escapeHtml(m.role)}):</strong> ${escapeHtml(m.text)}</div>`
      )
      .join("");
    threadEl.classList.remove("is-hidden");
  } catch (_) {
    // Ignore transient discussion fetch error
  }
}

async function openCaseForSelectedError() {
  if (state.selectedErrorIndex === null || !state.errors[state.selectedErrorIndex]) return;
  const err = state.errors[state.selectedErrorIndex];
  const question = ($("input-case-question")?.value || "").trim() || err.message || "Cần xác nhận ca này";
  const { actor, role } = getActorInfo();
  try {
    const resp = await fetch("/api/cases", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        frame_id: err.frame_id,
        annotation_id: err.annotation_id,
        error_type: err.error_type,
        class_name: err.class_name,
        lane: err.lane || "ASK_LEAD",
        question,
        actor,
        role,
      }),
    });
    if (!resp.ok) {
      showToast(`Case open failed (HTTP ${resp.status})`, "error");
      return;
    }
    const data = await resp.json();
    const openedId = data.case?.case_id || null;
    if (openedId) {
      _caseIdByFindingKey.set(findingCaseKey(err), openedId);
    }
    if ($("input-case-question")) $("input-case-question").value = "";
    syncInspectorCaseButtons(openedId);
    showToast(
      state.lang === "vi"
        ? `Đã mở ca khó ${openedId || ""}`.trim()
        : `Case ${openedId || ""} opened`.trim(),
      "info"
    );
    if (openedId) {
      await renderCaseDiscussionThread(openedId);
    }
    await loadCasesInbox();
  } catch (e) {
    showToast(`Case error: ${e?.message || e}`, "error");
  }
}

async function sendCaseMessageForSelectedError() {
  if (state.selectedErrorIndex === null || !state.errors[state.selectedErrorIndex]) return;
  const err = state.errors[state.selectedErrorIndex];
  const caseId = getActiveCaseIdForError(err);
  if (!caseId) {
    await openCaseForSelectedError();
    return;
  }
  const text = ($("input-case-question")?.value || "").trim();
  if (!text) {
    showToast(
      state.lang === "vi" ? "Nhập nội dung thảo luận trước khi gửi." : "Enter a discussion message first.",
      "warning"
    );
    return;
  }
  const { actor, role } = getActorInfo();
  try {
    const resp = await fetch(`/api/cases/${encodeURIComponent(caseId)}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ actor, role, text }),
    });
    if (!resp.ok) {
      showToast(`Send message failed (HTTP ${resp.status})`, "error");
      return;
    }
    if ($("input-case-question")) $("input-case-question").value = "";
    await renderCaseDiscussionThread(caseId);
    await loadCasesInbox();
  } catch (e) {
    showToast(`Message error: ${e?.message || e}`, "error");
  }
}

async function loadCasesInbox() {
  const listEl = $("cases-list");
  const selectEl = $("select-ruling-case");
  if (!listEl) return;
  syncRulingFormVisibility();
  try {
    const resp = await fetch("/api/cases");
    if (!resp.ok) return;
    const data = await resp.json();
    const cases = Array.isArray(data.cases) ? data.cases : [];
    _caseIdByFindingKey.clear();
    for (const c of cases) {
      const k = findingCaseKey(c);
      if (k && c.case_id && (!_caseIdByFindingKey.has(k) || c.status === "OPEN")) {
        _caseIdByFindingKey.set(k, c.case_id);
      }
    }
    if (state.selectedErrorIndex !== null && state.errors[state.selectedErrorIndex]) {
      syncInspectorCaseButtons(getActiveCaseIdForError(state.errors[state.selectedErrorIndex]));
    }
    const triageMod = await ensureTriageModule();
    triageMod.renderCasesList(cases);
    if (selectEl) {
      const openCases = cases.filter((c) => c.status === "OPEN");
      const hasOpen = openCases.length > 0;
      selectEl.innerHTML = hasOpen
        ? openCases
            .map((c) => `<option value="${escapeHtml(c.case_id)}">${escapeHtml(c.case_id)} · ${escapeHtml(c.class_name)}</option>`)
            .join("")
        : `<option value="">${escapeHtml(t("no_open_cases"))}</option>`;
      selectEl.disabled = !hasOpen;
      if ($("select-ruling-decision")) $("select-ruling-decision").disabled = !hasOpen;
      if ($("input-ruling-answer")) $("input-ruling-answer").disabled = !hasOpen;
      if ($("btn-submit-ruling")) $("btn-submit-ruling").disabled = !hasOpen;
    }
    await loadProcessMetrics();
  } catch (_) {
    // Ignore transient inbox fetch error
  }
}

async function loadProcessMetrics() {
  const el = $("process-metrics");
  if (!el) return;
  try {
    const resp = await fetch("/api/process-metrics");
    if (!resp.ok) return;
    const m = await resp.json();
    const triageMod = await ensureTriageModule();
    triageMod.renderProcessMetrics(m);
  } catch (_) {
    // Ignore transient metrics error
  }
}

async function submitRulingFromForm() {
  const caseId = $("select-ruling-case")?.value || "";
  const decision = $("select-ruling-decision")?.value || "VALID";
  const answer = ($("input-ruling-answer")?.value || "").trim();
  const { actor, role } = getActorInfo();
  if (!caseId || !answer) {
    showToast("Select an open case and enter a ruling explanation.", "warning");
    return;
  }
  try {
    const resp = await fetch(`/api/cases/${encodeURIComponent(caseId)}/ruling`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, answer, actor, role }),
    });
    if (!resp.ok) {
      const errBody = await resp.json().catch(() => ({}));
      showToast(errBody.detail || `Ruling failed (HTTP ${resp.status})`, "error");
      return;
    }
    if ($("input-ruling-answer")) $("input-ruling-answer").value = "";
    showToast(`Ruling saved for ${caseId}`, "info");
    await loadCasesInbox();
    if (state.selectedErrorIndex !== null && state.errors[state.selectedErrorIndex]) {
      await loadPrecedentsForError(state.errors[state.selectedErrorIndex]);
    }
  } catch (e) {
    showToast(`Ruling error: ${e?.message || e}`, "error");
  }
}

function bindEscalationControls() {
  $("btn-open-case")?.addEventListener("click", openCaseForSelectedError);
  $("btn-send-message")?.addEventListener("click", sendCaseMessageForSelectedError);
  $("btn-refresh-cases")?.addEventListener("click", loadCasesInbox);
  $("btn-submit-ruling")?.addEventListener("click", submitRulingFromForm);
  const syncActorRoleSelects = (sourceEl) => {
    const val = sourceEl?.value || "Annotator";
    if ($("select-actor-role") && $("select-actor-role").value !== val) {
      $("select-actor-role").value = val;
    }
    if ($("triage-role-select") && $("triage-role-select").value !== val) {
      $("triage-role-select").value = val;
    }
    syncRulingFormVisibility();
  };
  $("select-actor-role")?.addEventListener("change", (e) => syncActorRoleSelects(e.target));
  $("triage-role-select")?.addEventListener("change", (e) => syncActorRoleSelects(e.target));
  syncActorRoleSelects($("select-actor-role"));
  syncRulingFormVisibility();
}

async function boot() {
  initTheme();
  initLanguage();
  bindSliderDisplays();
  bindViewportPanZoom();
  bindNavigationAndActions();
  bindKeyboardShortcuts();
  initSpatialCanvas();
  $("view-overview")?.addEventListener("scroll", hideFrameLoupe, { passive: true });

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
        .map((p) => `<option value="${escapeHtml(p)}">${escapeHtml(humanProfile(p))}</option>`)
        .join("");
    }

    const formatSel = $("select-format");
    if (formatSel && Array.isArray(cfg.formats) && cfg.formats.length > 0) {
      formatSel.innerHTML = cfg.formats
        .map((f) => `<option value="${escapeHtml(f)}">${escapeHtml(humanFormat(f))}</option>`)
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
      $("input-images-dir").value = displayRelativePath(cfg.default_demo_images_dir);
    }

    await loadPresets();
    restoreCvatSessionPrefs();
    bindEscalationControls();

    const hasSavedUpload = await restoreSavedUpload();
    const restored = await restoreLastRun();
    await restoreSavedGuideline();
    if (!restored && hasSavedUpload) {
      await runQC({ silent: true });
    } else if (!restored && cfg.demo_available) {
      await runQC({ silent: true });
    }
  } catch (err) {
    showToast(`Boot error: ${err?.message || err}`, "error");
  }
}

document.addEventListener("DOMContentLoaded", boot);
