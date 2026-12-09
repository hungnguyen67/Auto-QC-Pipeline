/**
 * T022 Auto-QC — Outer Landing Shell Controller
 * Manages isolated Apple-style Landing <-> Web App transitions on /
 * and renders real QC overlay images from the active public demo or uploaded dataset.
 */

const FALLBACK_SAMPLES = [
  {
    key: "oob",
    label: "Vượt biên",
    rule: "BBOX_OUT_OF_BOUNDS",
    gate: "REWORK",
    metrics: "1280 × 720 · car · x_max=1315 > W=1280",
    errorIndex: 0,
  },
  {
    key: "bowtie",
    label: "Tự cắt",
    rule: "POLYGON_SELF_INTERSECTION",
    gate: "REWORK",
    metrics: "1280 × 720 · area/alternative · cross=(420, 510)",
    errorIndex: 1,
  },
  {
    key: "trunc",
    label: "Chạm mép",
    rule: "TRUNCATED_BOUNDARY_MISMATCH",
    gate: "HOLD",
    metrics: "1280 × 720 · bus · x_min=0 · truncated=false",
    errorIndex: 2,
  },
];

let liveState = {
  sessionId: null,
  gateDecision: "REWORK",
  items: FALLBACK_SAMPLES,
  activeSlot: 0,
};

function setShellMode(mode, { pushHistory = false } = {}) {
  const isStandaloneLanding = window.location.pathname === "/landing";
  const isApp = !isStandaloneLanding && mode === "app";
  const cssLanding = document.getElementById("css-landing");
  if (cssLanding && !isStandaloneLanding) {
    cssLanding.media = isApp ? "print" : "all";
  }
  document.body.classList.toggle("mode-app", isApp);
  document.body.classList.toggle("mode-landing", !isApp);

  if (!isStandaloneLanding) {
    const targetUrl = isApp ? window.location.pathname : `${window.location.pathname}#landing`;
    const currentUrl = `${window.location.pathname}${window.location.hash}`;
    if (pushHistory && currentUrl !== targetUrl) {
      history.pushState({ shellMode: isApp ? "app" : "landing" }, "", targetUrl);
    } else if (!pushHistory && currentUrl !== targetUrl && window.location.hash === "#app") {
      history.replaceState({ shellMode: "app" }, "", window.location.pathname);
    }
    window.scrollTo(0, 0);
  }
}

function gateClassFor(decision) {
  const d = String(decision || "REWORK").toUpperCase();
  if (d === "RELEASE") return "gate-pill gate-release";
  if (d === "HOLD") return "gate-pill gate-hold";
  return "gate-pill gate-rework";
}

function renderActiveSlot(slotIndex, { focusTab = false } = {}) {
  const tablist = document.getElementById("stage-layer-tabs");
  const tabpanel = document.getElementById("stage-tabpanel");
  const ruleEl = document.getElementById("stage-rule-code");
  const gateEl = document.getElementById("stage-gate-pill");
  const metricsEl = document.getElementById("stage-metrics-line");
  const stageImg = document.getElementById("landing-stage-img");
  if (!tablist) return;

  const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
  const item = liveState.items[slotIndex] || liveState.items[0];
  if (!item) return;
  liveState.activeSlot = slotIndex;

  tabs.forEach((tab, idx) => {
    const slotItem = liveState.items[idx];
    if (!slotItem) {
      tab.style.display = "none";
      return;
    }
    tab.style.display = "";
    tab.textContent = slotItem.label;
    const active = idx === slotIndex;
    tab.setAttribute("aria-selected", active ? "true" : "false");
    tab.setAttribute("tabindex", active ? "0" : "-1");
    tab.classList.toggle("is-active", active);
    if (active && tabpanel && tab.id) {
      tabpanel.setAttribute("aria-labelledby", tab.id);
    }
    if (active && focusTab) {
      tab.focus();
    }
  });

  if (ruleEl) ruleEl.textContent = item.rule;
  if (metricsEl) metricsEl.textContent = item.metrics;
  if (gateEl) {
    gateEl.textContent = item.gate;
    gateEl.className = gateClassFor(item.gate);
  }

  if (stageImg && liveState.sessionId) {
    const svg = document.getElementById("hero-stage-svg");
    if (svg) svg.style.display = "none";
    const params = new URLSearchParams({
      show_all: "true",
      zoom_crop: "false",
      show_repair: "false",
    });
    if (item.errorIndex !== null && item.errorIndex !== undefined) {
      params.set("error_index", String(item.errorIndex));
    } else if (item.frameId) {
      params.set("frame_id", String(item.frameId));
    }
    stageImg.src = `/api/overlay/${encodeURIComponent(liveState.sessionId)}?${params.toString()}`;
  } else {
    const svg = document.getElementById("hero-stage-svg");
    if (svg) svg.style.display = "";
    ["oob", "bowtie", "trunc"].forEach((k) => {
      const layer = document.getElementById(`layer-${k}`);
      if (layer) layer.classList.toggle("is-active", item.key === k);
    });
  }
}

function handleSessionUpdated(event) {
  const detail = event?.detail;
  if (!detail || !detail.sessionId) return;
  // Keep clean real street photo fallback for initial demo_sample;
  // switch to live OpenCV overlay when user runs a custom upload or non-synthetic preset.
  if (detail.sourceName === "demo_sample") return;

  const errors = Array.isArray(detail.errors) ? detail.errors : [];
  const frames = Array.isArray(detail.frameList) ? detail.frameList : [];
  const gate = String(detail.gateDecision || "IDLE").toUpperCase();

  let items = [];
  if (errors.length > 0) {
    items = errors.slice(0, 3).map((err, i) => ({
      label: `#${i + 1} ${err.frame_id}`,
      rule: err.error_type || "QC_FINDING",
      gate: err.severity === "WARNING" && gate !== "REWORK" ? "HOLD" : gate,
      metrics: `${err.frame_id} · ${err.class_name || ""} · ${err.message || ""}`.slice(0, 92),
      errorIndex: i,
    }));
  } else if (frames.length > 0) {
    items = frames.slice(0, 3).map((f) => ({
      label: f.frame_id,
      rule: "CLEAN_FRAME",
      gate,
      metrics: `${f.frame_id} · 0 findings`,
      frameId: f.frame_id,
    }));
  }

  if (items.length > 0) {
    liveState = {
      sessionId: detail.sessionId,
      gateDecision: gate,
      items,
      activeSlot: 0,
    };
    renderActiveSlot(0);
  }
}

function syncShellFromLocation() {
  const isStandaloneLanding = window.location.pathname === "/landing";
  if (isStandaloneLanding || window.location.hash === "#landing") {
    setShellMode("landing", { pushHistory: false });
  } else {
    setShellMode("app", { pushHistory: false });
  }
}

function initShellSwitch() {
  syncShellFromLocation();

  document.querySelectorAll("[data-enter-app]").forEach((el) => {
    el.addEventListener("click", () => {
      if (window.location.pathname === "/landing") {
        window.location.href = "/";
      } else {
        setShellMode("app", { pushHistory: true });
      }
    });
  });

  const backBtn = document.getElementById("btn-back-landing");
  if (backBtn) {
    backBtn.addEventListener("click", () => setShellMode("landing", { pushHistory: true }));
  }

  window.addEventListener("hashchange", syncShellFromLocation);
  window.addEventListener("popstate", syncShellFromLocation);
}

function initDefectInspector() {
  const tablist = document.getElementById("stage-layer-tabs");
  if (!tablist) return;
  const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));

  tabs.forEach((tab, idx) => {
    tab.addEventListener("click", () => renderActiveSlot(idx));
  });

  tablist.addEventListener("keydown", (event) => {
    const visibleTabs = tabs.filter((t) => t.style.display !== "none");
    const currentIndex = visibleTabs.indexOf(document.activeElement);
    if (currentIndex < 0) return;

    let nextIndex = null;
    if (event.key === "ArrowRight") nextIndex = (currentIndex + 1) % visibleTabs.length;
    else if (event.key === "ArrowLeft") nextIndex = (currentIndex - 1 + visibleTabs.length) % visibleTabs.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = visibleTabs.length - 1;

    if (nextIndex === null) return;
    event.preventDefault();
    const targetTab = visibleTabs[nextIndex];
    const slotIdx = tabs.indexOf(targetTab);
    if (slotIdx >= 0) renderActiveSlot(slotIdx, { focusTab: true });
  });

  window.addEventListener("orca:session-updated", handleSessionUpdated);
}

document.addEventListener("DOMContentLoaded", () => {
  initShellSwitch();
  initDefectInspector();
});
