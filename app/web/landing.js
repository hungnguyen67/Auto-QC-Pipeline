/**
 * T022 Auto-QC Landing Page — Interactive Defect-Layer Inspector & Theme Persistence.
 * Uses textContent, classList, and setAttribute only (no innerHTML).
 */

const THEME_STORAGE_KEY = "t022_landing_theme";
const VALID_THEMES = new Set(["light", "dark"]);

const LAYER_SPECS = Object.freeze({
  oob: {
    layerId: "layer-oob",
    ruleCode: "BBOX_OUT_OF_BOUNDS",
    gateText: "REWORK",
    gateClass: "gate-rework",
    metrics: "frame_001.jpg \u00B7 1280x720 \u00B7 x2=1294 > 1280 (+14px)",
  },
  bowtie: {
    layerId: "layer-bowtie",
    ruleCode: "POLYGON_SELF_INTERSECTION",
    gateText: "REWORK",
    gateClass: "gate-rework",
    metrics: "frame_001.jpg \u00B7 1280x720 \u00B7 area/direct \u00B7 self-intersecting",
  },
  trunc: {
    layerId: "layer-trunc",
    ruleCode: "TRUNCATED_BOUNDARY_MISMATCH",
    gateText: "HOLD",
    gateClass: "gate-hold",
    metrics: "frame_001.jpg \u00B7 1280x720 \u00B7 x1=0px \u00B7 truncated=false",
  },
});

function readStoredTheme() {
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    return VALID_THEMES.has(saved) ? saved : "light";
  } catch {
    return "light";
  }
}

function writeStoredTheme(theme) {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Ignore storage errors when site data is restricted.
  }
}

function applyTheme(theme, toggleBtn) {
  const resolved = VALID_THEMES.has(theme) ? theme : "light";
  document.documentElement.setAttribute("data-theme", resolved);
  if (toggleBtn) {
    toggleBtn.setAttribute("aria-pressed", String(resolved === "dark"));
  }
}

function initThemeToggle() {
  const toggleBtn = document.getElementById("btn-theme-toggle");
  applyTheme(readStoredTheme(), toggleBtn);

  if (!toggleBtn) return;

  toggleBtn.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    const next = current === "dark" ? "light" : "dark";
    applyTheme(next, toggleBtn);
    writeStoredTheme(next);
  });

  window.addEventListener("storage", (event) => {
    if (event.key === THEME_STORAGE_KEY) {
      applyTheme(VALID_THEMES.has(event.newValue) ? event.newValue : "light", toggleBtn);
    }
  });
}

function initDefectInspector() {
  const tablist = document.getElementById("stage-layer-tabs");
  if (!tablist) return;

  const tabs = Array.from(tablist.querySelectorAll('[role="tab"][data-layer]'));
  if (tabs.length === 0) return;

  const tabpanel = document.getElementById("stage-tabpanel");
  const ruleCodeEl = document.getElementById("stage-rule-code");
  const gatePillEl = document.getElementById("stage-gate-pill");
  const metricsLineEl = document.getElementById("stage-metrics-line");

  function activateLayer(layerKey, { moveFocus = false } = {}) {
    const spec = LAYER_SPECS[layerKey];
    if (!spec) return;

    let activeTab = null;
    for (const tab of tabs) {
      const isSelected = tab.dataset.layer === layerKey;
      tab.setAttribute("aria-selected", String(isSelected));
      tab.setAttribute("tabindex", isSelected ? "0" : "-1");
      tab.classList.toggle("is-active", isSelected);
      if (isSelected) {
        activeTab = tab;
      }
    }

    if (tabpanel && activeTab && activeTab.id) {
      tabpanel.setAttribute("aria-labelledby", activeTab.id);
    }

    for (const [key, cfg] of Object.entries(LAYER_SPECS)) {
      const layerEl = document.getElementById(cfg.layerId);
      if (layerEl) {
        layerEl.classList.toggle("is-active", key === layerKey);
      }
    }

    if (ruleCodeEl) {
      ruleCodeEl.textContent = spec.ruleCode;
    }

    if (gatePillEl) {
      gatePillEl.textContent = spec.gateText;
      gatePillEl.classList.remove("gate-rework", "gate-hold", "gate-release");
      gatePillEl.classList.add(spec.gateClass);
    }

    if (metricsLineEl) {
      metricsLineEl.textContent = spec.metrics;
    }

    if (moveFocus && activeTab) {
      activeTab.focus();
    }
  }

  tablist.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const tab = target.closest('[role="tab"][data-layer]');
    if (!tab || !tablist.contains(tab)) return;
    activateLayer(tab.dataset.layer);
  });

  tablist.addEventListener("keydown", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const tab = target.closest('[role="tab"][data-layer]');
    if (!tab || !tablist.contains(tab)) return;

    const currentIndex = tabs.indexOf(tab);
    if (currentIndex === -1) return;

    let nextIndex = null;
    if (event.key === "ArrowRight") {
      nextIndex = (currentIndex + 1) % tabs.length;
    } else if (event.key === "ArrowLeft") {
      nextIndex = (currentIndex - 1 + tabs.length) % tabs.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = tabs.length - 1;
    }

    if (nextIndex === null) return;
    event.preventDefault();
    activateLayer(tabs[nextIndex].dataset.layer, { moveFocus: true });
  });

  const initialTab = tabs.find((tab) => tab.getAttribute("aria-selected") === "true") || tabs[0];
  activateLayer(initialTab.dataset.layer);
}

function initLandingPage() {
  initThemeToggle();
  initDefectInspector();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initLandingPage, { once: true });
} else {
  initLandingPage();
}
