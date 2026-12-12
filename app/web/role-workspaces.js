/**
 * T022 Auto-QC — Dedicated Lead & Annotation Observatory Workspaces
 * Uses existing backend APIs (/api/cases, /api/precedents, /api/process-metrics,
 * /api/guideline/*, /api/cvat/test) with zero schema migrations.
 */

(() => {
  const role = document.body.dataset.role;
  if (role !== "Lead" && role !== "Annotation") return;

  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");

  const isVi = () => document.documentElement.lang !== "en";

  const state = {
    role,
    activeTab: "inbox",
    cases: [],
    metrics: null,
    precedents: [],
    selectedCaseId: null,
    selectedDecision: "NEEDS_CHANGE",
    queueFilter: "ALL",
    queueQuery: "",
    rulebookFilter: "ALL",
    rulebookQuery: "",
    cvatConnected: null,
    cvatJobs: [],
    cvatJobQuery: "",
    cvatJobStateFilter: "ALL",
    cvatPreflightResults: new Map(),
    activeGuidelineName: null,
    messagesCache: new Map(),
  };

  function showRoleToast(message, kind = "info") {
    const host = $("toast-container");
    if (!host) return;
    const node = document.createElement("div");
    node.className = `toast${kind === "error" ? " toast-error" : ""}`;
    node.textContent = message;
    host.appendChild(node);
    window.setTimeout(() => {
      node.remove();
    }, 3400);
  }

  function caseStatus(c) {
    const raw = String(c?.status || "OPEN").toUpperCase();
    if (raw === "ANSWERED" || raw === "RULED" || Boolean(c?.decision)) return "RULED";
    return raw;
  }

  function caseLane(c) {
    return String(c?.lane || "ASK_LEAD").toUpperCase();
  }

  function caseReporter(c) {
    return c?.opened_by || c?.actor || c?.events?.[0]?.actor || "";
  }

  function statusBadgeClass(c) {
    const st = caseStatus(c);
    if (st === "RULED") return "pill-pass";
    return caseLane(c) === "ASK_MODELING" ? "pill-warn" : "pill-error";
  }

  function laneBadgeClass(lane) {
    if (lane === "SELF_FIX") return "pill-error";
    if (lane === "ASK_MODELING") return "pill-warn";
    return "pill-warn";
  }

  function decisionBadgeClass(dec) {
    if (dec === "VALID") return "pill-pass";
    if (dec === "INVALID") return "pill-error";
    return "pill-warn";
  }

  /* ---------- Left Rail Navigation & Summary ---------- */
  function renderRailNav() {
    const nav = $("role-rail-nav");
    if (!nav) return;
    const vi = isVi();
    const openCount = state.cases.filter((c) => caseStatus(c) !== "RULED").length;
    const ruledCount = state.cases.filter((c) => caseStatus(c) === "RULED").length;
    const precCount = Math.max(state.precedents.length, ruledCount);

    const tabs =
      role === "Lead"
        ? [
            { id: "inbox", label: vi ? "Hộp thư phán quyết" : "Adjudication Inbox", pill: String(openCount), cls: openCount > 0 ? "pill-error" : "pill-pass" },
            { id: "precedents", label: vi ? "Sổ tiền lệ (Precedents)" : "Precedents Rulebook", pill: String(precCount), cls: "pill-pass" },
            { id: "guidelines", label: vi ? "Guideline & Chỉ số" : "Guidelines & Metrics", pill: state.activeGuidelineName ? "LIVE" : "YAML", cls: "pill-warn" },
          ]
        : [
            { id: "inbox", label: vi ? "Ca cần sửa & Phản hồi" : "Fix & Feedback Inbox", pill: String(openCount), cls: openCount > 0 ? "pill-error" : "pill-pass" },
            { id: "cvat", label: vi ? "Kết nối CVAT" : "CVAT Connection", pill: state.cvatConnected === true ? "OK" : state.cvatConnected === false ? "OFF" : "--", cls: state.cvatConnected === true ? "pill-pass" : "pill-warn" },
          ];

    nav.innerHTML = tabs
      .map(
        (t) =>
          `<button type="button" class="nav-link${state.activeTab === t.id ? " is-active" : ""}" data-role-tab="${t.id}" aria-current="${state.activeTab === t.id ? "page" : "false"}">` +
          `<span class="nav-link-label">${esc(t.label)}</span>` +
          `<span class="nav-pill mono ${t.cls}">${esc(t.pill)}</span>` +
          `</button>`
      )
      .join("");

    nav.querySelectorAll("[data-role-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = btn.getAttribute("data-role-tab") || "inbox";
        switchRoleTab(next);
      });
    });

    // Rail Summary Module
    const word = $("role-rail-word");
    const sub = $("role-rail-sub");
    const kv = $("role-rail-kv");
    if (role === "Lead") {
      if (word) {
        word.textContent = "Adjudicate";
        word.className = `gate-badge ${openCount > 0 ? "gate-hold" : "gate-release"}`;
      }
      if (sub) sub.textContent = `${openCount} OPEN · ${precCount} PRECEDENTS`;
      const sfRate = computeSelfFixPct();
      if (kv) {
        kv.innerHTML =
          `<div class="rail-tele-row"><span>${vi ? "Ca đang mở" : "Open Escalations"}</span><strong class="mono val-error">${openCount}</strong></div>` +
          `<div class="rail-tele-row"><span>${vi ? "Đã chốt phán quyết" : "Ruled Cases"}</span><strong class="mono">${ruledCount}</strong></div>` +
          `<div class="rail-tele-row"><span>${vi ? "Tỷ lệ tự sửa" : "Self-Fix Rate"}</span><strong class="mono val-warn">${sfRate}%</strong></div>`;
      }
    } else {
      const myFixes = state.cases.filter((c) => caseStatus(c) !== "RULED" && caseLane(c) === "SELF_FIX").length;
      const waitLead = state.cases.filter((c) => caseStatus(c) !== "RULED" && caseLane(c) !== "SELF_FIX").length;
      if (word) {
        word.textContent = "Fix Queue";
        word.className = `gate-badge ${openCount > 0 ? "gate-rework" : "gate-release"}`;
      }
      if (sub) sub.textContent = `${openCount} OPEN · ${state.cvatConnected === true ? "CVAT ONLINE" : "READ-ONLY"}`;
      if (kv) {
        kv.innerHTML =
          `<div class="rail-tele-row"><span>${vi ? "Lỗi tự sửa (SELF_FIX)" : "My Open Fixes"}</span><strong class="mono val-error">${myFixes}</strong></div>` +
          `<div class="rail-tele-row"><span>${vi ? "Chờ Lead / Model" : "Waiting on Lead"}</span><strong class="mono val-warn">${waitLead}</strong></div>` +
          `<div class="rail-tele-row"><span>${vi ? "Đã chốt" : "Resolved"}</span><strong class="mono">${ruledCount}</strong></div>`;
      }
    }
  }

  function computeSelfFixPct() {
    if (!state.cases.length) return 0;
    const sf = state.cases.filter((c) => caseLane(c) === "SELF_FIX").length;
    return Math.round((sf / state.cases.length) * 100);
  }

  function switchRoleTab(tabId) {
    state.activeTab = tabId;
    renderRailNav();
    const map = {
      inbox: "role-tab-inbox",
      precedents: "role-tab-precedents",
      guidelines: "role-tab-guidelines",
      cvat: "role-tab-cvat",
    };
    Object.entries(map).forEach(([k, elId]) => {
      $(elId)?.classList.toggle("is-active", k === tabId);
    });
    if (tabId === "precedents") renderRulebook();
    if (tabId === "guidelines") renderProcessMetricsPanel();
  }

  /* ---------- Masthead & 4-Column Machined KPI Band ---------- */
  function renderMastheadAndKpis() {
    const vi = isVi();
    const openCases = state.cases.filter((c) => caseStatus(c) !== "RULED");
    const ruledCases = state.cases.filter((c) => caseStatus(c) === "RULED");
    const total = Math.max(1, state.cases.length);
    const resolvedPct = state.cases.length ? Math.round((ruledCases.length / total) * 100) : 0;

    if ($("btn-role-seed")) $("btn-role-seed").textContent = vi ? "Tải ca mẫu demo" : "Load Demo Cases";
    if ($("btn-role-seed-empty")) $("btn-role-seed-empty").textContent = vi ? "Tải ca mẫu demo" : "Load Demo Cases";
    if ($("btn-role-refresh")) $("btn-role-refresh").textContent = vi ? "Làm mới" : "Refresh";

    const titleEl = $("role-masthead-title");
    const stampEl = $("role-masthead-stamp");
    const subEl = $("role-masthead-sub");
    const band = $("role-kpi-band");

    if (role === "Lead") {
      const leadOpen = openCases.filter((c) => caseLane(c) === "ASK_LEAD").length;
      const modOpen = openCases.filter((c) => caseLane(c) === "ASK_MODELING").length;
      const sfPct = computeSelfFixPct();
      if (titleEl) titleEl.textContent = vi ? "Hộp thư Phán quyết Lead" : "Lead Adjudication Inbox";
      if (stampEl) {
        stampEl.textContent = openCases.length ? `${openCases.length} OPEN` : vi ? "SẠCH CA MỞ" : "ALL CLEAR";
        stampEl.className = `gate-stamp ${openCases.length ? "gate-hold" : "gate-release"}`;
      }
      if (subEl) {
        subEl.textContent = vi
          ? "Rà soát ca khó chuyển từ QC, đối chiếu tiền lệ (Precedents) và chốt phán quyết theo guideline."
          : "Adjudicate escalated hard cases, verify past precedents, and record guideline rulings.";
      }
      const kpis = [
        { cls: "stat-errors", label: vi ? "Ca đang mở" : "Open Escalations", meta: `${leadOpen} LEAD · ${modOpen} MOD`, mcls: "delta-error", val: String(openCases.length), vcls: "val-error", ratio: state.cases.length ? openCases.length / total : 0, scls: "spark-error" },
        { cls: "stat-frames", label: vi ? "Đã chốt phán quyết" : "Ruled Cases", meta: `${resolvedPct}%`, mcls: "delta-pass", val: String(ruledCases.length), vcls: "", ratio: resolvedPct / 100, scls: "spark-pass" },
        { cls: "stat-warnings", label: vi ? "Tỷ lệ tự sửa" : "Self-Fix Rate", meta: "PRE-ESCALATION", mcls: "delta-warn", val: `${sfPct}%`, vcls: "val-warn", ratio: sfPct / 100, scls: "spark-warn" },
        { cls: "stat-annotations", label: vi ? "Guideline áp dụng" : "Active Guideline", meta: state.activeGuidelineName ? "UPLOADED" : "DEFAULT YAML", mcls: "delta-neutral", val: state.activeGuidelineName || "v1.0", vcls: "", ratio: 1, scls: "spark-neutral" },
      ];
      if (band) band.innerHTML = renderKpiCards(kpis);
    } else {
      const myFixes = openCases.filter((c) => caseLane(c) === "SELF_FIX").length;
      const waitLead = openCases.filter((c) => caseLane(c) !== "SELF_FIX").length;
      if (titleEl) titleEl.textContent = vi ? "Bàn Sửa Nhãn & Phản Hồi (Annotator)" : "Annotator Fix & Feedback Workbench";
      if (stampEl) {
        stampEl.textContent = state.cvatConnected === true ? "CVAT ONLINE" : openCases.length ? `${openCases.length} OPEN` : "READY";
        stampEl.className = `gate-stamp ${state.cvatConnected === true ? "gate-release" : openCases.length ? "gate-rework" : "gate-idle"}`;
      }
      if (subEl) {
        subEl.textContent = vi
          ? "Xem tọa độ lỗi cần sửa trên CVAT, đối chiếu tiền lệ đã chốt và trao đổi trực tiếp trên ca khó."
          : "Review CVAT fix coordinates, inspect settled precedents, and reply on open threads.";
      }
      const kpis = [
        { cls: "stat-errors", label: vi ? "Lỗi tự sửa (SELF_FIX)" : "My Open Fixes", meta: "CVAT FIX", mcls: "delta-error", val: String(myFixes), vcls: "val-error", ratio: state.cases.length ? myFixes / total : 0, scls: "spark-error" },
        { cls: "stat-warnings", label: vi ? "Chờ Lead / Model" : "Waiting on Lead", meta: "ESCALATED", mcls: "delta-warn", val: String(waitLead), vcls: "val-warn", ratio: state.cases.length ? waitLead / total : 0, scls: "spark-warn" },
        { cls: "stat-frames", label: vi ? "Đã chốt / Sẵn sàng" : "Ruled / Resolved", meta: `${resolvedPct}%`, mcls: "delta-pass", val: String(ruledCases.length), vcls: "", ratio: resolvedPct / 100, scls: "spark-pass" },
        { cls: "stat-annotations", label: vi ? "Máy chủ CVAT" : "CVAT Server", meta: state.cvatConnected === true ? "CONNECTED" : "READ-ONLY", mcls: state.cvatConnected === true ? "delta-pass" : "delta-neutral", val: state.cvatConnected === true ? "ONLINE" : state.cvatConnected === false ? "OFFLINE" : "IDLE", vcls: "", ratio: state.cvatConnected === true ? 1 : 0.25, scls: state.cvatConnected === true ? "spark-pass" : "spark-neutral" },
      ];
      if (band) band.innerHTML = renderKpiCards(kpis);
    }

    // Footer status update
    const roleLabel = role === "Annotation" ? "Annotator" : role;
    if ($("status-profile")) $("status-profile").textContent = `role: ${roleLabel} · cases: ${state.cases.length}`;
    if ($("status-sha")) $("status-sha").textContent = `open: ${openCases.length} · ruled: ${ruledCases.length}`;
  }

  function renderKpiCards(items) {
    return items
      .map(
        (x) =>
          `<div class="mini-stat ${x.cls}">` +
          `<div class="mini-stat-head">` +
          `<span class="mini-label">${esc(x.label)}</span>` +
          `<span class="mini-delta mono ${x.mcls}">${esc(x.meta)}</span>` +
          `</div>` +
          `<span class="mini-value mono ${x.vcls}">${esc(x.val)}</span>` +
          `<div class="kpi-spark" aria-hidden="true"><span class="kpi-spark-fill ${x.scls}" style="transform:scaleX(${Math.max(0, Math.min(1, x.ratio)).toFixed(3)})"></span></div>` +
          `</div>`
      )
      .join("");
  }

  /* ---------- Queue Filtering & Rendering ---------- */
  function getFilteredCases() {
    const q = state.queueQuery.trim().toLowerCase();
    const f = state.queueFilter;
    return state.cases.filter((c) => {
      if (f === "OPEN" && caseStatus(c) === "RULED") return false;
      if (f === "RULED" && caseStatus(c) !== "RULED") return false;
      if ((f === "ASK_LEAD" || f === "SELF_FIX") && caseLane(c) !== f) return false;
      if (q) {
        const hay = `${c.case_id} ${c.frame_id} ${c.error_type} ${c.class_name} ${c.question || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderFilterPills() {
    const host = $("role-filter-pills");
    if (!host) return;
    const vi = isVi();
    const allN = state.cases.length;
    const openN = state.cases.filter((c) => caseStatus(c) !== "RULED").length;
    const ruledN = state.cases.filter((c) => caseStatus(c) === "RULED").length;
    const laneKey = role === "Lead" ? "ASK_LEAD" : "SELF_FIX";
    const laneN = state.cases.filter((c) => caseLane(c) === laneKey).length;
    const pills = [
      { id: "ALL", label: `${vi ? "Tất cả" : "All"} ${allN}` },
      { id: "OPEN", label: `${vi ? "Mở" : "Open"} ${openN}` },
      { id: "RULED", label: `${vi ? "Chốt" : "Ruled"} ${ruledN}` },
      { id: laneKey, label: `${role === "Lead" ? "Lead" : "Fix"} ${laneN}` },
    ];
    host.innerHTML = pills
      .map(
        (p) =>
          `<button type="button" class="role-fp${state.queueFilter === p.id ? " is-active" : ""}" data-q-filter="${p.id}" aria-pressed="${state.queueFilter === p.id ? "true" : "false"}">${esc(p.label)}</button>`
      )
      .join("");
    host.querySelectorAll("[data-q-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.queueFilter = btn.getAttribute("data-q-filter") || "ALL";
        renderFilterPills();
        renderQueue();
      });
    });
  }

  function renderQueue() {
    const host = $("role-case-queue");
    if (!host) return;
    const vi = isVi();
    const filtered = getFilteredCases();

    if (!filtered.length) {
      host.innerHTML = `<div class="peek-list-empty">${
        state.cases.length
          ? vi ? "Không có ca nào khớp bộ lọc." : "No cases match this filter."
          : vi ? "Hộp thư trống — bấm Tải ca mẫu demo để bắt đầu." : "Inbox empty — click Load Demo Cases to start."
      }</div>`;
      if (!state.cases.length) {
        $("role-detail-empty")?.classList.remove("is-hidden");
        $("role-detail-active")?.classList.add("is-hidden");
      }
      return;
    }

    if (!filtered.some((c) => c.case_id === state.selectedCaseId)) {
      state.selectedCaseId = filtered[0].case_id;
    }

    host.setAttribute("aria-activedescendant", `role-opt-${state.selectedCaseId}`);
    host.innerHTML = filtered
      .map((c) => {
        const active = c.case_id === state.selectedCaseId;
        const st = caseStatus(c);
        const lane = caseLane(c);
        const tagText = st === "RULED" ? `RULED · ${c.decision || "OK"}` : lane;
        return (
          `<button type="button" id="role-opt-${esc(c.case_id)}" class="role-case-row${active ? " is-active" : ""}" role="option" aria-selected="${active ? "true" : "false"}" data-role-cid="${esc(c.case_id)}">` +
          `<div class="role-case-top">` +
          `<span class="role-case-id mono">${esc(c.case_id)}</span>` +
          `<span class="sev-pill ${statusBadgeClass(c)} mono">${esc(tagText)}</span>` +
          `</div>` +
          `<div class="role-case-rule mono">${esc(c.error_type || "QC_CASE")}</div>` +
          `<div class="role-case-meta mono"><span>${esc(c.frame_id || "--")}</span><span>${esc(c.class_name || "--")}</span></div>` +
          `</button>`
        );
      })
      .join("");

    host.querySelectorAll("[data-role-cid]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cid = btn.getAttribute("data-role-cid");
        if (cid) selectCase(cid, { focusRow: false });
      });
    });

    const cur = state.cases.find((c) => c.case_id === state.selectedCaseId);
    if (cur) renderCaseDetail(cur);
  }

  async function selectCase(caseId, opts = {}) {
    state.selectedCaseId = caseId;
    $("role-hermes-draft-note")?.classList.add("is-hidden");
    $("role-hermes-coach-box")?.classList.add("is-hidden");
    const host = $("role-case-queue");
    if (host) {
      host.setAttribute("aria-activedescendant", `role-opt-${caseId}`);
      let targetBtn = null;
      host.querySelectorAll("[data-role-cid]").forEach((btn) => {
        const active = btn.getAttribute("data-role-cid") === caseId;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-selected", active ? "true" : "false");
        if (active) targetBtn = btn;
      });
      if (opts.focusRow && targetBtn) {
        targetBtn.focus({ preventScroll: false });
        targetBtn.scrollIntoView({ block: "nearest" });
      }
    }
    const cur = state.cases.find((c) => c.case_id === caseId);
    if (!cur) return;
    renderCaseDetail(cur);
    await Promise.all([loadCaseMessages(caseId), loadInlinePrecedents(cur)]);
  }

  function renderCaseDetail(c) {
    const vi = isVi();
    $("role-detail-empty")?.classList.add("is-hidden");
    $("role-detail-active")?.classList.remove("is-hidden");

    const st = caseStatus(c);
    const lane = caseLane(c);
    if ($("role-case-title")) $("role-case-title").textContent = `${c.case_id} · ${c.error_type || "CASE"}`;
    const lanePill = $("role-case-lane-pill");
    if (lanePill) {
      lanePill.textContent = lane;
      lanePill.className = `sev-pill ${laneBadgeClass(lane)} mono`;
    }
    const stPill = $("role-case-status-pill");
    if (stPill) {
      stPill.textContent = st === "RULED" ? `${st} (${c.decision || ""})` : st;
      stPill.className = `sev-pill ${st === "RULED" ? decisionBadgeClass(c.decision) : "pill-error"} mono`;
    }
    const reporter = caseReporter(c);
    if ($("role-case-coords")) {
      $("role-case-coords").textContent = `frame: ${c.frame_id || "--"} · ann_id: ${c.annotation_id || "--"} · class: ${c.class_name || "--"} · actor: ${reporter || "--"}`;
    }
    if ($("role-case-question")) {
      $("role-case-question").innerHTML =
        `<div class="role-msg-head"><strong>${esc(reporter || (vi ? "Người mở ca" : "Reporter"))}</strong><span class="mono">${esc(lane)}</span></div>` +
        `<div>${esc(c.question || (vi ? "Không có mô tả chi tiết." : "No question description."))}</div>`;
    }

    // Role-specific action pane
    const leadPanel = $("role-lead-ruling-panel");
    const annPanel = $("role-ann-action-panel");
    if (role === "Lead") {
      if ($("role-action-heading")) $("role-action-heading").textContent = vi ? "Chốt phán quyết Lead" : "Lead Ruling";
      if ($("role-action-tag")) $("role-action-tag").textContent = "POST /ruling";
      leadPanel?.classList.remove("is-hidden");
      annPanel?.classList.add("is-hidden");

      const ruledBanner = $("role-ruled-banner");
      const rulingForm = $("role-ruling-form");
      if (st === "RULED") {
        if (ruledBanner) {
          ruledBanner.classList.remove("is-hidden");
          ruledBanner.innerHTML =
            `<div class="role-msg-head"><span class="sev-pill ${decisionBadgeClass(c.decision)} mono">${esc(c.decision || "RULED")}</span><span class="mono">${esc(c.answered_by || c.ruled_by || "Lead")}</span></div>` +
            `<p>${esc(c.answer || "")}</p>`;
        }
        rulingForm?.classList.add("is-hidden");
      } else {
        ruledBanner?.classList.add("is-hidden");
        rulingForm?.classList.remove("is-hidden");
        syncDecisionButtons();
      }
    } else {
      if ($("role-action-heading")) $("role-action-heading").textContent = vi ? "Tọa độ sửa nhanh trên CVAT" : "CVAT Fix Coordinates";
      if ($("role-action-tag")) $("role-action-tag").textContent = "READ-ONLY";
      leadPanel?.classList.add("is-hidden");
      annPanel?.classList.remove("is-hidden");

      const card = $("role-ann-coords-card");
      if (card) {
        const rulingLine =
          st === "RULED"
            ? `<div class="role-coord-ruling"><strong>${vi ? "Phán quyết Lead:" : "Lead Ruling:"}</strong> <span class="sev-pill ${decisionBadgeClass(c.decision)} mono">${esc(c.decision)}</span><br/>${esc(c.answer || "")}</div>`
            : "";
        card.innerHTML =
          `<div><strong>Frame:</strong> ${esc(c.frame_id || "--")}</div>` +
          `<div><strong>Annotation ID:</strong> ${esc(c.annotation_id || "--")}</div>` +
          `<div><strong>Class:</strong> ${esc(c.class_name || "--")}</div>` +
          `<div><strong>Rule:</strong> ${esc(c.error_type || "--")}</div>` +
          rulingLine;
      }
    }

    renderMessagesList(c.case_id, state.messagesCache.get(c.case_id) || []);
  }

  function syncDecisionButtons() {
    document.querySelectorAll("[data-role-dec]").forEach((btn) => {
      const on = btn.getAttribute("data-role-dec") === state.selectedDecision;
      btn.classList.toggle("is-active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    const submitBtn = $("btn-role-submit-ruling");
    if (submitBtn) {
      submitBtn.textContent = isVi()
        ? `Chốt phán quyết (${state.selectedDecision})`
        : `Submit Ruling (${state.selectedDecision})`;
    }
  }

  function renderMessagesList(caseId, messages) {
    if (caseId !== state.selectedCaseId) return;
    const host = $("role-thread-list");
    if ($("role-thread-count")) $("role-thread-count").textContent = String(messages.length);
    if (!host) return;
    if (!messages.length) {
      host.innerHTML = `<div class="peek-list-empty">${
        isVi() ? "Chưa có phản hồi nào. Nhập tin nhắn bên dưới để trao đổi với nhóm." : "No replies yet. Post a reply below."
      }</div>`;
      return;
    }
    host.innerHTML = messages
      .map((m) => {
        const isLeadMsg = String(m.role || "").toUpperCase() === "LEAD";
        const ts = m.created_at ? String(m.created_at).slice(11, 16) : "";
        return (
          `<div class="role-msg${isLeadMsg ? " is-lead" : ""}">` +
          `<div class="role-msg-head"><strong>${esc(m.actor || "User")} · ${esc(m.role || "")}</strong><span class="mono">${esc(ts)}</span></div>` +
          `<div>${esc(m.text || "")}</div>` +
          `</div>`
        );
      })
      .join("");
    host.scrollTop = host.scrollHeight;
  }

  async function loadCaseMessages(caseId) {
    try {
      const resp = await fetch(`/api/cases/${encodeURIComponent(caseId)}/messages`);
      if (!resp.ok) return;
      const data = await resp.json();
      const msgs = Array.isArray(data.messages) ? data.messages : [];
      state.messagesCache.set(caseId, msgs);
      renderMessagesList(caseId, msgs);
    } catch (_) {
      // non-fatal
    }
  }

  async function loadInlinePrecedents(c) {
    const host = $("role-prec-inline-list");
    const countEl = $("role-prec-inline-count");
    if (!host) return;
    try {
      const params = new URLSearchParams({
        error_type: c.error_type || "",
        class_name: c.class_name || "",
        limit: "3",
      });
      const resp = await fetch(`/api/precedents?${params.toString()}`);
      const data = resp.ok ? await resp.json() : { precedents: [] };
      const list = Array.isArray(data.precedents) ? data.precedents : [];
      if (countEl) countEl.textContent = String(list.length);
      if (!list.length) {
        host.innerHTML = `<div class="peek-list-empty">${
          isVi() ? "Chưa có tiền lệ khớp rule/class này." : "No matching precedents yet."
        }</div>`;
        return;
      }
      host.innerHTML = list
        .map(
          (p) =>
            `<div class="role-prec-card">` +
            `<div class="role-msg-head"><span class="mono">${esc(p.case_id)} · ${esc(p.class_name || "--")}</span><span class="sev-pill ${decisionBadgeClass(p.decision)} mono">${esc(p.decision || "RULED")}</span></div>` +
            `<div>${esc(p.answer || p.question || "")}</div>` +
            `</div>`
        )
        .join("");
    } catch (_) {
      if (countEl) countEl.textContent = "0";
    }
  }

  /* ---------- Tab 2: Precedents Rulebook ---------- */
  function renderRulebook() {
    const host = $("role-rulebook-list");
    if (!host) return;
    const vi = isVi();
    const q = state.rulebookQuery.trim().toLowerCase();
    const f = state.rulebookFilter;
    const map = new Map();
    for (const p of state.precedents) map.set(p.case_id, p);
    for (const c of state.cases) {
      if (caseStatus(c) === "RULED" && !map.has(c.case_id)) map.set(c.case_id, c);
    }
    const items = Array.from(map.values()).filter((p) => {
      if (f !== "ALL" && String(p.decision || "").toUpperCase() !== f) return false;
      if (q) {
        const hay = `${p.case_id} ${p.error_type} ${p.class_name} ${p.answer || ""} ${p.question || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (!items.length) {
      host.innerHTML = `<div class="peek-list-empty">${
        vi ? "Chưa có tiền lệ nào được chốt. Phán quyết trên Hộp thư sẽ tự động lưu tại đây." : "No precedents recorded yet."
      }</div>`;
      return;
    }

    host.innerHTML = items
      .map(
        (p) =>
          `<article class="role-rulebook-card">` +
          `<div class="role-case-top"><span class="mono"><strong>${esc(p.case_id)}</strong> · ${esc(p.error_type || "--")}</span><span class="sev-pill ${decisionBadgeClass(p.decision)} mono">${esc(p.decision || "RULED")}</span></div>` +
          `<div class="role-case-meta mono"><span>class: ${esc(p.class_name || "--")}</span><span>frame: ${esc(p.frame_id || "--")}</span><span>by: ${esc(p.answered_by || p.ruled_by || "Lead")}</span></div>` +
          `<p class="role-rulebook-answer">${esc(p.answer || p.question || "")}</p>` +
          `</article>`
      )
      .join("");
  }

  /* ---------- Tab 3: Process Metrics & Guidelines ---------- */
  function renderProcessMetricsPanel() {
    const host = $("role-metrics-detail");
    if (!host) return;
    const vi = isVi();
    const m = state.metrics || {};
    const openCount = state.cases.filter((c) => caseStatus(c) !== "RULED").length;
    const ruledCount = state.cases.filter((c) => caseStatus(c) === "RULED").length;
    const precCount = Math.max(state.precedents.length, ruledCount);
    const rows = [
      { k: vi ? "Tổng số ca ghi nhận" : "Total Cases", v: m.total_cases ?? state.cases.length },
      { k: vi ? "Ca đang mở (OPEN)" : "Open Cases", v: m.open_cases ?? openCount },
      { k: vi ? "Ca đã chốt (RULED)" : "Ruled Cases", v: m.ruled_cases ?? ruledCount },
      { k: vi ? "Tỷ lệ tự sửa (SELF_FIX)" : "Self-Fix Lane", v: `${computeSelfFixPct()}%` },
      { k: vi ? "Tiền lệ đã tích lũy" : "Stored Precedents", v: precCount },
    ];
    host.innerHTML = rows
      .map(
        (r) =>
          `<div class="role-metric-row"><span>${esc(r.k)}</span><strong class="mono">${esc(r.v)}</strong></div>`
      )
      .join("");
  }

  /* ---------- Data Fetching & Demo Seeding ---------- */
  async function refreshAllData() {
    try {
      const [casesResp, precResp, metricsResp] = await Promise.all([
        fetch("/api/cases"),
        fetch("/api/precedents?limit=100"),
        fetch("/api/process-metrics"),
      ]);
      if (casesResp.ok) {
        const d = await casesResp.json();
        state.cases = Array.isArray(d.cases) ? d.cases : [];
      }
      if (precResp.ok) {
        const d = await precResp.json();
        state.precedents = Array.isArray(d.precedents) ? d.precedents : [];
      }
      if (metricsResp.ok) {
        state.metrics = await metricsResp.json();
      }
    } catch (err) {
      showRoleToast(`Refresh error: ${err?.message || err}`, "error");
    }

    renderRailNav();
    renderMastheadAndKpis();
    renderFilterPills();
    renderQueue();
    if (state.selectedCaseId && state.cases.some((c) => c.case_id === state.selectedCaseId)) {
      const cur = state.cases.find((c) => c.case_id === state.selectedCaseId);
      if (cur) await Promise.all([loadCaseMessages(cur.case_id), loadInlinePrecedents(cur)]);
    }
    if (state.activeTab === "precedents") renderRulebook();
    if (state.activeTab === "guidelines") renderProcessMetricsPanel();
  }

  async function seedDemoCases() {
    const samples = [
      {
        frame_id: "919c9a64-b1052b72.jpg",
        annotation_id: "shape_42",
        error_type: "POLYGON_SELF_INTERSECTION",
        class_name: "person",
        lane: "ASK_LEAD",
        question: "Người đi bộ bị cột đèn che ở giữa khiến polygon thắt nút 1px tại x=294.6 — nên tách làm 2 polygon cùng instance ID hay vẽ 1 polygon nối?",
        actor: "Minh",
        role: "Annotator",
      },
      {
        frame_id: "8fb443a3-00000000.jpg",
        annotation_id: "shape_18",
        error_type: "BBOX_TOO_SMALL",
        class_name: "bicycle",
        lane: "ASK_MODELING",
        question: "Xe đạp ở xa có kích thước 7.2×16.6 px (dưới ngưỡng 8px). Modeling có cần giữ nhãn nhóm vật xa này không?",
        actor: "Lan",
        role: "QC",
      },
      {
        frame_id: "a97c1475-00000000.jpg",
        annotation_id: "shape_19",
        error_type: "BBOX_OUT_OF_BOUNDS",
        class_name: "car",
        lane: "SELF_FIX",
        question: "Khung BBox xe ô tô bên phải tràn biên 25px (x_max = 1305 > 1280). Kéo mép phải về 1280 và bật truncated=true trên CVAT.",
        actor: "Lan",
        role: "QC",
      },
    ];

    try {
      let created = 0;
      let firstCreatedId = null;
      for (const item of samples) {
        const resp = await fetch("/api/cases", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(item),
        });
        if (resp.ok) {
          const data = await resp.json();
          created += 1;
          if (!firstCreatedId && data.case?.case_id) firstCreatedId = data.case.case_id;
        }
      }
      // Also create 1 settled precedent case if none exist yet
      if (!state.precedents.length) {
        const resp = await fetch("/api/cases", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            frame_id: "957e6dd4-dd8f3d3d.jpg",
            annotation_id: "shape_07",
            error_type: "POLYGON_SELF_INTERSECTION",
            class_name: "person",
            lane: "ASK_LEAD",
            question: "Vật thể người đi bộ bị biển báo che cắt ngang — xử lý tách polygon thế nào?",
            actor: "Minh",
            role: "Annotator",
          }),
        });
        if (resp.ok) {
          const d = await resp.json();
          const cid = d.case?.case_id;
          if (cid) {
            await fetch(`/api/cases/${encodeURIComponent(cid)}/ruling`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                decision: "NEEDS_CHANGE",
                answer: "Tách thành 2 polygon sạch không tự cắt cùng instance ID, không vẽ cầu nối ngang qua vật cản.",
                actor: "Hưng",
                role: "Lead",
              }),
            });
          }
        }
      }
      showRoleToast(
        isVi() ? `Đã nạp ${created} ca mẫu demo + tiền lệ.` : `Loaded ${created} sample cases + precedent.`,
        "info"
      );
      if (firstCreatedId) state.selectedCaseId = firstCreatedId;
      await refreshAllData();
    } catch (err) {
      showRoleToast(`Seed failed: ${err?.message || err}`, "error");
    }
  }

  function copySelectedCasePayload() {
    const c = state.cases.find((x) => x.case_id === state.selectedCaseId);
    if (!c) return;
    const payload = `[T022 Auto-QC] ${c.case_id} | ${c.error_type} | frame=${c.frame_id} | ann_id=${c.annotation_id || "--"} | class=${c.class_name || "--"} | lane=${c.lane}\n${c.answer || c.question || ""}`;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(payload).then(
        () => showRoleToast(isVi() ? "Đã sao chép CVAT Issue payload." : "Copied CVAT Issue payload.", "info"),
        () => showRoleToast(payload, "info")
      );
    } else {
      showRoleToast(isVi() ? "Đã tạo CVAT Issue payload." : "Prepared CVAT Issue payload.", "info");
    }
  }

  /* ---------- Event Bindings ---------- */
  function bindEvents() {
    $("btn-role-refresh")?.addEventListener("click", refreshAllData);
    $("btn-role-seed")?.addEventListener("click", seedDemoCases);
    $("btn-role-seed-empty")?.addEventListener("click", seedDemoCases);
    $("btn-role-copy-cvat")?.addEventListener("click", copySelectedCasePayload);
    $("btn-role-ann-copy")?.addEventListener("click", copySelectedCasePayload);
    $("btn-role-ann-open-cvat")?.addEventListener("click", () => switchRoleTab("cvat"));
    $("btn-role-hermes-draft")?.addEventListener("click", runHermesDraftRuling);
    $("btn-role-hermes-coach")?.addEventListener("click", runHermesCoachFix);

    $("role-case-search")?.addEventListener("input", (e) => {
      state.queueQuery = e.target.value || "";
      renderQueue();
    });

    $("role-rulebook-search")?.addEventListener("input", (e) => {
      state.rulebookQuery = e.target.value || "";
      renderRulebook();
    });

    document.querySelectorAll("[data-rb-dec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.rulebookFilter = btn.getAttribute("data-rb-dec") || "ALL";
        document.querySelectorAll("[data-rb-dec]").forEach((b) => b.classList.toggle("is-active", b === btn));
        renderRulebook();
      });
    });

    document.querySelectorAll("[data-role-dec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedDecision = btn.getAttribute("data-role-dec") || "NEEDS_CHANGE";
        syncDecisionButtons();
      });
    });

    // Post Reply
    $("role-reply-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = $("role-reply-input");
      const text = (input?.value || "").trim();
      const cid = state.selectedCaseId;
      if (!cid || !text) return;
      try {
        const resp = await fetch(`/api/cases/${encodeURIComponent(cid)}/messages`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            actor: role === "Lead" ? "Hưng" : "Minh",
            role: role === "Lead" ? "Lead" : "Annotator",
            text,
          }),
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        if (input) input.value = "";
        await loadCaseMessages(cid);
        showRoleToast(isVi() ? "Đã gửi phản hồi." : "Reply posted.", "info");
      } catch (err) {
        showRoleToast(`Reply failed: ${err?.message || err}`, "error");
      }
    });

    // Submit Lead Ruling
    $("role-ruling-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const cid = state.selectedCaseId;
      const ansEl = $("role-ruling-answer");
      const answer = (ansEl?.value || "").trim();
      if (!cid) return;
      if (!answer) {
        showRoleToast(isVi() ? "Vui lòng nhập giải thích phán quyết theo guideline." : "Please enter a ruling rationale.", "error");
        ansEl?.focus();
        return;
      }
      try {
        const resp = await fetch(`/api/cases/${encodeURIComponent(cid)}/ruling`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            decision: state.selectedDecision,
            answer,
            actor: "Hưng",
            role: "Lead",
          }),
        });
        if (!resp.ok) {
          const errData = await resp.json().catch(() => ({}));
          throw new Error(errData.detail || `HTTP ${resp.status}`);
        }
        if (ansEl) ansEl.value = "";
        showRoleToast(
          isVi() ? `Đã chốt phán quyết ${state.selectedDecision} cho ${cid}.` : `Recorded ${state.selectedDecision} for ${cid}.`,
          "info"
        );
        await refreshAllData();
      } catch (err) {
        showRoleToast(`Ruling failed: ${err?.message || err}`, "error");
      }
    });

    // Lead Guideline Preview Upload
    $("role-guideline-file")?.addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const status = $("role-guideline-status");
      const preview = $("role-guideline-preview");
      if (status) status.textContent = isVi() ? `Đang phân tích ${file.name}...` : `Parsing ${file.name}...`;
      try {
        const fd = new FormData();
        fd.append("file", file);
        const resp = await fetch("/api/guideline/preview", { method: "POST", body: fd });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
        const g = data.guideline || {};
        state.activeGuidelineName = g.version || file.name;
        if (status) status.textContent = `${g.title || file.name} (${g.version || "v1"})`;
        if (preview) {
          preview.classList.remove("is-hidden");
          preview.innerHTML =
            `<div><strong>${esc(g.title || file.name)}</strong> · <span class="mono">${esc(g.version || "--")}</span></div>` +
            `<pre class="mono role-yaml-pre">${esc(JSON.stringify(data.config || data, null, 2).slice(0, 900))}</pre>`;
        }
        renderMastheadAndKpis();
        renderRailNav();
      } catch (err) {
        if (status) status.textContent = `Error: ${err?.message || err}`;
        showRoleToast(`Guideline preview failed: ${err?.message || err}`, "error");
      }
    });

    // Annotation CVAT Test + Auto-Load Local CVAT Jobs
    $("role-cvat-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const baseUrl = ($("role-cvat-url")?.value || "").trim();
      const token = ($("role-cvat-token")?.value || "").trim();
      const status = $("role-cvat-status");
      const badge = $("role-cvat-badge");
      if (!baseUrl) return;
      try {
        localStorage.setItem("t022_cvat_url", baseUrl);
        const prof = $("role-cvat-profile")?.value;
        if (prof) localStorage.setItem("t022_cvat_profile", prof);
      } catch (_) {
        // storage optional
      }
      if (status) status.textContent = isVi() ? "Đang kiểm tra kết nối CVAT..." : "Testing CVAT connection...";
      try {
        const headers = { "Content-Type": "application/json" };
        if (token) headers["X-CVAT-Token"] = token;
        const resp = await fetch("/api/cvat/test", {
          method: "POST",
          headers,
          body: JSON.stringify({ base_url: baseUrl }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || data.ok === false) {
          state.cvatConnected = false;
          if (badge) { badge.textContent = "OFFLINE"; badge.className = "sev-pill pill-error mono"; }
          if (status) status.textContent = data.detail || `HTTP ${resp.status}`;
        } else {
          state.cvatConnected = true;
          if (badge) { badge.textContent = "ONLINE"; badge.className = "sev-pill pill-pass mono"; }
          const ver = data.cvat_version ? ` (v${data.cvat_version})` : "";
          if (status) status.textContent = isVi() ? `Kết nối thành công tới ${baseUrl}${ver}` : `Connected to ${baseUrl}${ver}`;
          await loadCvatJobs();
        }
        renderRailNav();
        renderMastheadAndKpis();
      } catch (err) {
        state.cvatConnected = false;
        if (badge) { badge.textContent = "OFFLINE"; badge.className = "sev-pill pill-error mono"; }
        if (status) status.textContent = String(err?.message || err);
        renderRailNav();
        renderMastheadAndKpis();
      }
    });

    $("btn-role-cvat-reload-jobs")?.addEventListener("click", loadCvatJobs);
    $("role-cvat-jobs-search")?.addEventListener("input", (e) => {
      state.cvatJobQuery = e.target.value || "";
      renderCvatJobs();
    });
    $("role-cvat-profile")?.addEventListener("change", (e) => {
      try {
        localStorage.setItem("t022_cvat_profile", e.target.value || "cvat_bbox_polygon_polyline");
      } catch (_) {
        // storage optional
      }
    });
    document.querySelectorAll("[data-cvat-state]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.cvatJobStateFilter = btn.getAttribute("data-cvat-state") || "ALL";
        document.querySelectorAll("[data-cvat-state]").forEach((b) => {
          const on = b === btn;
          b.classList.toggle("is-active", on);
          b.setAttribute("aria-pressed", on ? "true" : "false");
        });
        renderCvatJobs();
      });
    });

    // Sync language toggle
    $("btn-lang-toggle")?.addEventListener("click", () => {
      window.setTimeout(() => {
        syncRoleStaticCopy();
        renderRailNav();
        renderMastheadAndKpis();
        renderFilterPills();
        renderQueue();
        if (state.activeTab === "precedents") renderRulebook();
        if (state.activeTab === "guidelines") renderProcessMetricsPanel();
      }, 0);
    });

    // Keyboard stepping in case queue
    document.addEventListener("keydown", (e) => {
      if (state.activeTab !== "inbox") return;
      const active = document.activeElement;
      if (active && ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName)) return;
      if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) return;
      const list = getFilteredCases();
      if (!list.length) return;
      e.preventDefault();
      const idx = list.findIndex((c) => c.case_id === state.selectedCaseId);
      let next = idx;
      if (e.key === "ArrowDown") next = Math.min(list.length - 1, idx + 1);
      else if (e.key === "ArrowUp") next = Math.max(0, idx - 1);
      else if (e.key === "Home") next = 0;
      else if (e.key === "End") next = list.length - 1;
      if (list[next]) selectCase(list[next].case_id, { focusRow: true });
    });
  }

  function syncRoleStaticCopy() {
    const vi = isVi();
    const setTxt = (id, viText, enText) => {
      const el = $(id);
      if (el) el.textContent = vi ? viText : enText;
    };
    const setPh = (id, viPh, enPh) => {
      const el = $(id);
      if (el) el.setAttribute("placeholder", vi ? viPh : enPh);
    };
    setPh("role-case-search", "Tìm case, frame_id, rule...", "Search case, frame_id, rule...");
    setTxt("role-empty-title", "Chưa có ca nào trong hộp thư", "No cases in inbox yet");
    setTxt(
      "role-empty-sub",
      "Khi QC chuyển ca khó lên, danh sách sẽ xuất hiện tại đây. Bạn có thể nạp 4 ca mẫu để kiểm thử ngay.",
      "Escalated cases from QC appear here. Click Load Demo Cases to populate 4 sample cases."
    );
    setTxt("role-thread-heading", "Trao đổi ca khó", "Case Thread");
    setPh("role-reply-input", "Nhập phản hồi cho nhóm trên ca này...", "Post a reply to the team on this case...");
    setTxt("btn-role-reply-send", "Gửi", "Send");
    setTxt("role-prec-inline-heading", "Tiền lệ tương tự (/api/precedents)", "Matching Precedents (/api/precedents)");
    setTxt("btn-role-hermes-draft", "Gợi ý phán quyết (Hermes)", "Draft Ruling (Hermes)");
    setTxt("role-ruling-answer-label", "Giải thích phán quyết theo guideline", "Guideline ruling rationale");
    setPh(
      "role-ruling-answer",
      "Giải thích phán quyết theo guideline để lưu làm tiền lệ cho nhóm...",
      "Explain the guideline rationale to record as a team precedent..."
    );
    setTxt("btn-role-ann-copy", "Sao chép CVAT Issue Payload", "Copy CVAT Issue Payload");
    setTxt("btn-role-hermes-coach", "Hướng dẫn sửa CVAT (Hermes)", "CVAT Fix Coach (Hermes)");
    setTxt("btn-role-ann-open-cvat", "Kiểm tra kết nối CVAT", "Test CVAT Connection");
    setTxt("btn-hermes-copy-note", "Sao chép ghi chú CVAT do Hermes soạn", "Copy Hermes CVAT Note");
    setPh("role-rulebook-search", "Tìm tiền lệ theo rule, class hoặc nội dung phán quyết...", "Search precedents by rule, class, or rationale...");
    const rbAll = document.querySelector('[data-rb-dec="ALL"]');
    if (rbAll) rbAll.textContent = vi ? "Tất cả" : "All";
    setTxt("role-metrics-heading", "Chỉ số quy trình xử lý ca khó (/api/process-metrics)", "Escalation Process Metrics (/api/process-metrics)");
    setTxt("role-guideline-heading", "Quản lý QC Guideline (/api/guideline)", "QC Guideline Manager (/api/guideline)");
    setTxt(
      "role-guideline-hint",
      "Tải mẫu form guideline tiếng Việt chuẩn hoặc tải lên file guideline đã điền để kiểm tra cấu hình ngưỡng YAML.",
      "Download the standard DOCX guideline form or upload a completed guideline to preview extracted YAML thresholds."
    );
    setTxt("btn-role-dl-tpl", "Tải form guideline DOCX", "Download Guideline DOCX");
    setTxt("role-guideline-trigger-label", "Tải lên & Xem trước Guideline", "Upload & Preview Guideline");
    if (!state.activeGuidelineName) {
      setTxt("role-guideline-status", "Chưa chọn tệp guideline.", "No guideline file selected.");
    }
    setTxt("role-cvat-heading", "Kết nối máy chủ CVAT (/api/cvat/test)", "CVAT Server Connection (/api/cvat/test)");
    setTxt("role-cvat-token-label", "API Token (tùy chọn)", "API Token (optional)");
    setPh("role-cvat-token", "Token nếu CVAT yêu cầu đăng nhập", "Token if CVAT requires authentication");
    setTxt("role-cvat-profile-label", "Profile quét thử Auto-QC", "Pre-Flight Auto-QC Profile");
    setTxt("btn-role-cvat-test", "Kết nối & Tải danh sách Jobs CVAT", "Connect & Load CVAT Jobs");
    setTxt("role-cvat-guide-heading", "Quy trình sửa nhãn Read-Only (Cohort 5A)", "Read-Only Fix Procedure (Cohort 5A)");
    setTxt("role-cvat-jobs-heading", "DANH SÁCH CVAT JOBS (/API/CVAT/JOBS)", "CVAT JOBS LIST (/API/CVAT/JOBS)");
    setPh("role-cvat-jobs-search", "Tìm theo Job ID, Task, Assignee...", "Search by Job ID, Task, Assignee...");
    setTxt("btn-role-cvat-reload-jobs", "Tải lại Jobs", "Reload Jobs");
    const cvatAll = document.querySelector('[data-cvat-state="ALL"]');
    if (cvatAll) cvatAll.textContent = vi ? "Tất cả" : "All";
    const guideList = $("role-cvat-guide-list");
    if (guideList) {
      guideList.innerHTML = vi
        ? `<li>Kết nối CVAT cục bộ (<code>http://127.0.0.1:8080</code>) để tải danh sách <strong>Jobs</strong> đang phụ trách.</li>` +
          `<li>Bấm <strong>Quét thử Auto-QC</strong> ngay trên dòng Job để kiểm tra cổng <strong>RELEASE / HOLD / REWORK</strong> trước khi bấm <em>Finish the job</em>.</li>` +
          `<li>Bấm <strong>Mở trên CVAT</strong> hoặc <strong>Mở frame</strong> để nhảy thẳng tới đúng frame lỗi và sửa tay trực tiếp trên CVAT.</li>` +
          `<li>Auto-QC hoạt động <strong>Read-Only tuyệt đối</strong> — không bao giờ ghi đè nhãn gốc hay đẩy ngược dữ liệu lên CVAT.</li>`
        : `<li>Connect to local CVAT (<code>http://127.0.0.1:8080</code>) to list your assigned <strong>Jobs</strong>.</li>` +
          `<li>Click <strong>Pre-Flight QC</strong> on any job row to check <strong>RELEASE / HOLD / REWORK</strong> before clicking <em>Finish the job</em>.</li>` +
          `<li>Click <strong>Open in CVAT</strong> or <strong>Open frame</strong> to jump straight to the flagged frame and fix labels manually in CVAT.</li>` +
          `<li>Auto-QC is strictly <strong>Read-Only</strong> — it never overwrites source labels or uploads annotations back to CVAT.</li>`;
    }
    if (!state.cvatJobs.length) {
      setTxt(
        "role-cvat-jobs-empty",
        'Bấm "Kết nối & Tải danh sách Jobs CVAT" ở trên để liệt kê các Job từ CVAT cục bộ.',
        'Click "Connect & Load CVAT Jobs" above to list jobs from local CVAT.'
      );
    }
    if (state.cvatConnected === null) {
      setTxt("role-cvat-badge", "CHƯA KIỂM TRA", "UNTESTED");
      setTxt("role-cvat-status", "Chưa kiểm tra kết nối.", "Connection not tested yet.");
    }
    if (state.activeTab === "cvat" && state.cvatJobs.length) renderCvatJobs();
  }

  /* ---------- Local CVAT Jobs Hub (Read-Only) ---------- */
  async function loadCvatJobs() {
    const baseUrl = ($("role-cvat-url")?.value || "").trim();
    const token = ($("role-cvat-token")?.value || "").trim();
    const host = $("role-cvat-jobs-list");
    const countEl = $("role-cvat-jobs-count");
    if (!baseUrl || !host) return;
    host.innerHTML = `<div class="peek-list-empty">${isVi() ? "Đang tải danh sách Jobs từ CVAT cục bộ..." : "Loading jobs from local CVAT..."}</div>`;
    try {
      const headers = { "Content-Type": "application/json" };
      if (token) headers["X-CVAT-Token"] = token;
      const resp = await fetch("/api/cvat/jobs", {
        method: "POST",
        headers,
        body: JSON.stringify({ base_url: baseUrl }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || data.ok === false) {
        throw new Error(data.detail || `HTTP ${resp.status}`);
      }
      state.cvatJobs = Array.isArray(data.jobs) ? data.jobs : [];
      if (countEl) countEl.textContent = String(state.cvatJobs.length);
      renderCvatJobs();
    } catch (err) {
      state.cvatJobs = [];
      if (countEl) countEl.textContent = "0";
      host.innerHTML = `<div class="peek-list-empty">${esc(
        isVi() ? `Không thể tải danh sách Jobs: ${err?.message || err}` : `Failed to load CVAT jobs: ${err?.message || err}`
      )}</div>`;
    }
  }

  function cvatStateBadgeClass(st) {
    const s = String(st || "").toLowerCase();
    if (s === "completed") return "pill-pass";
    if (s === "in progress") return "pill-warn";
    return "pill-error";
  }

  function gatePillClass(gate) {
    const g = String(gate || "").toUpperCase();
    if (g === "RELEASE") return "pill-pass";
    if (g === "HOLD") return "pill-warn";
    return "pill-error";
  }

  function renderCvatJobs() {
    const host = $("role-cvat-jobs-list");
    const countEl = $("role-cvat-jobs-count");
    if (!host) return;
    const vi = isVi();
    const q = state.cvatJobQuery.trim().toLowerCase();
    const sf = state.cvatJobStateFilter.toLowerCase();

    const filtered = state.cvatJobs.filter((j) => {
      if (sf !== "all" && String(j.state || "").toLowerCase() !== sf) return false;
      if (q) {
        const hay = `${j.job_id} ${j.task_id} ${j.task_name} ${j.stage} ${j.state} ${j.assignee}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (countEl) countEl.textContent = String(filtered.length);
    if (!filtered.length) {
      host.innerHTML = `<div class="peek-list-empty">${
        state.cvatJobs.length
          ? vi ? "Không có Job nào khớp bộ lọc." : "No CVAT jobs match this filter."
          : vi ? "Chưa có Job nào được tải từ CVAT cục bộ." : "No CVAT jobs loaded yet."
      }</div>`;
      return;
    }

    host.innerHTML = filtered
      .map((j) => {
        const pf = state.cvatPreflightResults.get(j.job_id);
        let pfHtml = "";
        if (pf) {
          const errs = Array.isArray(pf.errors) ? pf.errors : [];
          const errCount = pf.summary?.error_count ?? errs.filter((e) => e.severity === "ERROR").length;
          const warnCount = pf.summary?.warning_count ?? errs.filter((e) => e.severity === "WARNING").length;
          const totalFr = pf.summary?.total_frames ?? (pf.frame_list?.length || 0);
          const frameUrls = pf.cvat_context?.frame_urls || {};
          const topErrs = errs.slice(0, 3);
          pfHtml =
            `<div class="role-cvat-preflight-result">` +
            `<div class="role-cvat-preflight-summary">` +
            `<span><span class="sev-pill ${gatePillClass(pf.gate_decision)} mono">${esc(pf.gate_decision || "DONE")}</span> ` +
            `<strong class="mono">${errCount} ERROR</strong> · <span class="mono">${warnCount} WARN</span> · <span class="mono">${totalFr} frames</span></span>` +
            `<span class="mono">${esc(pf.profile || "")}</span>` +
            `</div>` +
            (topErrs.length
              ? `<div class="role-cvat-preflight-errors">` +
                topErrs
                  .map((e) => {
                    const fUrl = frameUrls[e.frame_id] || j.cvat_url;
                    return (
                      `<div class="role-cvat-preflight-err-row">` +
                      `<span class="mono"><strong>${esc(e.error_type)}</strong> · ${esc(e.frame_id)} (${esc(e.class_name || "--")})</span>` +
                      `<a href="${esc(fUrl)}" target="_blank" rel="noopener noreferrer" class="btn-micro">${vi ? "Mở frame ↗" : "Open frame ↗"}</a>` +
                      `</div>`
                    );
                  })
                  .join("") +
                `</div>`
              : `<div class="source-caption mono">${vi ? "Không phát hiện lỗi chặn — sẵn sàng nộp trên CVAT." : "No blocking errors — ready to finish job in CVAT."}</div>`) +
            `</div>`;
        }

        return (
          `<article class="role-cvat-job-card">` +
          `<div class="role-cvat-job-main">` +
          `<div class="role-cvat-job-info">` +
          `<div class="role-cvat-job-head">` +
          `<strong class="mono">Job #${esc(j.job_id)}</strong>` +
          `<span>${esc(j.task_name || `Task #${j.task_id}`)}</span>` +
          `<span class="sev-pill ${cvatStateBadgeClass(j.state)} mono">${esc(j.state || "new")}</span>` +
          `</div>` +
          `<div class="role-cvat-job-meta mono">` +
          `<span>task #${esc(j.task_id)}</span>` +
          `<span>stage: ${esc(j.stage || "annotation")}</span>` +
          `<span>frames: ${esc(j.frame_count)} (${esc(j.start_frame)}–${esc(j.stop_frame)})</span>` +
          (j.assignee ? `<span>assignee: ${esc(j.assignee)}</span>` : "") +
          `</div>` +
          `</div>` +
          `<div class="role-cvat-job-actions">` +
          `<button type="button" class="btn-outline btn-sm" data-cvat-preflight="${esc(j.job_id)}">${vi ? "Quét thử Auto-QC" : "Pre-Flight QC"}</button>` +
          `<a href="${esc(j.cvat_url)}" target="_blank" rel="noopener noreferrer" class="btn-outline btn-sm">${vi ? "Mở trên CVAT ↗" : "Open in CVAT ↗"}</a>` +
          `</div>` +
          `</div>` +
          pfHtml +
          `</article>`
        );
      })
      .join("");

    host.querySelectorAll("[data-cvat-preflight]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const jid = Number(btn.getAttribute("data-cvat-preflight"));
        if (Number.isInteger(jid) && jid > 0) runCvatJobPreflight(jid, btn);
      });
    });
  }

  async function runCvatJobPreflight(jobId, btnEl) {
    const baseUrl = ($("role-cvat-url")?.value || "").trim();
    const token = ($("role-cvat-token")?.value || "").trim();
    const profile = $("role-cvat-profile")?.value || "cvat_bbox_polygon_polyline";
    if (!baseUrl) return;
    const prevText = btnEl ? btnEl.textContent : "";
    if (btnEl) {
      btnEl.disabled = true;
      btnEl.textContent = isVi() ? "Đang quét..." : "Scanning...";
    }
    try {
      const headers = { "Content-Type": "application/json" };
      if (token) headers["X-CVAT-Token"] = token;
      const resp = await fetch("/api/cvat/pull", {
        method: "POST",
        headers,
        body: JSON.stringify({
          base_url: baseUrl,
          job_id: jobId,
          profile,
          fetch_images: false,
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
      state.cvatPreflightResults.set(jobId, data);
      showRoleToast(
        isVi() ? `Job #${jobId}: ${data.gate_decision || "DONE"}` : `Job #${jobId}: ${data.gate_decision || "DONE"}`,
        "info"
      );
      renderCvatJobs();
    } catch (err) {
      showRoleToast(`Pre-flight QC failed: ${err?.message || err}`, "error");
      if (btnEl) {
        btnEl.disabled = false;
        btnEl.textContent = prevText;
      }
    }
  }

  /* ---------- Hermes In-App Copilot (Option A) ---------- */
  async function loadHermesStatus() {
    const pill = $("role-hermes-mode-pill");
    if (!pill) return;
    try {
      const resp = await fetch("/api/hermes/status");
      if (!resp.ok) return;
      const data = await resp.json();
      if (data.configured) {
        pill.textContent = `HERMES · ${data.model}`;
        pill.className = "sev-pill pill-pass mono";
      } else {
        pill.textContent = "HERMES · LOCAL";
        pill.className = "sev-pill pill-warn mono";
      }
    } catch (_) {
      // non-fatal
    }
  }

  async function runHermesDraftRuling() {
    const cid = state.selectedCaseId;
    const btn = $("btn-role-hermes-draft");
    const note = $("role-hermes-draft-note");
    if (!cid || !btn) return;
    const prevText = btn.textContent;
    btn.disabled = true;
    btn.textContent = isVi() ? "Hermes đang soạn..." : "Hermes drafting...";
    try {
      const resp = await fetch("/api/hermes/draft-ruling", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ case_id: cid, lang: isVi() ? "vi" : "en" }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      if (data.decision) {
        state.selectedDecision = data.decision;
        syncDecisionButtons();
      }
      const ansEl = $("role-ruling-answer");
      if (ansEl && data.answer) {
        ansEl.value = data.answer;
        ansEl.focus();
      }
      if (note) {
        const modeLabel = data.source === "hermes_llm" ? `Hermes LLM (${data.model})` : "Hermes Guideline & Precedent Synthesizer";
        note.textContent = isVi()
          ? `Gợi ý từ ${modeLabel} (đối chiếu ${data.precedent_count || 0} tiền lệ) — Lead kiểm tra và chỉnh sửa trước khi chốt.`
          : `Drafted by ${modeLabel} (${data.precedent_count || 0} precedents checked) — review before submitting.`;
        note.classList.remove("is-hidden");
      }
    } catch (err) {
      showRoleToast(`Hermes draft failed: ${err?.message || err}`, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = prevText;
    }
  }

  async function runHermesCoachFix() {
    const cid = state.selectedCaseId;
    const btn = $("btn-role-hermes-coach");
    const box = $("role-hermes-coach-box");
    if (!cid || !btn || !box) return;
    const prevText = btn.textContent;
    btn.disabled = true;
    btn.textContent = isVi() ? "Hermes đang phân tích..." : "Hermes analyzing...";
    try {
      const resp = await fetch("/api/hermes/coach-fix", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ case_id: cid, lang: isVi() ? "vi" : "en" }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const steps = Array.isArray(data.steps) ? data.steps : [];
      const srcTag = data.source === "hermes_llm" ? `HERMES · ${data.model}` : "HERMES · LOCAL";
      box.innerHTML =
        `<div class="role-msg-head"><strong>${isVi() ? "Hướng dẫn sửa nhãn CVAT (Read-Only)" : "CVAT Fix Steps (Read-Only)"}</strong><span class="sev-pill ${data.source === "hermes_llm" ? "pill-pass" : "pill-warn"} mono">${esc(srcTag)}</span></div>` +
        `<ol class="role-hermes-steps">${steps.map((s) => `<li>${esc(s)}</li>`).join("")}</ol>` +
        `<button type="button" class="btn-outline btn-sm" id="btn-hermes-copy-note">${isVi() ? "Sao chép ghi chú CVAT do Hermes soạn" : "Copy Hermes CVAT Note"}</button>`;
      box.classList.remove("is-hidden");
      box.scrollIntoView({ block: "nearest", behavior: "smooth" });
      $("btn-hermes-copy-note")?.addEventListener("click", () => {
        const text = data.cvat_issue_note || "";
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(
            () => showRoleToast(isVi() ? "Đã sao chép ghi chú CVAT từ Hermes." : "Copied Hermes CVAT note.", "info"),
            () => showRoleToast(text, "info")
          );
        } else {
          showRoleToast(text, "info");
        }
      });
    } catch (err) {
      showRoleToast(`Hermes coach failed: ${err?.message || err}`, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = prevText;
    }
  }

  // Boot
  try {
    const savedUrl = localStorage.getItem("t022_cvat_url");
    if (savedUrl && $("role-cvat-url")) $("role-cvat-url").value = savedUrl;
    const savedProf = localStorage.getItem("t022_cvat_profile");
    if (savedProf && $("role-cvat-profile")) $("role-cvat-profile").value = savedProf;
  } catch (_) {
    // storage optional
  }
  $("view-role-desk")?.classList.add("is-active");
  if ($("workspace-role")) $("workspace-role").textContent = role === "Annotation" ? "Annotator" : role;
  syncRoleStaticCopy();
  bindEvents();
  loadHermesStatus();
  refreshAllData();
})();
