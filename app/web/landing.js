/**
 * T022 Auto-QC — Outer Landing Shell Controller
 * Manages Apple-style Landing <-> Web App transitions on a single URL (/)
 * plus the interactive defect-layer preview on the hero photograph.
 */

const LAYER_META = {
  oob: {
    rule: "BBOX_OUT_OF_BOUNDS",
    gate: "REWORK",
    gateClass: "gate-pill gate-rework",
    metrics: "G01_B001.jpg · x_max=1305 > W=1280",
  },
  bowtie: {
    rule: "POLYGON_SELF_INTERSECTION",
    gate: "REWORK",
    gateClass: "gate-pill gate-rework",
    metrics: "G01_B001.jpg · cross=(520, 520) · 2 parts",
  },
  trunc: {
    rule: "TRUNCATED_BOUNDARY_MISMATCH",
    gate: "HOLD",
    gateClass: "gate-pill gate-hold",
    metrics: "G01_B001.jpg · x_min=2 · truncated=false",
  },
};

function setShellMode(mode) {
  const isApp = mode === "app";
  document.body.classList.toggle("mode-app", isApp);
  document.body.classList.toggle("mode-landing", !isApp);
  if (isApp) {
    if (window.location.hash !== "#app") {
      history.replaceState(null, "", "#app");
    }
    window.scrollTo(0, 0);
  } else {
    if (window.location.hash === "#app") {
      history.replaceState(null, "", window.location.pathname);
    }
    window.scrollTo(0, 0);
  }
}

function initShellSwitch() {
  if (window.location.hash === "#app") {
    setShellMode("app");
  } else {
    setShellMode("landing");
  }

  document.querySelectorAll("[data-enter-app]").forEach((el) => {
    el.addEventListener("click", () => setShellMode("app"));
  });

  const backBtn = document.getElementById("btn-back-landing");
  if (backBtn) {
    backBtn.addEventListener("click", () => setShellMode("landing"));
  }
}

function initDefectInspector() {
  const tablist = document.getElementById("stage-layer-tabs");
  const tabpanel = document.getElementById("stage-tabpanel");
  const ruleEl = document.getElementById("stage-rule-code");
  const gateEl = document.getElementById("stage-gate-pill");
  const metricsEl = document.getElementById("stage-metrics-line");
  if (!tablist) return;

  const tabs = Array.from(tablist.querySelectorAll('[role="tab"][data-layer]'));
  const layers = {
    oob: document.getElementById("layer-oob"),
    bowtie: document.getElementById("layer-bowtie"),
    trunc: document.getElementById("layer-trunc"),
  };

  function activate(layerKey, { focusTab = false } = {}) {
    const meta = LAYER_META[layerKey];
    if (!meta) return;

    for (const tab of tabs) {
      const active = tab.getAttribute("data-layer") === layerKey;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.setAttribute("tabindex", active ? "0" : "-1");
      tab.classList.toggle("is-active", active);
      if (active && tabpanel && tab.id) {
        tabpanel.setAttribute("aria-labelledby", tab.id);
      }
      if (active && focusTab) {
        tab.focus();
      }
    }

    for (const [key, group] of Object.entries(layers)) {
      if (group) group.classList.toggle("is-active", key === layerKey);
    }

    if (ruleEl) ruleEl.textContent = meta.rule;
    if (metricsEl) metricsEl.textContent = meta.metrics;
    if (gateEl) {
      gateEl.textContent = meta.gate;
      gateEl.className = meta.gateClass;
    }
  }

  for (const tab of tabs) {
    tab.addEventListener("click", () => {
      const key = tab.getAttribute("data-layer");
      if (key) activate(key);
    });
  }

  tablist.addEventListener("keydown", (event) => {
    const currentIndex = tabs.indexOf(document.activeElement);
    if (currentIndex < 0) return;

    let nextIndex = null;
    if (event.key === "ArrowRight") nextIndex = (currentIndex + 1) % tabs.length;
    else if (event.key === "ArrowLeft") nextIndex = (currentIndex - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = tabs.length - 1;

    if (nextIndex === null) return;
    event.preventDefault();
    const nextKey = tabs[nextIndex]?.getAttribute("data-layer");
    if (nextKey) activate(nextKey, { focusTab: true });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initShellSwitch();
  initDefectInspector();
});
