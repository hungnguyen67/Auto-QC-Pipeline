/**
 * T022 Auto-QC — Observatory Split Stage Landing Controller
 * Interactive Hero Light-Table (draggable/resizable BBox), Draggable Specimens,
 * Read-Only Spring-Locked Pipeline + Deterministic Audit Receipt,
 * Profile A/B/C Explorer (19 Cityscapes RGB swatches + live Bezier curve),
 * 3-State Release Gate Simulator, and Shell Transition to Web App.
 */

(() => {
  const W = 1280;
  const H = 720;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const RM = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let landingInitialized = false;

  function bootLandingModules() {
    if (landingInitialized) return;
    landingInitialized = true;
    initHeroLightTable();
    initSpecimensBoard();
    initInvariants();
    initProfiles();
    initGateSimulator();
    initScrollMotion();
    window.dispatchEvent(new CustomEvent("landing:ready"));
  }

  /* ---------- Shell Mode Switch (Landing <-> Web App on /) ---------- */
  function setShellMode(mode, { pushHistory = false, animate = false } = {}) {
    const isStandaloneLanding = window.location.pathname === "/landing";
    const isApp = !isStandaloneLanding && mode === "app";
    const cssLanding = document.getElementById("css-landing");
    const wipe = document.getElementById("lWipe");

    const applyMode = () => {
      if (cssLanding && !isStandaloneLanding) {
        cssLanding.media = isApp ? "print" : "all";
      }
      document.body.classList.toggle("mode-app", isApp);
      document.body.classList.toggle("mode-landing", !isApp);
      if (!isApp) {
        bootLandingModules();
      }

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
    };

    if (animate && wipe && !RM()) {
      wipe.classList.remove("go");
      void wipe.offsetWidth;
      wipe.classList.add("go");
      window.setTimeout(applyMode, 280);
    } else {
      applyMode();
    }
  }

  const LANDING_HASHES = new Set(["#landing", "#top", "#specimens", "#invariants", "#profiles", "#gate"]);

  function syncShellFromLocation() {
    const isStandaloneLanding = window.location.pathname === "/landing";
    if (isStandaloneLanding || LANDING_HASHES.has(window.location.hash)) {
      setShellMode("landing", { pushHistory: false, animate: false });
    } else {
      setShellMode("app", { pushHistory: false, animate: false });
    }
  }

  function initShellSwitch() {
    syncShellFromLocation();

    $$("[data-enter-app]").forEach((el) => {
      el.addEventListener("click", (event) => {
        if (window.location.pathname === "/landing") {
          if (el.tagName !== "A") {
            window.location.href = "/";
          }
          return;
        }
        event.preventDefault();
        setShellMode("app", { pushHistory: true, animate: true });
      });
    });

    const backBtn = document.getElementById("btn-back-landing");
    if (backBtn) {
      backBtn.addEventListener("click", () => {
        window.location.href = "/landing";
      });
    }

    window.addEventListener("hashchange", syncShellFromLocation);
    window.addEventListener("popstate", syncShellFromLocation);
  }

  /* ---------- Stamp Helper (Observatory Italic EB Garamond) ---------- */
  function setStamp(el, st, label) {
    if (!el) return;
    const txt = label || { rework: "Rework", hold: "Hold", release: "Release" }[st] || "Rework";
    el.classList.remove("rework", "hold", "release");
    el.classList.add(st);
    el.textContent = txt;
    el.classList.remove("thunk");
    void el.offsetWidth;
    el.classList.add("thunk");
  }

  function svgPt(svg, e) {
    const p = svg.createSVGPoint();
    p.x = e.clientX;
    p.y = e.clientY;
    const ctm = svg.getScreenCTM();
    return ctm ? p.matrixTransform(ctm.inverse()) : { x: 0, y: 0 };
  }

  /* ---------- Vector Scene Helpers (Profile A/C illustrations) ---------- */
  function rng(seed) {
    let s = seed;
    return () => {
      s = (s * 16807) % 2147483647;
      return s / 2147483647;
    };
  }

  function streetBase(seed) {
    const r = rng(seed);
    let s = `<rect width="${W}" height="${H}" fill="url(#lSky)"/>`;
    let x = -30;
    while (x < W + 20) {
      const w = 70 + r() * 120;
      const h = 70 + r() * 190;
      const c = r() > 0.5 ? "#17243F" : "#111C33";
      s += `<rect x="${x.toFixed(0)}" y="${(400 - h).toFixed(0)}" width="${w.toFixed(0)}" height="${h.toFixed(0)}" fill="${c}"/>`;
      for (let wy = 400 - h + 18; wy < 382; wy += 28) {
        for (let wx = x + 12; wx < x + w - 14; wx += 22) {
          if (r() > 0.45) {
            s += `<rect x="${wx.toFixed(0)}" y="${wy.toFixed(0)}" width="8" height="11" fill="#FFB36B" opacity="0.18"/>`;
          }
        }
      }
      x += w + 4 + r() * 24;
    }
    s += `<rect y="394" width="${W}" height="32" fill="#182744"/>`;
    s += `<rect y="424" width="${W}" height="296" fill="url(#lRoad)"/>`;
    s += `<rect y="424" width="${W}" height="2" fill="#FFB36B" opacity="0.35"/>`;
    for (let i = 0; i < 9; i += 1) {
      s += `<rect x="${i * 160 + 30}" y="566" width="84" height="7" rx="2" fill="#F2F2E9" opacity="0.45"/>`;
    }
    s += `<rect y="700" width="${W}" height="4" fill="#F2F2E9" opacity="0.28"/>`;
    return s;
  }

  function drawCar(x, y, w, h, c) {
    return `<g>
      <ellipse cx="${x + w / 2}" cy="${y + h * 0.92}" rx="${w * 0.52}" ry="${h * 0.07}" fill="#050914" opacity="0.55"/>
      <path d="M${x + w * 0.2} ${y + h * 0.42} L${x + w * 0.31} ${y + h * 0.07} Q${x + w * 0.33} ${y + h * 0.03} ${x + w * 0.38} ${y + h * 0.03} L${x + w * 0.68} ${y + h * 0.03} Q${x + w * 0.73} ${y + h * 0.03} ${x + w * 0.75} ${y + h * 0.08} L${x + w * 0.85} ${y + h * 0.42} Z" fill="${c}"/>
      <path d="M${x + w * 0.27} ${y + h * 0.4} L${x + w * 0.35} ${y + h * 0.12} L${x + w * 0.51} ${y + h * 0.12} L${x + w * 0.51} ${y + h * 0.4} Z M${x + w * 0.55} ${y + h * 0.4} L${x + w * 0.55} ${y + h * 0.12} L${x + w * 0.7} ${y + h * 0.12} L${x + w * 0.79} ${y + h * 0.4} Z" fill="#AFC0D9" opacity="0.72"/>
      <rect x="${x}" y="${y + h * 0.38}" width="${w}" height="${h * 0.42}" rx="${h * 0.12}" fill="${c}"/>
      <rect x="${x + w * 0.02}" y="${y + h * 0.5}" width="${w * 0.08}" height="${h * 0.08}" rx="3" fill="#FFB36B"/>
      <rect x="${x + w * 0.9}" y="${y + h * 0.5}" width="${w * 0.08}" height="${h * 0.08}" rx="3" fill="#FF4D2E"/>
      <circle cx="${x + w * 0.22}" cy="${y + h * 0.8}" r="${h * 0.14}" fill="#070C1A"/>
      <circle cx="${x + w * 0.22}" cy="${y + h * 0.8}" r="${h * 0.06}" fill="#7488A8"/>
      <circle cx="${x + w * 0.78}" cy="${y + h * 0.8}" r="${h * 0.14}" fill="#070C1A"/>
      <circle cx="${x + w * 0.78}" cy="${y + h * 0.8}" r="${h * 0.06}" fill="#7488A8"/>
    </g>`;
  }

  function drawTruck(x, y, w, h) {
    return `<g>
      <ellipse cx="${x + w / 2}" cy="${y + h * 0.93}" rx="${w * 0.52}" ry="${h * 0.05}" fill="#050914" opacity="0.55"/>
      <rect x="${x}" y="${y}" width="${w * 0.66}" height="${h * 0.78}" rx="6" fill="#324667"/>
      <rect x="${x + w * 0.04}" y="${y + h * 0.08}" width="${w * 0.58}" height="${h * 0.04}" fill="#FFB36B" opacity="0.4"/>
      <path d="M${x + w * 0.68} ${y + h * 0.78} V${y + h * 0.32} Q${x + w * 0.68} ${y + h * 0.26} ${x + w * 0.74} ${y + h * 0.26} H${x + w * 0.9} L${x + w} ${y + h * 0.48} V${y + h * 0.78} Z" fill="#465D84"/>
      <path d="M${x + w * 0.73} ${y + h * 0.46} V${y + h * 0.32} H${x + w * 0.88} L${x + w * 0.95} ${y + h * 0.46} Z" fill="#AFC0D9" opacity="0.72"/>
      <rect x="${x}" y="${y + h * 0.76}" width="${w}" height="${h * 0.06}" fill="#141F36"/>
      ${[0.14, 0.32, 0.84]
        .map(
          (k) =>
            `<circle cx="${x + w * k}" cy="${y + h * 0.84}" r="${h * 0.1}" fill="#070C1A"/><circle cx="${x + w * k}" cy="${y + h * 0.84}" r="${h * 0.04}" fill="#7488A8"/>`
        )
        .join("")}
    </g>`;
  }

  /* ================= 1. HERO INTERACTIVE LIGHT-TABLE ================= */
  function initHeroLightTable() {
    const hs = document.getElementById("heroSvg");
    if (!hs) return;

    const HB = { x: 1080, y: 416, w: 225, h: 186, trunc: false };

    hs.innerHTML = `
      <g font-family="JetBrains Mono, monospace" font-size="18" fill="#FFB36B">
        <line x1="0" y1="-34" x2="1280" y2="-34" stroke="rgba(255,179,107,0.48)"/>
        <line x1="0" y1="-44" x2="0" y2="-24" stroke="rgba(255,179,107,0.68)"/>
        <line x1="1280" y1="-44" x2="1280" y2="-24" stroke="rgba(255,179,107,0.68)"/>
        <rect x="580" y="-48" width="120" height="28" fill="#0D1629"/>
        <text x="640" y="-28" text-anchor="middle">W 1280</text>
        <line x1="-34" y1="0" x2="-34" y2="720" stroke="rgba(255,179,107,0.48)"/>
        <line x1="-44" y1="0" x2="-24" y2="0" stroke="rgba(255,179,107,0.68)"/>
        <line x1="-44" y1="720" x2="-24" y2="720" stroke="rgba(255,179,107,0.68)"/>
        <text x="-42" y="370" text-anchor="middle" transform="rotate(-90 -42 360)">H 720</text>
      </g>
      <rect x="6" y="12" width="1280" height="720" rx="2" fill="#040812" opacity="0.58"/>
      <g clip-path="url(#lClipFrame)">
        <image href="/static/hero-frame.jpg?v=2" x="0" y="0" width="1280" height="720" preserveAspectRatio="xMidYMid slice"/>
        <rect width="1280" height="720" fill="#0A1021" opacity="0.24"/>
      </g>
      <rect width="1280" height="720" fill="none" stroke="rgba(255,179,107,0.62)" stroke-width="2"/>
      <text x="12" y="752" font-family="JetBrains Mono, monospace" font-size="17" fill="#9CB0CE">G01_B001.jpg · 1280×720 · DRAGGABLE BBOX</text>
      <g id="hGuides" opacity="0" pointer-events="none">
        <line id="gx" y1="0" y2="720" stroke="#38BDF8" stroke-width="1.5" stroke-dasharray="6 6"/>
        <line id="gy" x1="0" x2="1280" stroke="#38BDF8" stroke-width="1.5" stroke-dasharray="6 6"/>
        <g id="gTag">
          <rect width="166" height="32" rx="3" fill="#070C1A" stroke="#38BDF8" stroke-width="1.5"/>
          <text x="10" y="22" fill="#F2F2E9" font-family="JetBrains Mono, monospace" font-size="16"></text>
        </g>
      </g>
      <rect x="466" y="446" width="214" height="142" fill="rgba(52,211,153,0.08)" stroke="#34D399" stroke-width="3" opacity="0.88"/>
      <g pointer-events="none">
        <rect x="466" y="414" width="136" height="30" rx="2" fill="#070C1A" stroke="#34D399" stroke-width="1.5"/>
        <text x="476" y="435" font-family="JetBrains Mono, monospace" font-size="16" fill="#A7F3D0">car · VALID</text>
      </g>
      <g id="hBox">
        <rect id="hOver" fill="url(#lHatch)" mask="url(#lOutside)"/>
        <rect id="hRect" class="bx" fill="rgba(255,77,46,0.12)" stroke-width="4"/>
        <g id="hHandles"></g>
        <g id="hTag" pointer-events="none">
          <rect rx="3" height="40"/>
          <text y="27" font-family="JetBrains Mono, monospace" font-size="18" font-weight="600" fill="#FFFFFF"></text>
        </g>
      </g>`;

    const hRect = document.getElementById("hRect");
    const hOver = document.getElementById("hOver");
    const hTag = document.getElementById("hTag");
    const hH = document.getElementById("hHandles");
    const hint = document.getElementById("hint");

    ["nw", "ne", "sw", "se"].forEach((k) => {
      hH.insertAdjacentHTML(
        "beforeend",
        `<rect class="hd ${k}" data-h="${k}" width="22" height="22" rx="2" fill="#F2F2E9" stroke-width="3"/>`
      );
    });

    function evalBox(b) {
      const over = Math.max(0, b.x + b.w - W, -b.x, b.y + b.h - H, -b.y);
      const gap = Math.min(b.x, b.y, W - (b.x + b.w), H - (b.y + b.h));
      if (over > 0.5) return { st: "rework", code: "BBOX_OUT_OF_BOUNDS", extra: `+${Math.round(over)}px` };
      if (gap <= 2 && !b.trunc) return { st: "hold", code: "TRUNCATED_BOUNDARY_MISMATCH", extra: "truncated=false" };
      return { st: "release", code: "PASS", extra: gap <= 2 ? "truncated=true" : "trong khung" };
    }

    let lastSt = "";
    function renderHero() {
      const b = HB;
      const r = evalBox(b);
      const col = { rework: "#FF4D2E", hold: "#FFB36B", release: "#34D399" }[r.st];
      const tagFill = { rework: "#C83217", hold: "#9E5A14", release: "#0F766E" }[r.st];
      const boxFill = {
        rework: "rgba(255,77,46,0.12)",
        hold: "rgba(255,179,107,0.13)",
        release: "rgba(52,211,153,0.12)",
      }[r.st];

      hRect.setAttribute("x", b.x);
      hRect.setAttribute("y", b.y);
      hRect.setAttribute("width", b.w);
      hRect.setAttribute("height", b.h);
      hRect.setAttribute("stroke", col);
      hRect.setAttribute("fill", boxFill);

      hOver.setAttribute("x", b.x);
      hOver.setAttribute("y", b.y);
      hOver.setAttribute("width", b.w);
      hOver.setAttribute("height", b.h);

      const pos = {
        nw: [b.x, b.y],
        ne: [b.x + b.w, b.y],
        sw: [b.x, b.y + b.h],
        se: [b.x + b.w, b.y + b.h],
      };
      $$(".hd", hH).forEach((h) => {
        const p = pos[h.dataset.h];
        h.setAttribute("x", p[0] - 11);
        h.setAttribute("y", p[1] - 11);
        h.setAttribute("stroke", col);
      });

      const labelText = `car · x_max ${Math.round(b.x + b.w)} ${b.x + b.w > W + 0.5 ? "> W" : "<= W"} · ${
        r.code === "PASS" ? "PASS" : r.code
      } ${r.extra}`;
      const tx = $("text", hTag);
      tx.textContent = labelText;
      const tw = labelText.length * 10.9 + 26;
      const tagX = clamp(b.x, -56, 1410 - tw);
      const tagY = b.y - 52 < -56 ? b.y + b.h + 12 : b.y - 52;
      hTag.setAttribute("transform", `translate(${tagX},${tagY})`);
      $("rect", hTag).setAttribute("width", tw);
      $("rect", hTag).setAttribute("fill", tagFill);
      tx.setAttribute("x", 12);

      if (r.st !== lastSt) {
        const hadPrev = lastSt !== "";
        setStamp(document.getElementById("heroStamp"), r.st);
        lastSt = r.st;
        if (hadPrev) {
          window.dispatchEvent(new CustomEvent("landing:verdict", { detail: { source: "hero", state: r.st } }));
        }
      }

      const xValEl = document.getElementById("xVal");
      const xReadEl = document.getElementById("xread");
      const xFillEl = document.getElementById("xFill");
      if (xValEl) xValEl.textContent = String(Math.round(b.x + b.w));
      if (xReadEl) {
        xReadEl.style.setProperty(
          "--c",
          { rework: "var(--l-rework)", hold: "var(--l-glow-amber)", release: "var(--l-pass)" }[r.st]
        );
      }
      if (xFillEl) xFillEl.style.width = `${clamp(((b.x + b.w) / 1400) * 100, 0, 100)}%`;

      const truncValEl = document.getElementById("truncVal");
      const truncChipEl = document.getElementById("truncChip");
      if (truncValEl) truncValEl.textContent = String(b.trunc);
      if (truncChipEl) truncChipEl.setAttribute("aria-pressed", String(b.trunc));
    }

    let drag = null;
    hs.addEventListener("pointerdown", (e) => {
      const t = e.target;
      if (!(t === hRect || t.classList.contains("hd"))) return;
      e.preventDefault();
      hs.setPointerCapture(e.pointerId);
      drag = { mode: t.dataset.h || "move", p0: svgPt(hs, e), b0: { ...HB } };
      if (hint) hint.classList.add("gone");
      $$("[data-preset]").forEach((c) => c.setAttribute("aria-pressed", "false"));
    });

    hs.addEventListener("pointermove", (e) => {
      const p = svgPt(hs, e);
      const inside = p.x >= 0 && p.x <= W && p.y >= 0 && p.y <= H;
      const g = document.getElementById("hGuides");
      if (g) g.setAttribute("opacity", inside || drag ? "1" : "0");
      const gx = document.getElementById("gx");
      const gy = document.getElementById("gy");
      if (gx) {
        gx.setAttribute("x1", p.x);
        gx.setAttribute("x2", p.x);
      }
      if (gy) {
        gy.setAttribute("y1", p.y);
        gy.setAttribute("y2", p.y);
      }
      const gTag = document.getElementById("gTag");
      if (gTag) {
        $("text", gTag).textContent = `x ${Math.round(p.x)} · y ${Math.round(p.y)}`;
        gTag.setAttribute("transform", `translate(${clamp(p.x + 14, 0, 1110)},${clamp(p.y + 14, 0, 686)})`);
      }

      if (!drag) return;
      const dx = p.x - drag.p0.x;
      const dy = p.y - drag.p0.y;
      const b0 = drag.b0;
      if (drag.mode === "move") {
        HB.x = clamp(Math.round(b0.x + dx), -56, 1410 - b0.w);
        HB.y = clamp(Math.round(b0.y + dy), -56, 770 - b0.h);
      } else {
        let x1 = b0.x;
        let y1 = b0.y;
        let x2 = b0.x + b0.w;
        let y2 = b0.y + b0.h;
        if (drag.mode.includes("w")) x1 = Math.min(x2 - 40, b0.x + dx);
        if (drag.mode.includes("e")) x2 = Math.max(x1 + 40, b0.x + b0.w + dx);
        if (drag.mode.includes("n")) y1 = Math.min(y2 - 40, b0.y + dy);
        if (drag.mode.includes("s")) y2 = Math.max(y1 + 40, b0.y + b0.h + dy);
        HB.x = Math.round(x1);
        HB.y = Math.round(y1);
        HB.w = Math.round(x2 - x1);
        HB.h = Math.round(y2 - y1);
      }

      if (Math.abs(HB.x + HB.w - W) < 8) {
        if (drag.mode !== "move") HB.w = W - HB.x;
        else HB.x = W - HB.w;
      }
      renderHero();
    });

    hs.addEventListener("pointerup", () => {
      drag = null;
    });
    hs.addEventListener("pointerleave", () => {
      if (!drag) {
        const g = document.getElementById("hGuides");
        if (g) g.setAttribute("opacity", "0");
      }
    });

    function tweenTo(tgt) {
      if (RM()) {
        Object.assign(HB, tgt);
        renderHero();
        return;
      }
      const start = { ...HB };
      const t0 = performance.now();
      const dur = 480;
      function step(now) {
        const k = clamp((now - t0) / dur, 0, 1);
        const ease = 1 - Math.pow(1 - k, 3);
        ["x", "y", "w", "h"].forEach((key) => {
          HB[key] = Math.round(start[key] + (tgt[key] - start[key]) * ease);
        });
        renderHero();
        if (k < 1) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    }

    $$("[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        $$("[data-preset]").forEach((x) => x.setAttribute("aria-pressed", String(x === btn)));
        if (hint) hint.classList.add("gone");
        const k = btn.dataset.preset;
        if (k === "oob") {
          HB.trunc = false;
          tweenTo({ x: 1080, y: 416, w: 225, h: 186 });
        } else if (k === "edge") {
          HB.trunc = false;
          tweenTo({ x: 1090, y: 416, w: 190, h: 186 });
        } else if (k === "fix") {
          HB.trunc = true;
          tweenTo({ x: 1090, y: 416, w: 190, h: 186 });
        }
      });
    });

    const truncChip = document.getElementById("truncChip");
    if (truncChip) {
      truncChip.addEventListener("click", () => {
        HB.trunc = !HB.trunc;
        $$("[data-preset]").forEach((x) => x.setAttribute("aria-pressed", "false"));
        renderHero();
      });
    }

    renderHero();
  }

  /* ================= 2. SPECIMENS BOARD (DRAGGABLE + FIX TOGGLE) ================= */
  function initSpecimensBoard() {
    const board = document.getElementById("board");
    if (!board) return;

    const SPECS = [
      {
        code: "BBOX_OUT_OF_BOUNDS",
        meta: "x_max 1305 > W 1280",
        sev: "err",
        pos: [5, 7],
        r: -3.2,
        svg: `<rect x="14" y="14" width="172" height="102" fill="#FAF8F2" stroke="#0E1A33" stroke-width="1.5"/>
          <rect x="120" y="48" width="56" height="34" rx="3" fill="#475569"/>
          <g class="bad"><rect x="112" y="40" width="88" height="50" fill="url(#lHatchS)" mask="url(#lSm1)"/><rect x="112" y="40" width="88" height="50" fill="none" stroke="#B52F15" stroke-width="2.5"/></g>
          <g class="good"><rect x="112" y="40" width="74" height="50" fill="none" stroke="#0F766E" stroke-width="2.5"/></g>
          <mask id="lSm1"><rect width="210" height="140" fill="#fff"/><rect x="14" y="14" width="172" height="102" fill="#000"/></mask>`,
      },
      {
        code: "POLYGON_SELF_INTERSECTION",
        meta: "giao điểm [412, 490]",
        sev: "err",
        pos: [21, 44],
        r: 2.6,
        svg: `<rect x="0" y="0" width="200" height="130" fill="#EDE9DF"/>
          <g class="bad"><path d="M120 30 L60 70 L30 115 L175 115 L120 70 L60 30 Z" fill="rgba(181,47,21,0.16)" stroke="#B52F15" stroke-width="2.5" stroke-linejoin="round"/><circle cx="90" cy="50" r="9" fill="none" stroke="#B52F15" stroke-width="2"/><circle cx="90" cy="50" r="2.5" fill="#B52F15"/></g>
          <g class="good"><path d="M60 30 L120 30 L175 115 L30 115 Z" fill="rgba(15,118,110,0.16)" stroke="#0F766E" stroke-width="2.5"/></g>`,
      },
      {
        code: "CLICK NOISE",
        meta: "2 × 1.5 px · nhiễu click",
        sev: "err",
        pos: [37, 6],
        r: -1.8,
        svg: `<rect x="0" y="0" width="200" height="130" fill="#EDE9DF"/>
          <rect x="40" y="60" width="2" height="1.5" fill="#B52F15"/>
          <g class="bad"><circle cx="41" cy="61" r="7" fill="none" stroke="#0E1A33" stroke-width="1.2"/><line x1="46" y1="56" x2="96" y2="36" stroke="#0E1A33" stroke-width="1"/><circle cx="130" cy="58" r="44" fill="#FAF8F2" stroke="#0E1A33" stroke-width="1.5"/><rect x="112" y="46" width="36" height="26" fill="rgba(181,47,21,0.12)" stroke="#B52F15" stroke-width="2.5"/><text x="130" y="120" text-anchor="middle" font-family="JetBrains Mono" font-size="11" fill="#52617A">× 18</text></g>
          <g class="good"><text x="100" y="70" text-anchor="middle" font-family="EB Garamond, Georgia, serif" font-size="18" font-weight="600" fill="#0F766E">Đã loại bỏ</text></g>`,
      },
      {
        code: "TRAFFIC LIGHT",
        meta: "6 × 10 px · ngưỡng riêng",
        sev: "ok",
        pos: [52, 40],
        r: 3.1,
        fixedOnly: true,
        svg: `<rect x="0" y="0" width="200" height="130" fill="#DDE6EE"/>
          <rect x="97" y="60" width="4" height="70" fill="#36455F"/>
          <rect x="92" y="38" width="14" height="24" rx="2" fill="#0E1A33"/>
          <circle cx="99" cy="44" r="3" fill="#7F2D1F"/>
          <circle cx="99" cy="51" r="3" fill="#9E5A14"/>
          <circle cx="99" cy="57" r="3" fill="#34D399"/>
          <rect x="89" y="35" width="20" height="30" fill="none" stroke="#0F766E" stroke-width="2.2"/>
          <text x="116" y="42" font-family="JetBrains Mono" font-size="11" font-weight="600" fill="#0F766E">PASS</text>`,
      },
      {
        code: "TRUNCATED_BOUNDARY_MISMATCH",
        meta: "chạm mép · truncated",
        sev: "warn",
        pos: [67, 10],
        r: -2.4,
        svg: `<rect x="14" y="14" width="172" height="102" fill="#FAF8F2" stroke="#0E1A33" stroke-width="1.5"/>
          <rect x="118" y="44" width="68" height="44" rx="2" fill="#94A3B8"/>
          <rect x="116" y="42" width="70" height="48" fill="none" stroke-width="2.5" class="bad" stroke="#9E5A14"/>
          <rect x="116" y="42" width="70" height="48" fill="none" stroke-width="2.5" class="good" stroke="#0F766E"/>
          <text x="20" y="108" font-family="JetBrains Mono" font-size="11" class="bad" fill="#9E5A14">truncated: false</text>
          <text x="20" y="108" font-family="JetBrains Mono" font-size="11" class="good" fill="#0F766E">truncated: true</text>`,
      },
      {
        code: "MASK ↔ BBOX",
        meta: "ins_seg RGBA · IoU 0.94",
        sev: "ok",
        pos: [76, 46],
        r: 1.8,
        fixedOnly: true,
        svg: `<rect x="0" y="0" width="200" height="130" fill="#EDE9DF"/>
          <path d="M58 92 C 50 60, 78 36, 108 40 C 140 44, 150 66, 146 86 C 142 104, 70 108, 58 92 Z" fill="rgba(29,78,216,0.28)" stroke="#1D4ED8" stroke-width="1.5"/>
          <rect x="54" y="38" width="96" height="66" fill="none" stroke="#0F766E" stroke-width="2" stroke-dasharray="5 4"/>
          ${Array.from({ length: 14 }, (_, i) => {
            const a = (i / 14) * Math.PI * 2;
            return `<circle cx="${(102 + Math.cos(a) * 44).toFixed(1)}" cy="${(72 + Math.sin(a) * 30).toFixed(1)}" r="2" fill="#0E1A33"/>`;
          }).join("")}`,
      },
    ];

    let zTop = 10;
    const parallaxWeights = [-0.09, 0.06, -0.04, 0.11, -0.07, 0.08];

    SPECS.forEach((s, i) => {
      const el = document.createElement("div");
      el.className = `l-spec${s.fixedOnly ? " fixed" : ""}`;
      el.style.left = `calc(5vw + ${s.pos[0]}%)`;
      el.style.top = `${s.pos[1]}%`;
      el.style.setProperty("--r", `${s.r}deg`);
      el.dataset.rv = "pin";
      el.style.setProperty("--d", `${(0.06 + i * 0.08).toFixed(2)}s`);
      el._sp = parallaxWeights[i] || 0;

      const badTag =
        s.sev === "err"
          ? '<span class="l-tag err bad">ERROR</span>'
          : s.sev === "warn"
            ? '<span class="l-tag warn bad">WARN</span>'
            : "";

      el.innerHTML = `
        <svg viewBox="0 0 200 130" aria-hidden="true">${s.svg}</svg>
        <div class="code" style="margin-top:10px">${s.code}</div>
        <div class="row" style="margin-top:4px;align-items:center">
          <div class="meta" style="margin-top:0">${s.meta}</div>
          ${badTag}<span class="l-tag ok good">PASS</span>
        </div>
        ${
          s.fixedOnly
            ? ""
            : '<div class="row" style="margin-top:6px"><button type="button" class="fixbtn bad">sửa →</button><button type="button" class="fixbtn good">← xem lỗi</button></div>'
        }`;

      board.appendChild(el);

      let st = null;
      el.addEventListener("pointerdown", (e) => {
        if (window.matchMedia("(max-width: 900px)").matches) return;
        if (e.target.closest(".fixbtn")) return;
        st = { x: e.clientX, y: e.clientY, l: el.offsetLeft, t: el.offsetTop };
        el.setPointerCapture(e.pointerId);
        el.classList.add("dragging");
        el.style.zIndex = String(++zTop);
      });

      el.addEventListener("pointermove", (e) => {
        if (!st) return;
        el.style.left = `${st.l + e.clientX - st.x}px`;
        el.style.top = `${st.t + e.clientY - st.y}px`;
      });

      el.addEventListener("pointerup", () => {
        if (!st) return;
        st = null;
        el.classList.remove("dragging");
      });

      $$(".fixbtn", el).forEach((b) =>
        b.addEventListener("click", () => {
          el.classList.toggle("fixed");
          el.classList.remove("fix-pulse");
          void el.offsetWidth;
          el.classList.add("fix-pulse");
          window.dispatchEvent(new CustomEvent("landing:ui-tick"));
        })
      );
    });
  }

  /* ================= 3. INVARIANTS (READ-ONLY + AUDIT RECEIPT) ================= */
  function initInvariants() {
    const src = document.getElementById("srcFile");
    const lockNote = document.getElementById("lockNote");
    if (src) {
      let sd = null;
      let alertTimer = null;

      src.addEventListener("pointerdown", (e) => {
        sd = { x: e.clientX, y: e.clientY };
        src.setPointerCapture(e.pointerId);
      });

      src.addEventListener("pointermove", (e) => {
        if (!sd || src.dataset.overdriveSpring === "1") return;
        const dx = e.clientX - sd.x;
        const dy = e.clientY - sd.y;
        const k = 0.14;
        src.style.transform = `translate(${(dx * k).toFixed(1)}px, ${(dy * k).toFixed(1)}px) rotate(${(dx * 0.012).toFixed(2)}deg)`;
      });

      const triggerLocked = () => {
        sd = null;
        if (src.dataset.overdriveSpring !== "1") {
          src.style.transform = "";
          src.classList.remove("shake");
          void src.offsetWidth;
          src.classList.add("shake");
        }
        if (lockNote) {
          lockNote.textContent = "Chỉ đọc — Auto-QC không bao giờ ghi vào file gốc.";
          lockNote.classList.add("alert");
          window.clearTimeout(alertTimer);
          alertTimer = window.setTimeout(() => lockNote.classList.remove("alert"), 1800);
        }
      };

      src.addEventListener("pointerup", triggerLocked);
      src.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          triggerLocked();
        }
      });
    }

    const runsEl = document.getElementById("runs");
    const uniqEl = document.getElementById("uniq");
    const rerunBtn = document.getElementById("rerun");
    if (runsEl && uniqEl) {
      let runN = 0;
      function addRun() {
        runN += 1;
        const t = new Date().toTimeString().slice(0, 8);
        const row = document.createElement("div");
        row.innerHTML = `<span>#${String(runN).padStart(2, "0")}</span><span>${t}</span><span>9f4c82a1e04b · REWORK</span><span class="same">${
          runN === 1 ? "gốc" : "= #01"
        }</span>`;
        runsEl.appendChild(row);
        if (runsEl.children.length > 8) runsEl.firstElementChild.remove();
        uniqEl.textContent = `1 · sau ${runN} lần chạy`;
      }
      addRun();
      addRun();
      if (rerunBtn) {
        rerunBtn.addEventListener("click", () => {
          addRun();
          window.dispatchEvent(new CustomEvent("landing:receipt-run"));
        });
      }
    }
  }

  /* ================= 4. PROFILES (A / B / C + BEZIER) ================= */
  function initProfiles() {
    const ps = document.getElementById("profSvg");
    const swatchesEl = document.getElementById("swatches");
    const factsEl = document.getElementById("pfacts");
    const bzNoteEl = document.getElementById("bzNote");
    if (!ps) return;

    const CITY = [
      ["road", "#804080"],
      ["sidewalk", "#F423E8"],
      ["building", "#464646"],
      ["wall", "#66669C"],
      ["fence", "#BE9999"],
      ["pole", "#999999"],
      ["traffic light", "#FAAA1E"],
      ["traffic sign", "#DCDC00"],
      ["vegetation", "#6B8E23"],
      ["terrain", "#98FB98"],
      ["sky", "#4682B4"],
      ["person", "#DC143C"],
      ["rider", "#FF0000"],
      ["car", "#00008E"],
      ["truck", "#000046"],
      ["bus", "#003C64"],
      ["train", "#005064"],
      ["motorcycle", "#0000E6"],
      ["bicycle", "#770B20"],
    ];

    const BZ = { p0: [560, 720], p1: [600, 560], p2: [700, 470], p3: [700, 424] };

    function bzPath() {
      const { p0, p1, p2, p3 } = BZ;
      return `M${p0} C${p1} ${p2} ${p3}`;
    }

    function bzPts(n = 14) {
      const { p0, p1, p2, p3 } = BZ;
      const out = [];
      for (let i = 0; i <= n; i += 1) {
        const t = i / n;
        const a = (1 - t) ** 3;
        const b = 3 * (1 - t) ** 2 * t;
        const c = 3 * (1 - t) * t * t;
        const d = t ** 3;
        out.push([a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]]);
      }
      return out;
    }

    function profA() {
      return `${streetBase(29)}${drawCar(840, 450, 150, 96, "#3F5D78")}
        <path d="M420 430 L860 430 L1260 720 L60 720 Z" fill="rgba(56,189,248,0.18)" stroke="#38BDF8" stroke-width="3"/>
        <polyline points="380,720 600,430" fill="none" stroke="#FFB36B" stroke-width="5"/>
        <polyline points="1000,720 700,430" fill="none" stroke="#FFB36B" stroke-width="5"/>
        ${[
          [380, 720],
          [490, 575],
          [600, 430],
          [1000, 720],
          [850, 575],
          [700, 430],
        ]
          .map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="7" fill="#F2F2E9" stroke="#FFB36B" stroke-width="3"/>`)
          .join("")}
        <rect x="836" y="446" width="158" height="104" fill="none" stroke="#34D399" stroke-width="3"/>
        <rect x="836" y="414" width="76" height="30" fill="#34D399"/>
        <text x="846" y="435" font-family="JetBrains Mono" font-size="17" font-weight="700" fill="#070C1A">car</text>
        <g font-family="JetBrains Mono" font-size="17" fill="#F2F2E9">
          <rect x="24" y="24" width="290" height="98" rx="4" fill="rgba(7,12,26,0.84)" stroke="rgba(255,179,107,0.4)"/>
          <text x="40" y="56">[BOX] bbox · 20 classes</text>
          <text x="40" y="80" fill="#38BDF8">[POLY] area/direct</text>
          <text x="40" y="104" fill="#FFB36B">[LINE] lane markings</text>
        </g>`;
    }

    function profB() {
      const c = Object.fromEntries(CITY);
      return `<rect width="1280" height="400" fill="${c.sky}"/>
        <rect x="0" y="150" width="240" height="250" fill="${c.building}"/>
        <rect x="250" y="90" width="200" height="310" fill="${c.building}"/>
        <rect x="900" y="130" width="380" height="270" fill="${c.building}"/>
        <circle cx="560" cy="340" r="90" fill="${c.vegetation}"/>
        <circle cx="700" cy="360" r="70" fill="${c.vegetation}"/>
        <rect x="470" y="300" width="420" height="100" fill="${c.vegetation}"/>
        <rect x="0" y="394" width="1280" height="32" fill="${c.sidewalk}"/>
        <rect x="0" y="424" width="1280" height="296" fill="${c.road}"/>
        <rect x="1100" y="190" width="8" height="234" fill="${c.pole}"/>
        <rect x="1082" y="150" width="44" height="40" fill="${c["traffic sign"]}"/>
        <rect x="380" y="250" width="6" height="174" fill="${c.pole}"/>
        <rect x="370" y="200" width="26" height="54" fill="${c["traffic light"]}"/>
        <path d="M480 455 h205 v120 h-205z M520 430 h130 l20 30 h-170z" fill="${c.car}"/>
        <rect x="760" y="330" width="58" height="160" rx="20" fill="${c.person}"/>
        <g font-family="JetBrains Mono" font-size="17" fill="#F2F2E9">
          <rect x="24" y="24" width="286" height="46" rx="4" fill="rgba(7,12,26,0.84)" stroke="rgba(52,211,153,0.5)"/>
          <text x="40" y="53" fill="#A7F3D0">z_order OK · khe hở 0 px</text>
        </g>`;
    }

    function profC() {
      const { p0, p1, p2, p3 } = BZ;
      return `${streetBase(61)}${drawCar(340, 470, 180, 110, "#3F5D78")}${drawTruck(900, 380, 260, 200)}
        <rect x="336" y="466" width="188" height="118" fill="rgba(56,189,248,0.16)" stroke="#38BDF8" stroke-width="3"/>
        <rect x="896" y="376" width="268" height="208" fill="rgba(52,211,153,0.15)" stroke="#34D399" stroke-width="3"/>
        <g id="bzG">
          <line stroke="#F2F2E9" stroke-dasharray="6 6" x1="${p0[0]}" y1="${p0[1]}" x2="${p1[0]}" y2="${p1[1]}"/>
          <line stroke="#F2F2E9" stroke-dasharray="6 6" x1="${p3[0]}" y1="${p3[1]}" x2="${p2[0]}" y2="${p2[1]}"/>
          <path d="${bzPath()}" fill="none" stroke="#FFB36B" stroke-width="6"/>
          ${bzPts()
            .map((p) => `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="4.5" fill="#0A1021" stroke="#F2F2E9" stroke-width="1.5"/>`)
            .join("")}
          ${["p1", "p2"]
            .map(
              (k) =>
                `<circle class="bzh" data-k="${k}" cx="${BZ[k][0]}" cy="${BZ[k][1]}" r="15" fill="#F2F2E9" stroke="#FF4D2E" stroke-width="4" style="cursor:grab"/>`
            )
            .join("")}
        </g>
        <g font-family="JetBrains Mono" font-size="17" fill="#F2F2E9">
          <rect x="24" y="24" width="320" height="74" rx="4" fill="rgba(7,12,26,0.84)" stroke="rgba(255,179,107,0.4)"/>
          <text x="40" y="54">det_20 · Bezier 'C'</text>
          <text x="40" y="80" fill="#FFB36B">kéo điểm điều khiển màu đỏ</text>
        </g>`;
    }

    const PROF = {
      A: { draw: profA, facts: ["20 lớp", "CVAT XML 1.1", "bbox", "polygon", "polyline"] },
      B: { draw: profB, facts: ["19 lớp", "bảng màu RGB chuẩn", "z_order", "khe hở 0 px"] },
      C: { draw: profC, facts: ["det_20", "Bezier 'C' -> tessellate", "10K ins_seg RGBA", "IoU + Δ_max"] },
    };

    let curProf = "A";
    function renderProf() {
      const P = PROF[curProf];
      ps.innerHTML = P.draw();
      if (factsEl) {
        factsEl.innerHTML =
          `<span class="kicker" style="margin-right:6px">Profile ${curProf}</span>` +
          P.facts.map((f) => `<span class="l-chip">${f}</span>`).join("");
      }
      if (swatchesEl) swatchesEl.hidden = curProf !== "B";
      if (bzNoteEl) {
        bzNoteEl.hidden = curProf !== "C";
        if (curProf === "C") bzNoteEl.textContent = `tessellated · ${bzPts().length} điểm`;
      }
    }

    if (swatchesEl) {
      swatchesEl.innerHTML = CITY.map(
        ([name, color], i) =>
          `<button type="button" style="background:${color}" aria-label="${name}"><span>${String(i).padStart(2, "0")} · ${name}</span></button>`
      ).join("");
    }

    $$(".l-letters button").forEach((btn) => {
      btn.addEventListener("click", () => {
        $$(".l-letters button").forEach((x) => x.setAttribute("aria-selected", String(x === btn)));
        curProf = btn.dataset.prof || "A";
        renderProf();
        if (!RM()) {
          ps.classList.remove("swap");
          void ps.getBoundingClientRect();
          ps.classList.add("swap");
        }
        window.dispatchEvent(new CustomEvent("landing:ui-tick"));
      });
    });

    let bzd = null;
    ps.addEventListener("pointerdown", (e) => {
      const h = e.target.closest(".bzh");
      if (!h) return;
      bzd = h.dataset.k;
      ps.setPointerCapture(e.pointerId);
    });

    ps.addEventListener("pointermove", (e) => {
      if (!bzd) return;
      const p = svgPt(ps, e);
      BZ[bzd] = [clamp(Math.round(p.x), 0, W), clamp(Math.round(p.y), 280, H)];
      renderProf();
    });

    ps.addEventListener("pointerup", () => {
      bzd = null;
    });

    renderProf();
  }

  /* ================= 5. RELEASE GATE SIMULATOR ================= */
  function initGateSimulator() {
    const eValEl = document.getElementById("eVal");
    const wRangeEl = document.getElementById("wRange");
    const gStampEl = document.getElementById("gStamp");
    const puckEl = document.getElementById("puck");
    const gLineEl = document.getElementById("gLine");
    const gWhyEl = document.getElementById("gWhy");
    const rngValEl = $(".l-ctl label .rng-v");
    const thrEl = $(".l-rng .thr");

    if (!eValEl || !wRangeEl || !gStampEl) return;

    const G = { e: 1, w: 25 };
    const decide = (e, w, thr) => (e > 0 ? "rework" : w >= thr ? "hold" : "release");

    function renderGate() {
      eValEl.textContent = String(G.e);
      wRangeEl.style.setProperty("--p", `${(G.w / 50) * 100}%`);
      if (rngValEl) rngValEl.textContent = `· ${G.w}%`;
      const s = decide(G.e, G.w, 10);

      if (gStampEl.dataset.s !== s) {
        const hadPrev = Boolean(gStampEl.dataset.s);
        gStampEl.dataset.s = s;
        setStamp(gStampEl, s);
        if (hadPrev) {
          window.dispatchEvent(new CustomEvent("landing:verdict", { detail: { source: "gate", state: s } }));
        }
      }

      if (puckEl) {
        puckEl.style.left = { rework: "16.66%", hold: "50%", release: "83.33%" }[s];
        puckEl.style.background = { rework: "#FF7860", hold: "#FFB36B", release: "#34D399" }[s];
      }

      $$(".l-stops div").forEach((d) => d.classList.toggle("on", d.dataset.s === s));
      if (gLineEl) {
        gLineEl.textContent = {
          rework: "Có lỗi chặn — sửa trên CVAT rồi quét lại.",
          hold: "Không còn lỗi chặn, nhưng cảnh báo chưa được ký duyệt.",
          release: "Sẵn sàng gửi Cross-Review.",
        }[s];
      }
      if (gWhyEl) {
        gWhyEl.textContent =
          s === "rework"
            ? `ERROR = ${G.e} >= 1`
            : `ERROR = 0 · WARNING ${G.w}% ${G.w >= 10 ? ">=" : "<"} 10%`;
      }
    }

    const eMinus = document.getElementById("eMinus");
    const ePlus = document.getElementById("ePlus");
    if (eMinus) {
      eMinus.addEventListener("click", () => {
        G.e = Math.max(0, G.e - 1);
        renderGate();
        window.dispatchEvent(new CustomEvent("landing:ui-tick"));
      });
    }
    if (ePlus) {
      ePlus.addEventListener("click", () => {
        G.e = Math.min(9, G.e + 1);
        renderGate();
        window.dispatchEvent(new CustomEvent("landing:ui-tick"));
      });
    }
    wRangeEl.addEventListener("input", (e) => {
      G.w = Number(e.target.value);
      renderGate();
    });
    if (thrEl) {
      thrEl.style.left = `calc(${(10 / 50) * 100}% + ${10 - (20 * 10) / 50}px)`;
    }

    renderGate();
  }

  /* ================= 6. SCROLL CHOREOGRAPHY & SCROLLSPY ================= */
  function initScrollMotion() {
    const landingRoot = document.getElementById("landing-shell");
    if (!landingRoot) return;

    function splitWords(root) {
      let i = 0;
      (function walk(node) {
        Array.from(node.childNodes).forEach((n) => {
          if (n.nodeType === 3) {
            const parts = n.textContent.split(/(\s+)/);
            const frag = document.createDocumentFragment();
            parts.forEach((t) => {
              if (!t) return;
              if (/^\s+$/.test(t)) {
                frag.appendChild(document.createTextNode(t));
                return;
              }
              const w = document.createElement("span");
              w.className = "sw";
              const inner = document.createElement("span");
              inner.textContent = t;
              inner.style.setProperty("--i", String(i++));
              w.appendChild(inner);
              frag.appendChild(w);
            });
            n.replaceWith(frag);
          } else if (n.nodeType === 1 && n.tagName !== "svg") {
            walk(n);
          }
        });
      })(root);
    }

    $$(".l-sec-head h2, .l-cta-box h3", landingRoot).forEach(splitWords);

    const revIO = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (!en.isIntersecting) return;
          const t0 = en.target;
          revIO.unobserve(t0);
          const t = t0._rvChild || t0;
          t.classList.add("in");
          if (t.classList.contains("l-verdict")) {
            const st = document.getElementById("gStamp");
            if (st) window.setTimeout(() => setStamp(st, st.dataset.s || "rework"), 380);
          }
        });
      },
      { threshold: 0.14, rootMargin: "0px 0px -6% 0px" }
    );

    $$("[data-rv], .l-sec-head, .l-cta-box", landingRoot).forEach((el) => {
      if (RM()) {
        el.classList.add("in");
        return;
      }
      if (/^(wipe|print)$/.test(el.dataset.rv || "") && el.parentElement) {
        el.parentElement._rvChild = el;
        revIO.observe(el.parentElement);
      } else {
        revIO.observe(el);
      }
    });

    const heroEl = document.getElementById("top");
    const stageEl = $(".l-stage", landingRoot);
    const copyEl = $(".l-hero-copy", landingRoot);
    const xEl = document.getElementById("xread");
    const roEl = $(".l-readout", landingRoot);
    const matEl = $(".l-mat", landingRoot);
    const hStamp = document.getElementById("heroStamp");
    const gateEl = document.getElementById("gate");
    const sprog = document.getElementById("sprog");
    const boardEl = document.getElementById("board");
    const lettersEl = $(".l-letters", landingRoot);
    const navEl = document.getElementById("lNav");

    let ticking = false;
    function updateMotion() {
      ticking = false;
      if (document.body.classList.contains("mode-app")) return;

      const y = window.scrollY;
      const vh = window.innerHeight;
      const max = Math.max(1, document.documentElement.scrollHeight - vh);
      if (sprog) sprog.style.transform = `scaleX(${(y / max).toFixed(4)})`;
      if (navEl) navEl.classList.toggle("scrolled", y > 28);

      if (RM() || !heroEl) return;

      const desk = window.innerWidth > 900;
      const p = clamp(y / Math.max(1, heroEl.offsetHeight), 0, 1);
      const cards = $$(".l-spec", landingRoot);

      if (desk) {
        if (stageEl) stageEl.style.translate = `0 ${(-p * 64).toFixed(1)}px`;
        if (copyEl) copyEl.style.translate = `0 ${(-p * 140).toFixed(1)}px`;
        if (xEl) {
          xEl.style.translate = `0 ${(-p * 220).toFixed(1)}px`;
          xEl.style.opacity = String(clamp(1 - p * 1.5, 0, 1).toFixed(3));
        }
        if (roEl) roEl.style.opacity = String(clamp(1 - p * 2.0, 0, 1).toFixed(3));
        if (matEl) matEl.style.borderBottomLeftRadius = `${(28 + p * 140).toFixed(0)}px`;
        if (hStamp) {
          hStamp.style.setProperty("--rot", `${(-6 - p * 14).toFixed(2)}deg`);
          hStamp.style.translate = `${(-p * 34).toFixed(1)}px ${(-p * 26).toFixed(1)}px`;
        }
        if (boardEl) {
          const r = boardEl.getBoundingClientRect();
          if (r.bottom > -200 && r.top < vh + 200) {
            const off = r.top + r.height / 2 - vh / 2;
            cards.forEach((c) => c.style.setProperty("--py", `${(off * (c._sp || 0)).toFixed(1)}px`));
          }
        }
        if (lettersEl) {
          const lr = lettersEl.getBoundingClientRect();
          if (lr.bottom > 0 && lr.top < vh) {
            const off = lr.top + lr.height / 2 - vh / 2;
            $$(".l-letters .L", landingRoot).forEach((L, idx) => {
              L.style.translate = `${(off * (0.035 + idx * 0.025)).toFixed(1)}px 0`;
            });
          }
        }
      } else {
        [stageEl, copyEl, xEl, hStamp].forEach((el) => {
          if (el) el.style.translate = "";
        });
        if (roEl) roEl.style.opacity = "";
        cards.forEach((c) => c.style.removeProperty("--py"));
      }

      if (gateEl) {
        const g = gateEl.getBoundingClientRect();
        const gp = clamp((vh - g.top) / (vh * 0.72), 0, 1);
        gateEl.style.setProperty("--gi", (1 - gp).toFixed(3));
      }
    }

    const requestMotion = () => {
      if (!ticking) {
        ticking = true;
        requestAnimationFrame(updateMotion);
      }
    };

    window.addEventListener("scroll", requestMotion, { passive: true });
    window.addEventListener("resize", requestMotion);
    updateMotion();

    const navList = $(".l-nav ul", landingRoot);
    const navLinks = $$(".l-nav li a", landingRoot);
    let navSlider = null;
    if (navList) {
      navSlider = document.createElement("span");
      navSlider.className = "l-nav-slider";
      navSlider.setAttribute("aria-hidden", "true");
      navList.prepend(navSlider);
      navList.classList.add("has-slider");
    }

    function positionSlider(linkEl) {
      if (!navSlider || !navList || !linkEl) return;
      const listRect = navList.getBoundingClientRect();
      const itemRect = linkEl.getBoundingClientRect();
      if (!itemRect.width) return;
      const x = itemRect.left - listRect.left;
      navSlider.style.width = `${itemRect.width}px`;
      navSlider.style.transform = `translateX(${x}px)`;
      navSlider.style.opacity = "1";
    }

    function setActiveNav(sectionId) {
      let activeLink = null;
      navLinks.forEach((a) => {
        const on = a.dataset.spy === sectionId;
        a.classList.toggle("on", on);
        if (on) activeLink = a;
      });
      if (activeLink) positionSlider(activeLink);
    }

    let spyLockUntil = 0;
    function scrollToSection(sectionId) {
      const target = document.getElementById(sectionId);
      if (!target) return;
      spyLockUntil = performance.now() + 750;
      setActiveNav(sectionId);
      const behavior = RM() ? "auto" : "smooth";
      if (sectionId === "top") {
        window.scrollTo({ top: 0, behavior });
      } else {
        target.scrollIntoView({ behavior, block: "start" });
      }
      if (window.location.pathname === "/landing") {
        history.replaceState(null, "", `#${sectionId}`);
      }
      window.dispatchEvent(new CustomEvent("landing:ui-tick"));
    }

    $$('.l-nav a[href^="#"], .l-hero-cta a[href^="#"]', landingRoot).forEach((link) => {
      link.addEventListener("click", (event) => {
        const href = link.getAttribute("href") || "";
        const id = href.replace(/^#/, "");
        if (!id || !document.getElementById(id)) return;
        event.preventDefault();
        scrollToSection(id);
      });
    });

    const syncSliderNow = () => {
      const active = navLinks.find((a) => a.classList.contains("on")) || navLinks[0];
      if (active) positionSlider(active);
    };
    requestAnimationFrame(syncSliderNow);
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(syncSliderNow).catch(() => {});
    }
    window.addEventListener("resize", syncSliderNow);

    const spyIO = new IntersectionObserver(
      (entries) => {
        if (performance.now() < spyLockUntil) return;
        entries.forEach((en) => {
          if (en.isIntersecting) {
            setActiveNav(en.target.id);
          }
        });
      },
      { rootMargin: "-42% 0px -50% 0px" }
    );

    ["top", "specimens", "invariants", "profiles", "gate"].forEach((id) => {
      const target = document.getElementById(id);
      if (target) spyIO.observe(target);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initShellSwitch();
  });
})();
