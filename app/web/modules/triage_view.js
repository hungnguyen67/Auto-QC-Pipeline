// T022 Auto-QC — Lazy-Loaded Triage & Sign-off Module (Warning Sign-off, Escalations, Process Metrics)
export function createTriageView(ctx) {
  const { $, state, t, escapeHtml, warningKey } = ctx;

function renderDecisionView(errCount, unreviewedWarnCount, totalFrames) {
  const summaryLine = $("decision-summary-line");
  const warnMeta = $("decision-warn-meta");
  const listEl = $("decision-warnings-list");
  const exportJsonBtn = $("btn-export-json");
  const ackAllBtn = $("btn-ack-all-warnings");
  const confirmBar = $("ack-all-confirm-bar");
  const unackAllBtn = $("btn-unack-all-warnings");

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

  const allWarnings = state.errors
    .map((err, idx) => ({ err, idx, acked: Boolean(state.reviewedWarnings[warningKey(err)]) }))
    .filter(({ err }) => err.severity === "WARNING");

  const ackedCount = allWarnings.length - unreviewedWarnCount;
  if (warnMeta) {
    warnMeta.textContent =
      state.lang === "vi"
        ? `${unreviewedWarnCount} chưa duyệt · ${ackedCount} đã duyệt`
        : `${unreviewedWarnCount} open · ${ackedCount} acknowledged`;
  }

  if (ackAllBtn) {
    ackAllBtn.classList.toggle("is-hidden", unreviewedWarnCount === 0);
  }
  if (confirmBar && unreviewedWarnCount === 0) {
    confirmBar.classList.add("is-hidden");
  }
  if (unackAllBtn) {
    unackAllBtn.classList.toggle("is-hidden", ackedCount === 0);
  }

  if (!listEl) return;

  const filteredWarnings = allWarnings.filter((w) => {
    if (state.warningFilter === "open") return !w.acked;
    if (state.warningFilter === "acked") return w.acked;
    return true;
  });

  if (!filteredWarnings.length) {
    const emptyMsg =
      allWarnings.length === 0
        ? t("empty_warnings")
        : state.lang === "vi"
        ? "Không có cảnh báo phù hợp bộ lọc."
        : `No ${state.warningFilter} warnings in this batch.`;
    listEl.innerHTML = `<div class="empty-state empty-compact"><p class="empty-sub">${escapeHtml(emptyMsg)}</p></div>`;
    return;
  }

  const usePrimaryAck = decision === "HOLD";
  listEl.innerHTML = filteredWarnings
    .map(({ err, idx, acked }) => {
      const existingReason = state.reviewedWarnings[warningKey(err)]?.reason || "";
      const ackBtnClass = acked ? "btn-outline" : usePrimaryAck ? "btn-primary" : "btn-outline";
      return (
        `<div class="decision-row">` +
        `<span class="sev-pill ${acked ? "sev-ack" : "sev-warning"}">${acked ? "ACK" : "WARN"}</span>` +
        `<div class="decision-row-main">` +
        `<span class="decision-row-title mono">${escapeHtml(err.error_type)} · ${escapeHtml(err.frame_id)}</span>` +
        `<span class="decision-row-sub">${escapeHtml(err.class_name)} (${escapeHtml(err.annotation_id)}) — ${escapeHtml(err.message)}</span>` +
        `</div>` +
        `<input type="text" class="decision-row-reason" data-dec-reason="${idx}" value="${escapeHtml(existingReason)}" placeholder="${escapeHtml(t("placeholder_note"))}" aria-label="Warning sign-off note for ${escapeHtml(err.frame_id)}" />` +
        `<div class="decision-row-actions">` +
        `<button type="button" class="link-action" data-dec-inspect="${idx}">${escapeHtml(t("btn_inspect"))}</button>` +
        `<button type="button" class="${ackBtnClass} btn-sm" data-dec-ack="${idx}" data-acked="${acked ? "1" : "0"}">${escapeHtml(acked ? t("btn_undo") : t("btn_ack"))}</button>` +
        `</div>` +
        `</div>`
      );
    })
    .join("");
}


  function renderCasesList(cases) {
    const listEl = $("cases-list");
    if (!listEl) return;
    if (cases.length === 0) {
      listEl.innerHTML = `<div class="empty-state empty-compact"><p class="empty-sub">${state.lang === "vi" ? "Chưa có ca khó nào được mở." : "No escalated cases yet."}</p></div>`;
      return;
    }
    listEl.innerHTML = cases
      .map(
        (c) =>
          `<div class="case-card-item">` +
          `<div class="case-card-head">` +
          `<span class="mono">${escapeHtml(c.case_id)} · ${escapeHtml(c.error_type)} (${escapeHtml(c.class_name)})</span>` +
          `<span class="lane-chip mono">${escapeHtml(c.lane)} · ${escapeHtml(c.status)}${c.decision ? " · " + escapeHtml(c.decision) : ""}</span>` +
          `</div>` +
          `<div class="case-card-question">${escapeHtml(c.question)}</div>` +
          (c.answer ? `<div class="case-card-ruling"><strong>${state.lang === "vi" ? "Phán quyết:" : "Ruling:"}</strong> ${escapeHtml(c.answer)}</div>` : "") +
          (c.messages || []).map((m) => `<p class="case-msg-item"><strong>${escapeHtml(m.actor)} (${escapeHtml(m.role)})</strong> ${escapeHtml(m.text)}</p>`).join("") +
          (c.status === "OPEN" ? `<form class="case-reply" data-case-id="${escapeHtml(c.case_id)}">
            <input class="survey-input" name="reply" required aria-label="${state.lang === "vi" ? "Phản hồi ca" : "Case reply"}" placeholder="${state.lang === "vi" ? "Viết phản hồi…" : "Write a reply…"}">
            <button class="btn-outline btn-sm">${state.lang === "vi" ? "Gửi" : "Send"}</button></form>` : "") +
          `</div>`
      )
      .join("");
  }

  function renderProcessMetrics(m) {
    const el = $("process-metrics");
    if (!el) return;
    const medianTxt = m.median_time_to_ruling_min === null || m.median_time_to_ruling_min === undefined
      ? "--"
      : `${m.median_time_to_ruling_min}m`;
    const hitPct = `${Math.round((Number(m.precedent_hit_rate) || 0) * 100)}%`;
    const isVi = state.lang === "vi";
    const totalCases = Number(m.total_cases ?? 0);
    if (totalCases === 0) {
      el.classList.remove("process-metrics-grid");
      el.innerHTML =
        `<div class="process-metrics-empty">` +
        `<span>${isVi ? "Chưa có ca khó nào được mở trong phiên này." : "No escalation cases recorded yet."}</span> ` +
        `<span class="mono">${isVi ? "Tổng: 0 · Đang mở: 0 · Áp tiền lệ: 0%" : "Total: 0 · Open: 0 · Precedent Hit: 0%"}</span>` +
        `</div>`;
      return;
    }
    el.classList.add("process-metrics-grid");
    const stats = [
      { label: isVi ? "Tổng ca khó" : "Total Cases", value: String(totalCases) },
      { label: isVi ? "Đang mở" : "Open", value: String(m.open_cases ?? 0) },
      { label: isVi ? "Đã phán quyết" : "Answered", value: String(m.answered_cases ?? 0) },
      { label: isVi ? "Trung vị chốt" : "Median Ruling", value: medianTxt },
      { label: isVi ? "Tỷ lệ áp tiền lệ" : "Precedent Hit", value: hitPct },
    ];
    el.innerHTML = stats
      .map(
        (s) =>
          `<div class="metric-cell">` +
          `<span class="metric-cell-label">${escapeHtml(s.label)}</span>` +
          `<strong class="metric-cell-value mono">${escapeHtml(s.value)}</strong>` +
          `</div>`
      )
      .join("");
  }

  return {
    renderDecisionView,
    renderCasesList,
    renderProcessMetrics,
  };
}
