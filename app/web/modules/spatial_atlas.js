// T022 Auto-QC — Observatory 1280x720 Spatial Coordinate Atlas & Optical Film-Loupe
export function createSpatialAtlas(ctx) {
  const {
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
  } = ctx;

function scheduleFrameLoupe(btn) {
  if (state.loupeTimer) window.clearTimeout(state.loupeTimer);
  state.loupeTimer = window.setTimeout(() => showFrameLoupe(btn), 85);
}

function hideFrameLoupe() {
  if (state.loupeTimer) {
    window.clearTimeout(state.loupeTimer);
    state.loupeTimer = null;
  }
  state.loupeActiveFrame = null;
  const loupe = $("frame-loupe");
  if (!loupe) return;
  loupe.classList.remove("is-visible");
  loupe.setAttribute("aria-hidden", "true");
  window.setTimeout(() => {
    if (!state.loupeActiveFrame) loupe.classList.add("is-hidden");
  }, 160);
}

function showFrameLoupe(btn) {
  const fid = btn?.getAttribute("data-strip-frame");
  const loupe = $("frame-loupe");
  const img = $("loupe-img");
  const skeleton = $("loupe-skeleton");
  if (!fid || !loupe || !img || !state.sessionId) return;

  state.loupeActiveFrame = fid;
  const frameErrors = state.errors.filter((e) => e.frame_id === fid);
  const errCount = frameErrors.filter((e) => e.severity === "ERROR").length;
  const openWarns = frameErrors.filter(
    (e) => e.severity === "WARNING" && !state.reviewedWarnings[warningKey(e)]
  ).length;

  const idEl = $("loupe-frame-id");
  const pillEl = $("loupe-status-pill");
  const sumEl = $("loupe-summary");
  if (idEl) idEl.textContent = fid;
  if (pillEl) {
    if (errCount > 0) {
      pillEl.className = "sev-pill sev-error";
      pillEl.textContent = `${errCount} ERROR`;
    } else if (openWarns > 0) {
      pillEl.className = "sev-pill sev-warning";
      pillEl.textContent = `${openWarns} WARN`;
    } else {
      pillEl.className = "sev-pill sev-ack";
      pillEl.textContent = state.lang === "vi" ? "ĐẠT" : "CLEAN";
    }
  }
  if (sumEl) {
    if (frameErrors.length > 0) {
      sumEl.textContent = `${frameErrors[0].error_type}${frameErrors.length > 1 ? ` (+${frameErrors.length - 1})` : ""}`;
    } else {
      sumEl.textContent = state.lang === "vi" ? "0 lỗi kỹ thuật" : "0 technical defects";
    }
  }

  // Position cleanly above or below trigger, clamped inside viewport
  const rect = btn.getBoundingClientRect();
  const loupeW = 312;
  const loupeH = 236;
  const pad = 12;
  const lx = Math.max(pad, Math.min(window.innerWidth - loupeW - pad, rect.left + rect.width / 2 - loupeW / 2));
  const fitsAbove = rect.top - loupeH - 10 >= pad;
  const ly = fitsAbove ? rect.top - loupeH - 10 : Math.min(window.innerHeight - loupeH - pad, rect.bottom + 10);

  loupe.style.setProperty("--lx", `${Math.round(lx)}px`);
  loupe.style.setProperty("--ly", `${Math.round(ly)}px`);
  loupe.classList.remove("is-hidden");
  loupe.setAttribute("aria-hidden", "false");
  window.requestAnimationFrame(() => loupe.classList.add("is-visible"));

  const cacheKey = `${state.sessionId}|${fid}`;
  const url = `/api/overlay/${encodeURIComponent(state.sessionId)}?frame_id=${encodeURIComponent(fid)}&show_all=true&zoom_crop=false&show_repair=true`;

  if (state.loupeCache.has(cacheKey)) {
    img.src = state.loupeCache.get(cacheKey);
    img.classList.remove("is-hidden");
    if (skeleton) skeleton.classList.add("is-hidden");
    return;
  }

  img.classList.add("is-hidden");
  if (skeleton) skeleton.classList.remove("is-hidden");
  const loader = new Image();
  loader.onload = () => {
    state.loupeCache.set(cacheKey, url);
    if (state.loupeActiveFrame !== fid) return;
    img.src = url;
    img.classList.remove("is-hidden");
    if (skeleton) skeleton.classList.add("is-hidden");
  };
  loader.onerror = () => {
    if (state.loupeActiveFrame !== fid) return;
    if (skeleton) skeleton.classList.add("is-hidden");
  };
  loader.src = url;
}

/* ==========================================================================
   Overdrive 2: Interactive 1280x720 Spatial Defect Projection Canvas
   ========================================================================== */
function getFrameDims(frameId) {
  const f = state.frameList.find((item) => item.frame_id === frameId);
  return {
    w: Number(f?.width) > 0 ? Number(f.width) : 1280,
    h: Number(f?.height) > 0 ? Number(f.height) : 720,
  };
}

function updateSpatialHudAndCrossLit() {
  const hud = $("spatial-hud-readout");
  const idx = state.spatialHoverIdx;
  const err = idx !== null ? state.errors[idx] : null;

  document.querySelectorAll(".bar-queue-btn").forEach((b) => {
    const kind = b.getAttribute("data-chart-kind");
    const val = b.getAttribute("data-chart-filter");
    const lit =
      Boolean(err) &&
      ((kind === "rule" && val === err.error_type) || (kind === "class" && val === err.class_name));
    b.classList.toggle("is-cross-lit", lit);
  });

  if (!hud) return;
  if (!err) {
    hud.textContent = t("spatial_hint");
    return;
  }
  const loc = err.location || {};
  let coordText = "";
  if (Array.isArray(loc.bbox) && loc.bbox.length === 4) {
    coordText = `[${loc.bbox.map((n) => Math.round(n)).join(", ")}]`;
  } else if (Array.isArray(loc.point) && loc.point.length === 2) {
    coordText = `(${Math.round(loc.point[0])}, ${Math.round(loc.point[1])})`;
  } else if (Array.isArray(loc.mask_bbox) && loc.mask_bbox.length === 4) {
    coordText = `mask[${loc.mask_bbox.map((n) => Math.round(n)).join(", ")}]`;
  }
  hud.textContent = `${err.error_type} · ${err.class_name} · ${err.frame_id}${coordText ? ` · ${coordText}` : ""}`;
}

function renderSpatialMap(pulseTime = 0) {
  const canvas = $("spatial-defect-canvas");
  const shell = $("spatial-canvas-shell");
  if (!canvas || !shell) return;
  const rect = shell.getBoundingClientRect();
  if (rect.width < 20 || rect.height < 20) return;

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const cw = Math.round(rect.width);
  const ch = Math.round(rect.height);
  if (canvas.width !== Math.round(cw * dpr) || canvas.height !== Math.round(ch * dpr)) {
    canvas.width = Math.round(cw * dpr);
    canvas.height = Math.round(ch * dpr);
  }

  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.save();
  ctx.scale(dpr, dpr);

  const isDark = document.documentElement.getAttribute("data-theme") !== "light";
  const pal = isDark
    ? {
        bg: "#070D1B",
        bleedTint: "rgba(255, 77, 46, 0.04)",
        frameBg: "#0A1428",
        grid: "rgba(255, 179, 107, 0.12)",
        tick: "rgba(255, 179, 107, 0.78)",
        safeDash: "rgba(255, 179, 107, 0.48)",
        bracket: "#FFB36B",
        margLabel: "rgba(154, 168, 190, 0.85)",
        margVal: "#F2F2E9",
        margBleed: "#FF8A73",
        errStroke: "#FF4D2E",
        warnStroke: "#FFB36B",
        passStroke: "#34D399",
        maskStroke: "#38BDF8",
        oobBadge: "#FFE4DF",
        crosshair: "#FFB36B",
        calloutBg: "rgba(7, 12, 26, 0.96)",
        calloutText: "#F2F2E9",
        emptyText: "#34D399",
      }
    : {
        bg: "#EDE9DF",
        bleedTint: "rgba(194, 59, 30, 0.035)",
        frameBg: "#FAF8F2",
        grid: "rgba(16, 29, 53, 0.12)",
        tick: "#3A4B69",
        safeDash: "rgba(16, 29, 53, 0.45)",
        bracket: "#B4691E",
        margLabel: "#4B5B76",
        margVal: "#0E1A33",
        margBleed: "#B91C1C",
        errStroke: "#C23B1E",
        warnStroke: "#B45309",
        passStroke: "#15803D",
        maskStroke: "#0369A1",
        oobBadge: "#991B1B",
        crosshair: "#0E1A33",
        calloutBg: "#0E1A33",
        calloutText: "#FAF8F2",
        emptyText: "#166534",
      };

  // Observatory coordinate sheet ground with subtle celestial radial glow
  ctx.fillStyle = pal.bg;
  ctx.fillRect(0, 0, cw, ch);
  if (isDark) {
    const rad = ctx.createRadialGradient(cw * 0.52, ch * 0.48, 24, cw * 0.52, ch * 0.48, Math.max(cw, ch) * 0.62);
    rad.addColorStop(0, "rgba(36, 55, 79, 0.34)");
    rad.addColorStop(1, "rgba(7, 13, 27, 0)");
    ctx.fillStyle = rad;
    ctx.fillRect(0, 0, cw, ch);
  }

  // Fit 1280x720 safe frame inside canvas with outer OOB bleed margin
  const padX = Math.max(40, cw * 0.06);
  const padY = Math.max(26, ch * 0.1);
  const availW = Math.max(100, cw - padX * 2);
  const availH = Math.max(60, ch - padY * 2);
  const aspect = 16 / 9;
  let frameW = availW;
  let frameH = frameW / aspect;
  if (frameH > availH) {
    frameH = availH;
    frameW = frameH * aspect;
  }
  const fx = (cw - frameW) / 2;
  const fy = (ch - frameH) / 2;

  // Outer OOB bleed zone subtle wash + crisp 1280x720 safe plane
  ctx.fillStyle = pal.bleedTint;
  ctx.fillRect(0, 0, cw, ch);
  ctx.fillStyle = pal.frameBg;
  ctx.fillRect(fx, fy, frameW, frameH);

  // Fine 4x4 studio coordinate grid inside 1280x720
  ctx.strokeStyle = pal.grid;
  ctx.lineWidth = 1;
  ctx.font = '500 11px "JetBrains Mono", monospace';
  ctx.fillStyle = pal.tick;

  for (let i = 0; i <= 4; i += 1) {
    const gx = Math.round(fx + (frameW * i) / 4) + 0.5;
    ctx.beginPath();
    ctx.moveTo(gx, fy);
    ctx.lineTo(gx, fy + frameH);
    ctx.stroke();
    const xLabel = String(Math.round((1280 * i) / 4));
    ctx.textAlign = "center";
    ctx.fillText(xLabel, gx, fy - 7);
  }
  for (let j = 0; j <= 4; j += 1) {
    const gy = Math.round(fy + (frameH * j) / 4) + 0.5;
    ctx.beginPath();
    ctx.moveTo(fx, gy);
    ctx.lineTo(fx + frameW, gy);
    ctx.stroke();
    const yLabel = String(Math.round((720 * j) / 4));
    ctx.textAlign = "right";
    ctx.fillText(yLabel, fx - 8, gy + 3.5);
  }

  // Safe 1280x720 boundary (dashed border so OOB boxes visibly poke outside)
  ctx.save();
  ctx.strokeStyle = pal.safeDash;
  ctx.setLineDash([5, 4]);
  ctx.lineWidth = 1.2;
  ctx.strokeRect(fx, fy, frameW, frameH);
  ctx.restore();

  // Registration corner brackets
  const arm = 8;
  ctx.strokeStyle = pal.bracket;
  ctx.lineWidth = 1.6;
  const corners = [
    [fx, fy, 1, 1],
    [fx + frameW, fy, -1, 1],
    [fx, fy + frameH, 1, -1],
    [fx + frameW, fy + frameH, -1, -1],
  ];
  for (const [cx, cy, dx, dy] of corners) {
    ctx.beginPath();
    ctx.moveTo(cx + dx * arm, cy);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx, cy + dy * arm);
    ctx.stroke();
  }

  // High-contrast coordinate marginalia when canvas is wider than 16:9 frame
  if (fx > 116) {
    ctx.save();
    ctx.font = '600 11px "JetBrains Mono", monospace';
    ctx.fillStyle = pal.margLabel;
    ctx.textAlign = "left";
    ctx.fillText("PLANE", 16, fy + 14);
    ctx.fillStyle = pal.margVal;
    ctx.fillText("1280×720", 16, fy + 29);
    ctx.fillStyle = pal.margLabel;
    ctx.fillText("ORIGIN", 16, fy + 55);
    ctx.fillStyle = pal.margVal;
    ctx.fillText("(0, 0) TL", 16, fy + 70);

    const rightX = fx + frameW + 24;
    if (cw - rightX > 96) {
      ctx.fillStyle = pal.margLabel;
      ctx.fillText("FOOTPRINTS", rightX, fy + 14);
      ctx.fillStyle = pal.margVal;
      ctx.fillText(`${state.errors.length} mapped`, rightX, fy + 29);
      ctx.fillStyle = pal.margBleed;
      ctx.fillText("BLEED ZONE", rightX, fy + 55);
      ctx.fillStyle = pal.margLabel;
      ctx.fillText("x>1280 / y>720", rightX, fy + 70);
    }
    ctx.restore();
  }

  const hits = [];
  const filter = state.spatialFilter;
  const hoverIdx = state.spatialHoverIdx;
  const hasFocus = Boolean(filter) || hoverIdx !== null;
  let hasPointAnim = false;

  const toX = (px, fw) => fx + (px / fw) * frameW;
  const toY = (py, fh) => fy + (py / fh) * frameH;

  state.errors.forEach((err, idx) => {
    const loc = err.location || {};
    const { w: fw, h: fh } = getFrameDims(err.frame_id);
    const isAcked = err.severity === "WARNING" && Boolean(state.reviewedWarnings[warningKey(err)]);
    const matchesFilter =
      !filter ||
      (filter.kind === "rule" && err.error_type === filter.value) ||
      (filter.kind === "class" && err.class_name === filter.value);
    const isFocused = hoverIdx === idx || (Boolean(filter) && matchesFilter);
    const alpha = !hasFocus ? 0.94 : isFocused ? 1.0 : 0.2;

    const strokeCol =
      err.severity === "ERROR" ? pal.errStroke : isAcked ? pal.passStroke : pal.warnStroke;
    const glowRgba =
      err.severity === "ERROR"
        ? `rgba(255, 77, 46, ${isFocused ? 0.2 : 0.085})`
        : isAcked
        ? `rgba(52, 211, 153, ${isFocused ? 0.18 : 0.08})`
        : `rgba(255, 179, 107, ${isFocused ? 0.2 : 0.085})`;

    ctx.save();
    ctx.globalAlpha = alpha;

    if (Array.isArray(loc.bbox) && loc.bbox.length === 4) {
      const [x1, y1, x2, y2] = loc.bbox;
      const rx = toX(x1, fw);
      const ry = toY(y1, fh);
      const rw = Math.max(8, toX(x2, fw) - rx);
      const rh = Math.max(8, toY(y2, fh) - ry);

      ctx.fillStyle = glowRgba;
      ctx.fillRect(rx, ry, rw, rh);
      ctx.strokeStyle = strokeCol;
      ctx.lineWidth = isFocused ? 2.1 : 1.3;
      ctx.strokeRect(rx, ry, rw, rh);

      // Observatory ranked-magnitude coordinate ring + luminous star core
      const centerX = rx + rw / 2;
      const centerY = ry + rh / 2;
      const areaNorm = Math.min(1, Math.sqrt((rw * rh) / Math.max(1, frameW * frameH)) * 2.2);
      const magRadius = (err.severity === "ERROR" ? 13 : 10) + areaNorm * 14;
      ctx.save();
      ctx.beginPath();
      ctx.arc(centerX, centerY, magRadius, 0, Math.PI * 2);
      ctx.strokeStyle = strokeCol;
      ctx.lineWidth = isFocused ? 1.8 : 1.15;
      ctx.globalAlpha = alpha * (isFocused ? 0.95 : 0.65);
      ctx.stroke();

      if (isFocused) {
        ctx.beginPath();
        ctx.arc(centerX, centerY, magRadius + 6, 0, Math.PI * 2);
        ctx.strokeStyle = pal.crosshair;
        ctx.lineWidth = 1;
        ctx.setLineDash([3, 3]);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(centerX - magRadius - 10, centerY);
        ctx.lineTo(centerX - magRadius - 3, centerY);
        ctx.moveTo(centerX + magRadius + 3, centerY);
        ctx.lineTo(centerX + magRadius + 10, centerY);
        ctx.moveTo(centerX, centerY - magRadius - 10);
        ctx.lineTo(centerX, centerY - magRadius - 3);
        ctx.moveTo(centerX, centerY + magRadius + 3);
        ctx.lineTo(centerX, centerY + magRadius + 10);
        ctx.stroke();
      }

      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.arc(centerX, centerY, isFocused ? 4.2 : 3.1, 0, Math.PI * 2);
      ctx.fillStyle = strokeCol;
      ctx.fill();
      ctx.restore();

      // OOB protrusion indicator when bbox exceeds [0..fw, 0..fh]
      if (x1 < 0 || y1 < 0 || x2 > fw || y2 > fh) {
        ctx.save();
        ctx.font = '700 9.5px "JetBrains Mono", monospace';
        const tagW = 26;
        const tagH = 14;
        const tagX = Math.max(4, Math.min(cw - tagW - 4, rx + rw - tagW));
        const tagY = Math.max(4, ry - tagH - 4);
        ctx.fillStyle = isDark ? "rgba(127, 29, 29, 0.92)" : "#FEF2F2";
        ctx.strokeStyle = pal.errStroke;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(tagX, tagY, tagW, tagH, 3);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = pal.oobBadge;
        ctx.textAlign = "center";
        ctx.fillText("OOB", tagX + tagW / 2, tagY + 10);
        ctx.restore();
      }

      hits.push({ idx, x: rx - 4, y: ry - 4, w: rw + 8, h: rh + 8, cx: rx + rw / 2, cy: ry });
    }

    if (Array.isArray(loc.mask_bbox) && loc.mask_bbox.length === 4) {
      const [mx1, my1, mx2, my2] = loc.mask_bbox;
      const mrx = toX(mx1, fw);
      const mry = toY(my1, fh);
      const mrw = Math.max(8, toX(mx2, fw) - mrx);
      const mrh = Math.max(8, toY(my2, fh) - mry);
      ctx.save();
      ctx.strokeStyle = pal.maskStroke;
      ctx.setLineDash([4, 3]);
      ctx.lineWidth = isFocused ? 2 : 1.5;
      ctx.strokeRect(mrx, mry, mrw, mrh);
      ctx.restore();
      if (!Array.isArray(loc.bbox)) {
        hits.push({ idx, x: mrx - 4, y: mry - 4, w: mrw + 8, h: mrh + 8, cx: mrx + mrw / 2, cy: mry });
      }
    }

    if (Array.isArray(loc.point) && loc.point.length === 2) {
      hasPointAnim = true;
      const px = toX(loc.point[0], fw);
      const py = toY(loc.point[1], fh);
      const phase = prefersReducedMotion() ? 0.35 : ((pulseTime / 1400) % 1);
      const ringR = 6 + phase * 12;

      ctx.beginPath();
      ctx.arc(px, py, ringR, 0, Math.PI * 2);
      ctx.strokeStyle = strokeCol;
      ctx.globalAlpha = alpha * (1 - phase) * 0.75;
      ctx.lineWidth = 1.4;
      ctx.stroke();

      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.arc(px, py, isFocused ? 5.5 : 4.2, 0, Math.PI * 2);
      ctx.fillStyle = strokeCol;
      ctx.fill();

      // Surveyor crosshair (+)
      ctx.strokeStyle = pal.crosshair;
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.moveTo(px - 8, py);
      ctx.lineTo(px + 8, py);
      ctx.moveTo(px, py - 8);
      ctx.lineTo(px, py + 8);
      ctx.stroke();

      hits.push({ idx, x: px - 12, y: py - 12, w: 24, h: 24, cx: px, cy: py - 10 });
    }

    ctx.restore();
  });

  // Draw floating coordinate callout pill on hovered/filtered target
  const calloutHit =
    hoverIdx !== null
      ? hits.find((h) => h.idx === hoverIdx)
      : filter
      ? hits.find((h) => {
          const e = state.errors[h.idx];
          return (
            (filter.kind === "rule" && e?.error_type === filter.value) ||
            (filter.kind === "class" && e?.class_name === filter.value)
          );
        })
      : null;

  if (calloutHit) {
    const err = state.errors[calloutHit.idx];
    if (err) {
      const label = `${err.error_type} · ${err.class_name}`;
      ctx.font = '600 11px "JetBrains Mono", monospace';
      const tw = ctx.measureText(label).width;
      const bw = tw + 14;
      const bh = 22;
      const bx = Math.max(8, Math.min(cw - bw - 8, calloutHit.cx - bw / 2));
      const by = Math.max(8, calloutHit.cy - bh - 8);

      ctx.fillStyle = pal.calloutBg;
      ctx.strokeStyle = err.severity === "ERROR" ? "#FCA5A5" : "#FCD34D";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.roundRect(bx, by, bw, bh, 5);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = pal.calloutText;
      ctx.textAlign = "left";
      ctx.fillText(label, bx + 7, by + 14.5);
    }
  }

  if (state.errors.length === 0) {
    ctx.fillStyle = pal.emptyText;
    ctx.font = '600 12px "IBM Plex Sans", sans-serif';
    ctx.textAlign = "center";
    ctx.fillText(
      state.lang === "vi" ? "0 vùng lỗi trên hệ tọa độ 1280×720 (RELEASE)" : "0 defect footprints on 1280×720 plane (RELEASE)",
      cw / 2,
      ch / 2
    );
  }

  ctx.restore();
  state.spatialHitBoxes = hits;

  // Manage subtle 60fps pulse loop only when points exist, canvas visible, and not reduced-motion
  if (hasPointAnim && state.errors.length <= 200 && state.spatialInView && !prefersReducedMotion() && !document.hidden) {
    if (!state.spatialRafId) {
      const tick = (ts) => {
        state.spatialRafId = null;
        if (!state.spatialInView || document.hidden || prefersReducedMotion()) return;
        renderSpatialMap(ts);
      };
      state.spatialRafId = window.requestAnimationFrame(tick);
    }
  }
}

function initSpatialCanvas() {
  const canvas = $("spatial-defect-canvas");
  const shell = $("spatial-canvas-shell");
  if (!canvas || !shell) return;

  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => renderSpatialMap());
    ro.observe(shell);
  }

  if (typeof IntersectionObserver === "function") {
    const io = new IntersectionObserver((entries) => {
      state.spatialInView = Boolean(entries[0]?.isIntersecting);
      if (state.spatialInView) renderSpatialMap();
    });
    io.observe(shell);
  } else {
    state.spatialInView = true;
  }

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && state.spatialInView) renderSpatialMap();
  });

  const hitTest = (clientX, clientY) => {
    const rect = canvas.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;
    for (let i = state.spatialHitBoxes.length - 1; i >= 0; i -= 1) {
      const h = state.spatialHitBoxes[i];
      if (x >= h.x && x <= h.x + h.w && y >= h.y && y <= h.y + h.h) {
        return h.idx;
      }
    }
    return null;
  };

  canvas.addEventListener("mousemove", (e) => {
    const found = hitTest(e.clientX, e.clientY);
    canvas.style.cursor = found !== null ? "pointer" : "crosshair";
    if (found !== state.spatialHoverIdx) {
      state.spatialHoverIdx = found;
      updateSpatialHudAndCrossLit();
      renderSpatialMap();
    }
  });

  canvas.addEventListener("mouseleave", () => {
    if (state.spatialHoverIdx !== null) {
      state.spatialHoverIdx = null;
      updateSpatialHudAndCrossLit();
      renderSpatialMap();
    }
  });

  const inspectSpatialIndex = (idx) => {
    if (idx === null || idx === undefined) return;
    withViewTransition(
      () => {
        state.filterExactRule = "";
        state.filterExactClass = "";
        if ($("filter-severity")) $("filter-severity").value = "ALL";
        if ($("filter-category")) $("filter-category").value = "ALL";
        if ($("input-search")) $("input-search").value = "";
        switchView("workbench", { animate: false });
        applyFiltersAndRender();
        selectError(idx, { scrollIntoView: true });
      },
      { morphSourceEl: shell }
    );
  };

  canvas.addEventListener("click", (e) => {
    const found = hitTest(e.clientX, e.clientY);
    if (found === null) return;
    inspectSpatialIndex(found);
  });

  canvas.addEventListener("keydown", (e) => {
    const hitIdxs = [...new Set(state.spatialHitBoxes.map((h) => h.idx))];
    if (!hitIdxs.length) return;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      const pos = hitIdxs.indexOf(state.spatialHoverIdx);
      state.spatialHoverIdx = hitIdxs[(pos + 1) % hitIdxs.length];
      updateSpatialHudAndCrossLit();
      renderSpatialMap();
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      const pos = hitIdxs.indexOf(state.spatialHoverIdx);
      state.spatialHoverIdx = hitIdxs[(pos <= 0 ? hitIdxs.length : pos) - 1];
      updateSpatialHudAndCrossLit();
      renderSpatialMap();
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      const target = state.spatialHoverIdx !== null ? state.spatialHoverIdx : hitIdxs[0];
      inspectSpatialIndex(target);
    } else if (e.key === "Escape") {
      state.spatialHoverIdx = null;
      updateSpatialHudAndCrossLit();
      renderSpatialMap();
    }
  });

  canvas.addEventListener("blur", () => {
    if (state.spatialHoverIdx !== null) {
      state.spatialHoverIdx = null;
      updateSpatialHudAndCrossLit();
      renderSpatialMap();
    }
  });
}


  return {
    scheduleFrameLoupe,
    hideFrameLoupe,
    showFrameLoupe,
    getFrameDims,
    updateSpatialHudAndCrossLit,
    renderSpatialMap,
    initSpatialCanvas,
  };
}
