/**
 * T022 Auto-QC — Observatory Overdrive Engine v2
 * Genuine browser-pushing optical metrology theatre across all 5 landing sections:
 *  00 HERO:       Live Constellation & Radar Sweep Canvas + Dual-Mode 10x Pixel / Real-Time Sobel CV Edge Loupe
 *                 + Luminous Scan Curtain + Kinetic Verdict Particle Burst
 *  01 SPECIMENS:  Elastic Card-to-Card Collision Physics + 3D Holographic Glare Tilt + Live String Board
 *                 + Choreographed "Sửa toàn bộ" 3D Flip Domino Cascade
 *  02 INVARIANTS: Live 60fps Optical Data-Packet Bus + Tension-Metered Read-Only Steel Cable + Hash Scramble Roll
 *  03 PROFILES:   Live Profile B 19-Class Semantic Isolation Spotlight + Live Profile C CAD Bezier Curvature Comb
 *  04 GATE:       Reactive Atmosphere & Celebratory Particle Burst + 10% Magnetic Detent + Iris Lock-On Portal
 *  AUDIO:         Opt-in Web Audio API Procedural Mechanical Synthesizer (SFX toggle in top bar)
 */

(() => {
  const W = 1280;
  const H = 720;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const RM = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ================= 1. PROCEDURAL WEB AUDIO SYNTHESIZER ================= */
  const AudioEngine = (() => {
    let ctx = null;
    let enabled = false;

    function ensureCtx() {
      if (!enabled) return null;
      if (!ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        ctx = new AC();
      }
      if (ctx.state === "suspended") ctx.resume().catch(() => {});
      return ctx;
    }

    function noiseBurst(c, startTime, duration, freq, gainVal) {
      const len = Math.max(1, Math.floor(c.sampleRate * duration));
      const buf = c.createBuffer(1, len, c.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < len; i += 1) {
        data[i] = (Math.random() * 2 - 1) * Math.exp((-i / len) * 5.5);
      }
      const src = c.createBufferSource();
      src.buffer = buf;
      const filter = c.createBiquadFilter();
      filter.type = "bandpass";
      filter.frequency.value = freq;
      filter.Q.value = 1.6;
      const g = c.createGain();
      g.gain.setValueAtTime(gainVal, startTime);
      g.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);
      src.connect(filter).connect(g).connect(c.destination);
      src.start(startTime);
    }

    return {
      isEnabled: () => enabled,
      toggle() {
        enabled = !enabled;
        if (enabled) this.chime(587.33);
        return enabled;
      },
      detent(strong = false) {
        const c = ensureCtx();
        if (!c) return;
        const t = c.currentTime;
        const osc = c.createOscillator();
        const g = c.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(strong ? 980 : 720, t);
        osc.frequency.exponentialRampToValueAtTime(strong ? 260 : 220, t + 0.03);
        g.gain.setValueAtTime(strong ? 0.1 : 0.055, t);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.035);
        osc.connect(g).connect(c.destination);
        osc.start(t);
        osc.stop(t + 0.04);
      },
      chime(freq = 523.25) {
        const c = ensureCtx();
        if (!c) return;
        const t = c.currentTime;
        const osc = c.createOscillator();
        const g = c.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, t);
        g.gain.setValueAtTime(0.08, t);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.24);
        osc.connect(g).connect(c.destination);
        osc.start(t);
        osc.stop(t + 0.26);
      },
      stampThunk(state = "rework") {
        const c = ensureCtx();
        if (!c) return;
        const t = c.currentTime;
        const osc = c.createOscillator();
        const g = c.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(155, t);
        osc.frequency.exponentialRampToValueAtTime(38, t + 0.16);
        g.gain.setValueAtTime(0.22, t);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.18);
        osc.connect(g).connect(c.destination);
        osc.start(t);
        osc.stop(t + 0.19);
        noiseBurst(c, t, 0.06, 980, 0.09);

        const freqs =
          state === "release"
            ? [523.25, 659.25, 783.99]
            : state === "hold"
              ? [440, 554.37]
              : [196, 146.83];
        freqs.forEach((f, idx) => {
          const o = c.createOscillator();
          const og = c.createGain();
          o.type = "sine";
          o.frequency.setValueAtTime(f, t + 0.02 + idx * 0.04);
          og.gain.setValueAtTime(0.06, t + 0.02 + idx * 0.04);
          og.gain.exponentialRampToValueAtTime(0.0001, t + 0.28 + idx * 0.04);
          o.connect(og).connect(c.destination);
          o.start(t + 0.02 + idx * 0.04);
          o.stop(t + 0.3 + idx * 0.04);
        });
      },
      thermalPrint() {
        const c = ensureCtx();
        if (!c) return;
        const base = c.currentTime;
        for (let i = 0; i < 8; i += 1) {
          noiseBurst(c, base + i * 0.026, 0.018, 2100 + i * 180, 0.055);
        }
      },
      lockClunk() {
        const c = ensureCtx();
        if (!c) return;
        const t = c.currentTime;
        [340, 185].forEach((freq, i) => {
          const o = c.createOscillator();
          const g = c.createGain();
          o.type = "square";
          const f = c.createBiquadFilter();
          f.type = "lowpass";
          f.frequency.value = 840;
          o.frequency.setValueAtTime(freq, t + i * 0.042);
          o.frequency.exponentialRampToValueAtTime(freq * 0.5, t + i * 0.042 + 0.055);
          g.gain.setValueAtTime(0.09, t + i * 0.042);
          g.gain.exponentialRampToValueAtTime(0.0001, t + i * 0.042 + 0.065);
          o.connect(f).connect(g).connect(c.destination);
          o.start(t + i * 0.042);
          o.stop(t + i * 0.042 + 0.07);
        });
      },
      portalWhoosh() {
        const c = ensureCtx();
        if (!c) return;
        const t = c.currentTime;
        const o = c.createOscillator();
        const g = c.createGain();
        o.type = "sine";
        o.frequency.setValueAtTime(180, t);
        o.frequency.exponentialRampToValueAtTime(640, t + 0.26);
        g.gain.setValueAtTime(0.11, t);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.32);
        o.connect(g).connect(c.destination);
        o.start(t);
        o.stop(t + 0.34);
      },
    };
  })();

  /* ================= 2. LIVE CONSTELLATION & RADAR SWEEP CANVAS ================= */
  function createAstroLayer(sectionEl, { centerBiasX = 0.68, centerBiasY = 0.46 } = {}) {
    if (!sectionEl) return null;
    const canvas = document.createElement("canvas");
    canvas.className = "l-astro-canvas";
    canvas.setAttribute("aria-hidden", "true");
    sectionEl.prepend(canvas);

    const ctx = canvas.getContext("2d");
    if (!ctx) return null;

    let width = 0;
    let height = 0;
    let dpr = 1;
    let visible = false;
    let rafId = 0;
    let accentRgb = "255, 179, 107";
    let boostUntil = 0;
    const pointer = { x: 0, y: 0, tx: 0, ty: 0, px: -999, py: -999, active: false };
    const sparks = [];

    let seed = 4219;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };

    const stars = Array.from({ length: 110 }, () => ({
      x: rand(),
      y: rand(),
      z: 0.25 + rand() * 0.85,
      r: 0.9 + rand() * 1.8,
      phase: rand() * Math.PI * 2,
      speed: 0.5 + rand() * 1.1,
      vx: (rand() - 0.5) * 0.00004,
      vy: (rand() - 0.5) * 0.00004,
      tint: rand() > 0.6 ? "amber" : rand() > 0.3 ? "stardust" : "fog",
    }));

    function spawnBurst(normX, normY, rgb, count = 36) {
      if (RM()) return;
      const bx = width * normX;
      const by = height * normY;
      boostUntil = performance.now() + 900;
      for (let i = 0; i < count; i += 1) {
        const a = (i / count) * Math.PI * 2 + (Math.random() - 0.5) * 0.35;
        const spd = 2.2 + Math.random() * 6.5;
        sparks.push({
          x: bx,
          y: by,
          vx: Math.cos(a) * spd,
          vy: Math.sin(a) * spd,
          life: 1,
          decay: 0.016 + Math.random() * 0.018,
          len: 5 + Math.random() * 11,
          rgb,
        });
      }
    }

    function resize() {
      const rect = sectionEl.getBoundingClientRect();
      width = Math.max(1, Math.round(rect.width));
      height = Math.max(1, Math.round(rect.height));
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw(performance.now());
    }

    function draw(now) {
      const t = now * 0.001;
      const boosted = now < boostUntil ? (boostUntil - now) / 900 : 0;
      pointer.x += (pointer.tx - pointer.x) * 0.08;
      pointer.y += (pointer.ty - pointer.y) * 0.08;

      ctx.clearRect(0, 0, width, height);

      const cx = width * centerBiasX + pointer.x * 34;
      const cy = height * centerBiasY + pointer.y * 24;
      const maxR = Math.max(width, height) * 0.62;

      // Ambient atmospheric glow behind optical center
      const grad = ctx.createRadialGradient(cx, cy, 20, cx, cy, maxR * 0.9);
      grad.addColorStop(0, `rgba(${accentRgb}, ${(0.12 + boosted * 0.14).toFixed(3)})`);
      grad.addColorStop(0.55, `rgba(${accentRgb}, ${(0.035 + boosted * 0.05).toFixed(3)})`);
      grad.addColorStop(1, "rgba(10, 16, 33, 0)");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, width, height);

      // Live rotating 360-degree radar sweep wedge
      if (!RM()) {
        const sweepAngle = t * (0.42 + boosted * 1.4);
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(sweepAngle);
        const wedge = ctx.createLinearGradient(0, 0, maxR * 0.78, 0);
        wedge.addColorStop(0, `rgba(${accentRgb}, ${(0.16 + boosted * 0.14).toFixed(3)})`);
        wedge.addColorStop(1, `rgba(${accentRgb}, 0)`);
        ctx.fillStyle = wedge;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.arc(0, 0, maxR * 0.78, -0.32, 0);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = `rgba(${accentRgb}, ${(0.42 + boosted * 0.3).toFixed(3)})`;
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(maxR * 0.78, 0);
        ctx.stroke();
        ctx.restore();
      }

      // Concentric engraved celestial coordinate arcs + degree ticks
      ctx.save();
      [0.28, 0.48, 0.7, 0.94].forEach((k, idx) => {
        const radius = maxR * k;
        const rot = RM() ? 0 : t * (idx % 2 === 0 ? 0.045 : -0.032) * (1 + idx * 0.18);
        ctx.beginPath();
        ctx.strokeStyle =
          idx === 1
            ? `rgba(${accentRgb}, ${(0.34 + boosted * 0.25).toFixed(3)})`
            : `rgba(175, 192, 217, ${idx === 0 ? 0.18 : 0.12})`;
        ctx.lineWidth = idx === 1 ? 1.4 : 1;
        ctx.setLineDash(idx % 2 === 0 ? [5, 11] : [26, 14]);
        ctx.arc(cx, cy, radius, rot, rot + Math.PI * 2);
        ctx.stroke();

        if (idx === 1) {
          ctx.setLineDash([]);
          for (let deg = 0; deg < 360; deg += 10) {
            const a = rot + (deg * Math.PI) / 180;
            const major = deg % 30 === 0;
            const len = major ? 14 : 6;
            ctx.beginPath();
            ctx.strokeStyle = `rgba(${accentRgb}, ${major ? 0.58 : 0.24})`;
            ctx.moveTo(cx + Math.cos(a) * (radius - len), cy + Math.sin(a) * (radius - len));
            ctx.lineTo(cx + Math.cos(a) * (radius + 3), cy + Math.sin(a) * (radius + 3));
            ctx.stroke();
          }
        }
      });
      ctx.restore();

      // Twinkling stars + live pointer constellation triangulation lines
      const screenPts = [];
      for (let i = 0; i < stars.length; i += 1) {
        const s = stars[i];
        if (!RM()) {
          s.x = (s.x + s.vx + 1) % 1;
          s.y = (s.y + s.vy + 1) % 1;
        }
        const px = s.x * width - pointer.x * 32 * s.z;
        const py = s.y * height - pointer.y * 22 * s.z;
        screenPts.push([px, py, s]);

        const pulse = RM() ? 0.72 : 0.4 + 0.6 * (0.5 + 0.5 * Math.sin(t * s.speed + s.phase));
        const col =
          s.tint === "amber"
            ? `rgba(${accentRgb}, ${(0.78 * pulse).toFixed(3)})`
            : s.tint === "stardust"
              ? `rgba(242, 242, 233, ${(0.68 * pulse).toFixed(3)})`
              : `rgba(175, 192, 217, ${(0.48 * pulse).toFixed(3)})`;
        ctx.fillStyle = col;
        ctx.beginPath();
        ctx.arc(px, py, s.r, 0, Math.PI * 2);
        ctx.fill();

        // Pointer constellation triangulation web (within 190px of cursor)
        if (pointer.active && !RM()) {
          const dist = Math.hypot(px - pointer.px, py - pointer.py);
          if (dist < 190) {
            const alpha = (1 - dist / 190) * 0.48;
            ctx.strokeStyle = `rgba(${accentRgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 0.9;
            ctx.beginPath();
            ctx.moveTo(pointer.px, pointer.py);
            ctx.lineTo(px, py);
            ctx.stroke();
          }
        }
      }

      // Kinetic verdict burst sparks
      for (let i = sparks.length - 1; i >= 0; i -= 1) {
        const sp = sparks[i];
        sp.x += sp.vx;
        sp.y += sp.vy;
        sp.vx *= 0.95;
        sp.vy *= 0.95;
        sp.life -= sp.decay;
        if (sp.life <= 0) {
          sparks.splice(i, 1);
          continue;
        }
        const ang = Math.atan2(sp.vy, sp.vx);
        ctx.strokeStyle = `rgba(${sp.rgb}, ${sp.life.toFixed(3)})`;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(sp.x, sp.y);
        ctx.lineTo(sp.x - Math.cos(ang) * sp.len, sp.y - Math.sin(ang) * sp.len);
        ctx.stroke();
      }
    }

    function loop(now) {
      if (!visible || document.body.classList.contains("mode-app")) {
        rafId = 0;
        return;
      }
      draw(now);
      if (!RM()) {
        rafId = requestAnimationFrame(loop);
      } else {
        rafId = 0;
      }
    }

    sectionEl.addEventListener(
      "pointermove",
      (e) => {
        const r = sectionEl.getBoundingClientRect();
        pointer.px = e.clientX - r.left;
        pointer.py = e.clientY - r.top;
        pointer.tx = (pointer.px / Math.max(1, r.width) - 0.5) * 2;
        pointer.ty = (pointer.py / Math.max(1, r.height) - 0.5) * 2;
        pointer.active = true;
      },
      { passive: true }
    );

    sectionEl.addEventListener("pointerleave", () => {
      pointer.active = false;
    });

    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          visible = en.isIntersecting;
          if (visible && !rafId) rafId = requestAnimationFrame(loop);
        });
      },
      { threshold: 0.02 }
    );
    io.observe(sectionEl);

    const ro = new ResizeObserver(resize);
    ro.observe(sectionEl);
    resize();

    return {
      setStateColor(st, burst = false) {
        accentRgb =
          st === "release" ? "52, 211, 153" : st === "hold" ? "255, 179, 107" : "255, 77, 46";
        if (burst) spawnBurst(centerBiasX, centerBiasY, accentRgb, st === "release" ? 48 : 30);
        if (RM()) draw(performance.now());
      },
    };
  }

  /* ================= 3. DUAL-MODE 10x PIXEL / SOBEL EDGE LOUPE + LASER ================= */
  function initOpticalLoupe() {
    const heroSvg = document.getElementById("heroSvg");
    const heroStage = heroSvg?.closest(".l-stage");
    if (!heroSvg || !heroStage) return;

    const srcCanvas = document.createElement("canvas");
    srcCanvas.width = W;
    srcCanvas.height = H;
    const srcCtx = srcCanvas.getContext("2d", { willReadFrequently: true });

    // Precompute full-frame real-time Sobel gradient edge map once on image load!
    const edgeCanvas = document.createElement("canvas");
    edgeCanvas.width = W;
    edgeCanvas.height = H;
    const edgeCtx = edgeCanvas.getContext("2d");

    let frameReady = false;
    let lensMode = "split"; // "split" (Pixel | Sobel Edge) | "pixel" | "edge"

    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      if (!srcCtx || !edgeCtx) return;
      const scale = Math.max(W / img.naturalWidth, H / img.naturalHeight);
      const sw = W / scale;
      const sh = H / scale;
      const sx = (img.naturalWidth - sw) / 2;
      const sy = (img.naturalHeight - sh) / 2;
      srcCtx.drawImage(img, sx, sy, sw, sh, 0, 0, W, H);

      // Fast Sobel convolution at half-res (640x360) for crisp CV edge map
      const hw = W / 2;
      const hh = H / 2;
      const tmp = document.createElement("canvas");
      tmp.width = hw;
      tmp.height = hh;
      const tCtx = tmp.getContext("2d", { willReadFrequently: true });
      tCtx.drawImage(srcCanvas, 0, 0, hw, hh);
      const srcData = tCtx.getImageData(0, 0, hw, hh).data;
      const lum = new Float32Array(hw * hh);
      for (let i = 0; i < hw * hh; i += 1) {
        const j = i * 4;
        lum[i] = srcData[j] * 0.299 + srcData[j + 1] * 0.587 + srcData[j + 2] * 0.114;
      }
      const outImg = tCtx.createImageData(hw, hh);
      const out = outImg.data;
      for (let y = 1; y < hh - 1; y += 1) {
        for (let x = 1; x < hw - 1; x += 1) {
          const idx = y * hw + x;
          const gx =
            -lum[idx - hw - 1] +
            lum[idx - hw + 1] -
            2 * lum[idx - 1] +
            2 * lum[idx + 1] -
            lum[idx + hw - 1] +
            lum[idx + hw + 1];
          const gy =
            -lum[idx - hw - 1] -
            2 * lum[idx - hw] -
            lum[idx - hw + 1] +
            lum[idx + hw - 1] +
            2 * lum[idx + hw] +
            lum[idx + hw + 1];
          const mag = clamp(Math.sqrt(gx * gx + gy * gy) * 1.15, 0, 255);
          const o = idx * 4;
          out[o] = mag > 90 ? 255 : Math.round(10 + mag * 0.5);
          out[o + 1] = mag > 90 ? 179 : Math.round(18 + mag * 1.7);
          out[o + 2] = mag > 90 ? 107 : Math.round(38 + mag * 2.1);
          out[o + 3] = 255;
        }
      }
      tCtx.putImageData(outImg, 0, 0);
      edgeCtx.imageSmoothingEnabled = false;
      edgeCtx.drawImage(tmp, 0, 0, W, H);
      frameReady = true;
    };
    img.src = heroSvg.dataset.heroSrc || "/static/hero-frame.jpg?v=2";

    // Add Lens Mode switcher chip to the Hero quick-try bar
    const readoutBar = document.querySelector(".l-readout");
    if (readoutBar && !document.getElementById("lensModeChip")) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.id = "lensModeChip";
      btn.className = "l-chip l-lens-chip";
      btn.innerHTML = `loupe: <b id="lensModeVal">PIXEL|SOBEL</b>`;
      btn.title = "Đổi chế độ kính lúp quang học: Split Pixel/Sobel, Pixel 10x, hoặc Sobel Edge";
      btn.addEventListener("click", () => {
        lensMode = lensMode === "split" ? "edge" : lensMode === "edge" ? "pixel" : "split";
        const labels = { split: "PIXEL|SOBEL", edge: "SOBEL CV", pixel: "PIXEL 10x" };
        document.getElementById("lensModeVal").textContent = labels[lensMode];
        AudioEngine.detent(true);
      });
      readoutBar.appendChild(btn);
    }

    const loupe = document.createElement("div");
    loupe.id = "lLoupe";
    loupe.className = "l-loupe";
    loupe.setAttribute("aria-hidden", "true");
    loupe.innerHTML = `
      <canvas class="l-loupe-canvas" width="168" height="168"></canvas>
      <div class="l-loupe-readout">
        <span class="l-loupe-swatch" id="lLoupeSwatch"></span>
        <span id="lLoupeCoords">x 1280 · y 512</span>
        <span id="lLoupeHex">#1A2438</span>
      </div>`;
    document.body.appendChild(loupe);

    const lCanvas = loupe.querySelector("canvas");
    const lCtx = lCanvas.getContext("2d");
    const swatchEl = document.getElementById("lLoupeSwatch");
    const coordsEl = document.getElementById("lLoupeCoords");
    const hexEl = document.getElementById("lLoupeHex");

    const scanOverlay = document.createElement("div");
    scanOverlay.className = "l-scan-beam";
    scanOverlay.setAttribute("aria-hidden", "true");
    heroStage.appendChild(scanOverlay);

    let active = false;
    let verdictState = "rework";
    const pos = { x: 0, y: 0, tx: 0, ty: 0, imgX: 640, imgY: 360 };
    let loupeRaf = 0;

    function rgbToHex(r, g, b) {
      return (
        "#" +
        [r, g, b]
          .map((n) => n.toString(16).padStart(2, "0"))
          .join("")
          .toUpperCase()
      );
    }

    function svgCoords(e) {
      const p = heroSvg.createSVGPoint();
      p.x = e.clientX;
      p.y = e.clientY;
      const ctm = heroSvg.getScreenCTM();
      return ctm ? p.matrixTransform(ctm.inverse()) : { x: -1, y: -1 };
    }

    function renderLoupe() {
      if (!active || document.body.classList.contains("mode-app")) {
        loupeRaf = 0;
        return;
      }

      pos.x += (pos.tx - pos.x) * 0.28;
      pos.y += (pos.ty - pos.y) * 0.28;

      const offsetX = pos.x > window.innerWidth - 230 ? -198 : 28;
      const offsetY = pos.y < 210 ? 28 : -194;
      const lx = clamp(pos.x + offsetX, 12, window.innerWidth - 190);
      const ly = clamp(pos.y + offsetY, 12, window.innerHeight - 216);
      loupe.style.transform = `translate3d(${lx.toFixed(1)}px, ${ly.toFixed(1)}px, 0)`;

      if (lCtx && frameReady) {
        const size = 168;
        const zoom = 10;
        const sample = size / zoom;
        const sx = pos.imgX - sample / 2;
        const sy = pos.imgY - sample / 2;

        lCtx.clearRect(0, 0, size, size);
        lCtx.save();
        lCtx.beginPath();
        lCtx.arc(size / 2, size / 2, size / 2 - 2, 0, Math.PI * 2);
        lCtx.clip();

        lCtx.fillStyle = "#070C1A";
        lCtx.fillRect(0, 0, size, size);
        lCtx.imageSmoothingEnabled = false;

        if (lensMode === "pixel") {
          lCtx.drawImage(srcCanvas, sx, sy, sample, sample, 0, 0, size, size);
        } else if (lensMode === "edge") {
          lCtx.drawImage(edgeCanvas, sx, sy, sample, sample, 0, 0, size, size);
        } else {
          // Split lens: Left half raw 10x pixel, Right half live computed Sobel CV Edge Map!
          lCtx.drawImage(srcCanvas, sx, sy, sample, sample, 0, 0, size, size);
          lCtx.save();
          lCtx.beginPath();
          lCtx.rect(size / 2, 0, size / 2, size);
          lCtx.clip();
          lCtx.drawImage(edgeCanvas, sx, sy, sample, sample, 0, 0, size, size);
          lCtx.restore();
          // Split divider hairline
          lCtx.strokeStyle = "rgba(56, 189, 248, 0.72)";
          lCtx.lineWidth = 1.2;
          lCtx.beginPath();
          lCtx.moveTo(size / 2, 0);
          lCtx.lineTo(size / 2, size);
          lCtx.stroke();
        }

        // Pixel grid overlay
        lCtx.strokeStyle = "rgba(255, 179, 107, 0.16)";
        lCtx.lineWidth = 0.75;
        const offX = (-(sx % 1) * zoom + zoom) % zoom;
        const offY = (-(sy % 1) * zoom + zoom) % zoom;
        lCtx.beginPath();
        for (let gx = offX; gx <= size; gx += zoom) {
          lCtx.moveTo(gx, 0);
          lCtx.lineTo(gx, size);
        }
        for (let gy = offY; gy <= size; gy += zoom) {
          lCtx.moveTo(0, gy);
          lCtx.lineTo(size, gy);
        }
        lCtx.stroke();

        // Glowing W=1280 OOB meridian inside loupe
        const borderX = (W - sx) * zoom;
        if (borderX >= -2 && borderX <= size + 2) {
          lCtx.fillStyle = "rgba(255, 77, 46, 0.28)";
          lCtx.fillRect(borderX, 0, size - borderX, size);
          lCtx.strokeStyle = "#FF4D2E";
          lCtx.lineWidth = 2.2;
          lCtx.setLineDash([5, 4]);
          lCtx.beginPath();
          lCtx.moveTo(borderX, 0);
          lCtx.lineTo(borderX, size);
          lCtx.stroke();
          lCtx.setLineDash([]);
        }

        // Center optical reticle
        const retColor =
          verdictState === "release" ? "#34D399" : verdictState === "hold" ? "#FFB36B" : "#FF4D2E";
        const mid = size / 2;
        lCtx.strokeStyle = retColor;
        lCtx.lineWidth = 1.6;
        lCtx.strokeRect(mid - zoom / 2, mid - zoom / 2, zoom, zoom);
        lCtx.beginPath();
        lCtx.moveTo(mid - 24, mid);
        lCtx.lineTo(mid - zoom / 2 - 4, mid);
        lCtx.moveTo(mid + zoom / 2 + 4, mid);
        lCtx.lineTo(mid + 24, mid);
        lCtx.moveTo(mid, mid - 24);
        lCtx.lineTo(mid, mid - zoom / 2 - 4);
        lCtx.moveTo(mid, mid + zoom / 2 + 4);
        lCtx.lineTo(mid, mid + 24);
        lCtx.stroke();
        lCtx.restore();

        const px = Math.round(pos.imgX);
        const py = Math.round(pos.imgY);
        const inBounds = px >= 0 && px < W && py >= 0 && py < H;
        if (coordsEl) {
          coordsEl.textContent = inBounds ? `x ${px} · y ${py}` : `OOB +${Math.max(0, px - W)}px`;
        }
        if (inBounds && srcCtx) {
          const d = srcCtx.getImageData(px, py, 1, 1).data;
          const hex = rgbToHex(d[0], d[1], d[2]);
          if (swatchEl) swatchEl.style.background = hex;
          if (hexEl) hexEl.textContent = hex;
        } else {
          if (swatchEl) swatchEl.style.background = "#FF4D2E";
          if (hexEl) hexEl.textContent = "OUT";
        }
      }

      loupeRaf = requestAnimationFrame(renderLoupe);
    }

    heroSvg.addEventListener("pointermove", (e) => {
      if (window.matchMedia("(max-width: 900px)").matches) return;
      const pt = svgCoords(e);
      const nearFrame = pt.x >= -45 && pt.x <= W + 120 && pt.y >= -30 && pt.y <= H + 30;
      if (!nearFrame) {
        active = false;
        loupe.classList.remove("on");
        return;
      }
      pos.imgX = pt.x;
      pos.imgY = pt.y;
      pos.tx = e.clientX;
      pos.ty = e.clientY;
      if (!active) {
        pos.x = e.clientX;
        pos.y = e.clientY;
        active = true;
        loupe.classList.add("on");
        if (!loupeRaf) loupeRaf = requestAnimationFrame(renderLoupe);
      }
    });

    heroSvg.addEventListener("pointerleave", () => {
      active = false;
      loupe.classList.remove("on");
    });

    function pulseShockwave(stampEl, state) {
      if (!stampEl || RM()) return;
      const color = state === "release" ? "#34D399" : state === "hold" ? "#FFB36B" : "#FF4D2E";
      [0, 140].forEach((delay) => {
        window.setTimeout(() => {
          const ring = document.createElement("span");
          ring.className = "l-shockwave";
          ring.style.setProperty("--sw-c", color);
          stampEl.appendChild(ring);
          ring.addEventListener("animationend", () => ring.remove(), { once: true });
        }, delay);
      });
    }

    function triggerRadarSweep(state) {
      if (RM()) return;
      const color = state === "release" ? "#34D399" : state === "hold" ? "#FFB36B" : "#FF4D2E";
      scanOverlay.style.setProperty("--beam-c", color);
      scanOverlay.classList.remove("sweep");
      void scanOverlay.offsetWidth;
      scanOverlay.classList.add("sweep");
    }

    window.addEventListener("landing:verdict", (e) => {
      const { source, state } = e.detail || {};
      if (!state) return;
      if (source === "hero") {
        verdictState = state;
        loupe.dataset.state = state;
        triggerRadarSweep(state);
        pulseShockwave(document.getElementById("heroStamp"), state);
      } else if (source === "gate") {
        pulseShockwave(document.getElementById("gStamp"), state);
      }
      AudioEngine.stampThunk(state);
    });
  }

  /* ================= 4. SPECIMENS: CARD-TO-CARD PHYSICS + DOMINO FIX CASCADE ================= */
  function initSpecimensOverdrive() {
    const board = document.getElementById("board");
    const secHead = document.querySelector("#specimens .l-sec-head");
    if (!board) return;

    // Add "Sửa toàn bộ (Domino)" interactive cascade button in Section 01 header
    if (secHead && !document.getElementById("fixAllSpecsBtn")) {
      const actionWrap = document.createElement("div");
      actionWrap.className = "l-spec-actions";
      actionWrap.innerHTML = `<button type="button" id="fixAllSpecsBtn" class="l-btn vellum-btn">Sửa hàng loạt <span class="arr" aria-hidden="true">→</span></button>`;
      secHead.appendChild(actionWrap);

      const fixAllBtn = document.getElementById("fixAllSpecsBtn");
      let allFixed = false;
      fixAllBtn.addEventListener("click", () => {
        allFixed = !allFixed;
        const fixable = Array.from(board.querySelectorAll(".l-spec")).filter((c) =>
          c.querySelector(".fixbtn")
        );
        const notes = [440, 493.88, 554.37, 659.25];
        fixable.forEach((card, idx) => {
          window.setTimeout(() => {
            card.classList.toggle("fixed", allFixed);
            card.classList.remove("domino-flip");
            void card.offsetWidth;
            card.classList.add("domino-flip");
            AudioEngine.chime(notes[idx % notes.length]);
          }, idx * 120);
        });
        fixAllBtn.innerHTML = allFixed
          ? `Đặt lại lỗi gốc <span class="arr" aria-hidden="true">↻</span>`
          : `Sửa hàng loạt <span class="arr" aria-hidden="true">→</span>`;
      });
    }

    const cards = Array.from(board.querySelectorAll(".l-spec"));
    const bodies = cards.map((el) => ({ el, vx: 0, vy: 0, dragging: false }));
    let physicsRaf = 0;

    function runPhysicsStep() {
      const bRect = board.getBoundingClientRect();
      let moving = false;

      for (let i = 0; i < bodies.length; i += 1) {
        const a = bodies[i];
        if (a.dragging) continue;
        if (Math.hypot(a.vx, a.vy) < 0.2) {
          a.vx = 0;
          a.vy = 0;
          continue;
        }
        moving = true;
        let left = a.el.offsetLeft + a.vx;
        let top = a.el.offsetTop + a.vy;
        a.vx *= 0.92;
        a.vy *= 0.92;

        const minX = 12;
        const maxX = Math.max(minX + 40, bRect.width - a.el.offsetWidth - 12);
        const minY = 4;
        const maxY = Math.max(minY + 40, bRect.height - a.el.offsetHeight - 4);
        if (left < minX) {
          left = minX;
          a.vx = -a.vx * 0.65;
          AudioEngine.detent(false);
        } else if (left > maxX) {
          left = maxX;
          a.vx = -a.vx * 0.65;
          AudioEngine.detent(false);
        }
        if (top < minY) {
          top = minY;
          a.vy = -a.vy * 0.65;
          AudioEngine.detent(false);
        } else if (top > maxY) {
          top = maxY;
          a.vy = -a.vy * 0.65;
          AudioEngine.detent(false);
        }
        a.el.style.left = `${left.toFixed(1)}px`;
        a.el.style.top = `${top.toFixed(1)}px`;

        // Elastic card-to-card billiard bump!
        for (let j = 0; j < bodies.length; j += 1) {
          if (i === j || bodies[j].dragging) continue;
          const b = bodies[j];
          const ax = left + a.el.offsetWidth / 2;
          const ay = top + a.el.offsetHeight / 2;
          const bx = b.el.offsetLeft + b.el.offsetWidth / 2;
          const by = b.el.offsetTop + b.el.offsetHeight / 2;
          const dx = bx - ax;
          const dy = by - ay;
          const dist = Math.hypot(dx, dy);
          const minDist = 148;
          if (dist > 1 && dist < minDist) {
            const nx = dx / dist;
            const ny = dy / dist;
            const impact = (a.vx * nx + a.vy * ny) * 0.72;
            if (impact > 0.6) {
              b.vx += nx * impact;
              b.vy += ny * impact;
              a.vx -= nx * impact * 0.45;
              a.vy -= ny * impact * 0.45;
              AudioEngine.detent(false);
            }
          }
        }
      }

      if (moving) {
        physicsRaf = requestAnimationFrame(runPhysicsStep);
      } else {
        physicsRaf = 0;
      }
    }

    bodies.forEach((body) => {
      const card = body.el;
      let track = null;

      card.addEventListener("pointerdown", (e) => {
        if (window.matchMedia("(max-width: 900px)").matches) return;
        if (e.target.closest(".fixbtn")) return;
        body.dragging = true;
        body.vx = 0;
        body.vy = 0;
        track = { lx: e.clientX, ly: e.clientY, lt: performance.now(), vx: 0, vy: 0 };
        card.style.setProperty("--tilt-x", "0deg");
        card.style.setProperty("--tilt-y", "0deg");
      });

      card.addEventListener("pointermove", (e) => {
        if (window.matchMedia("(max-width: 900px)").matches || RM()) return;
        if (track) {
          const now = performance.now();
          const dt = Math.max(8, now - track.lt);
          track.vx = track.vx * 0.5 + (((e.clientX - track.lx) / dt) * 16) * 0.5;
          track.vy = track.vy * 0.5 + (((e.clientY - track.ly) / dt) * 16) * 0.5;
          track.lx = e.clientX;
          track.ly = e.clientY;
          track.lt = now;
          card.style.setProperty("--drag-rot", `${clamp(track.vx * 0.65, -16, 16).toFixed(2)}deg`);
          return;
        }
        const r = card.getBoundingClientRect();
        const nx = ((e.clientX - r.left) / Math.max(1, r.width) - 0.5) * 2;
        const ny = ((e.clientY - r.top) / Math.max(1, r.height) - 0.5) * 2;
        card.style.setProperty("--tilt-x", `${(-ny * 10).toFixed(2)}deg`);
        card.style.setProperty("--tilt-y", `${(nx * 10).toFixed(2)}deg`);
        card.style.setProperty("--glare-x", `${((nx + 1) * 50).toFixed(1)}%`);
        card.style.setProperty("--glare-y", `${((ny + 1) * 50).toFixed(1)}%`);
      });

      card.addEventListener("pointerleave", () => {
        card.style.setProperty("--tilt-x", "0deg");
        card.style.setProperty("--tilt-y", "0deg");
      });

      card.addEventListener("pointerup", () => {
        if (!track) return;
        body.dragging = false;
        body.vx = clamp(track.vx * 1.15, -28, 28);
        body.vy = clamp(track.vy * 1.15, -28, 28);
        track = null;
        card.style.setProperty("--drag-rot", "0deg");
        if (!RM() && Math.hypot(body.vx, body.vy) > 1.2 && !physicsRaf) {
          physicsRaf = requestAnimationFrame(runPhysicsStep);
        }
      });
    });
  }

  /* ================= 5. INVARIANTS: DATA PACKET BUS + STEEL TETHER + HASH SCRAMBLE ================= */
  function initInvariantsOverdrive() {
    const pipe = document.getElementById("pipe");
    const src = document.getElementById("srcFile");
    if (!pipe || !src) return;
    src.dataset.overdriveSpring = "1";

    // Live 60fps optical data packet bus canvas inside #pipe
    const bus = document.createElement("canvas");
    bus.className = "l-bus-canvas";
    bus.setAttribute("aria-hidden", "true");
    pipe.prepend(bus);
    const bCtx = bus.getContext("2d");

    let bw = 0;
    let bh = 0;
    let busVisible = false;
    let busRaf = 0;
    let speedMult = 1;

    const packets = Array.from({ length: 14 }, (_, i) => ({
      t: i / 14,
      lane: i % 2, // 0 -> errors.json (top), 1 -> report.csv (bottom)
      size: 3 + (i % 3),
    }));

    function resizeBus() {
      const r = pipe.getBoundingClientRect();
      bw = Math.max(1, Math.round(r.width));
      bh = Math.max(1, Math.round(r.height));
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      bus.width = Math.round(bw * dpr);
      bus.height = Math.round(bh * dpr);
      if (bCtx) bCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function drawBus() {
      if (!busVisible || !bCtx || document.body.classList.contains("mode-app")) {
        busRaf = 0;
        return;
      }
      bCtx.clearRect(0, 0, bw, bh);
      speedMult += (1 - speedMult) * 0.04;

      const xStart = src.offsetLeft + src.offsetWidth;
      const xMid = bw * 0.5;
      const yMid = bh * 0.5;
      const xEnd = bw - 144;
      const yTop = 88;
      const yBot = 230;

      // Draw branched optical fiber tracks from Auto-QC core to errors.json & report.csv
      bCtx.strokeStyle = "rgba(122, 68, 12, 0.24)";
      bCtx.lineWidth = 1.5;
      [yTop, yBot].forEach((yTarget) => {
        bCtx.beginPath();
        bCtx.moveTo(xMid, yMid);
        bCtx.bezierCurveTo(xMid + 60, yMid, xEnd - 60, yTarget, xEnd, yTarget);
        bCtx.stroke();
      });

      packets.forEach((p) => {
        if (!RM()) p.t = (p.t + 0.0055 * speedMult) % 1;
        let px;
        let py;
        let col;
        if (p.t < 0.5) {
          const k = p.t * 2;
          px = xStart + (xMid - xStart) * k;
          py = yMid;
          col = "#1D4ED8";
        } else {
          const k = (p.t - 0.5) * 2;
          const yt = p.lane === 0 ? yTop : yBot;
          const u = 1 - k;
          px =
            u * u * u * xMid +
            3 * u * u * k * (xMid + 60) +
            3 * u * k * k * (xEnd - 60) +
            k * k * k * xEnd;
          py = u * u * u * yMid + 3 * u * u * k * yMid + 3 * u * k * k * yt + k * k * k * yt;
          col = p.lane === 0 ? "#B52F15" : "#0C5E57";
        }
        bCtx.fillStyle = col;
        bCtx.beginPath();
        bCtx.arc(px, py, p.size, 0, Math.PI * 2);
        bCtx.fill();
      });

      if (!RM()) busRaf = requestAnimationFrame(drawBus);
      else busRaf = 0;
    }

    const io = new IntersectionObserver(
      (es) => {
        es.forEach((en) => {
          busVisible = en.isIntersecting;
          if (busVisible && !busRaf) {
            resizeBus();
            busRaf = requestAnimationFrame(drawBus);
          }
        });
      },
      { threshold: 0.05 }
    );
    io.observe(pipe);
    new ResizeObserver(resizeBus).observe(pipe);

    // Double-braided tension tether with live Newton readout
    const svgNS = "http://www.w3.org/2000/svg";
    const tetherSvg = document.createElementNS(svgNS, "svg");
    tetherSvg.setAttribute("class", "l-tether");
    tetherSvg.setAttribute("aria-hidden", "true");
    tetherSvg.innerHTML = `
      <path class="l-tether-line" d=""/>
      <circle class="l-tether-pin" r="5"/>
      <g class="l-tether-badge" opacity="0">
        <rect width="122" height="22" rx="2" fill="#0A1021" stroke="#FF4D2E" stroke-width="1.2"/>
        <text x="8" y="15" font-family="JetBrains Mono, monospace" font-size="11" fill="#FFB36B"></text>
      </g>`;
    pipe.appendChild(tetherSvg);

    const pathEl = tetherSvg.querySelector("path");
    const pinEl = tetherSvg.querySelector("circle");
    const badgeEl = tetherSvg.querySelector(".l-tether-badge");
    const badgeTxt = badgeEl.querySelector("text");

    let pull = null;
    let springRaf = 0;
    let ox = 0;
    let oy = 0;
    let vx = 0;
    let vy = 0;

    function updateTether(dx, dy) {
      const ax = src.offsetLeft + src.offsetWidth - 4;
      const ay = src.offsetTop + 4;
      const bx = ax + dx;
      const by = ay + dy;
      const dist = Math.hypot(dx, dy);
      pinEl.setAttribute("cx", String(ax));
      pinEl.setAttribute("cy", String(ay));
      if (dist < 1.5) {
        pathEl.setAttribute("d", "");
        tetherSvg.classList.remove("taut");
        badgeEl.setAttribute("opacity", "0");
        return;
      }
      const sag = Math.max(0, 14 - dist * 0.2);
      const mx = (ax + bx) / 2;
      const my = (ay + by) / 2 + sag;
      pathEl.setAttribute("d", `M ${ax} ${ay} Q ${mx.toFixed(1)} ${my.toFixed(1)} ${bx.toFixed(1)} ${by.toFixed(1)}`);
      tetherSvg.classList.toggle("taut", dist > 14);
      const newtons = Math.min(199, Math.round(dist * 2.4));
      badgeTxt.textContent = `LOCK ${newtons}N · RO`;
      badgeEl.setAttribute("transform", `translate(${(mx - 40).toFixed(1)}, ${(my - 28).toFixed(1)})`);
      badgeEl.setAttribute("opacity", dist > 10 ? "1" : "0");
    }

    src.addEventListener("pointerdown", (e) => {
      if (springRaf) {
        cancelAnimationFrame(springRaf);
        springRaf = 0;
      }
      pull = { x: e.clientX, y: e.clientY };
    });

    src.addEventListener("pointermove", (e) => {
      if (!pull) return;
      ox = clamp((e.clientX - pull.x) * 0.28, -72, 118);
      oy = clamp((e.clientY - pull.y) * 0.28, -56, 56);
      src.style.transform = `translate(${ox.toFixed(1)}px, ${oy.toFixed(1)}px) rotate(${(ox * 0.09).toFixed(2)}deg)`;
      updateTether(ox, oy);
    });

    src.addEventListener("pointerup", () => {
      if (!pull) return;
      pull = null;
      AudioEngine.lockClunk();
      if (RM()) {
        ox = 0;
        oy = 0;
        src.style.transform = "";
        updateTether(0, 0);
        return;
      }
      vx = 0;
      vy = 0;
      const tick = () => {
        vx = (vx - ox * 0.28) * 0.72;
        vy = (vy - oy * 0.28) * 0.72;
        ox += vx;
        oy += vy;
        src.style.transform = `translate(${ox.toFixed(1)}px, ${oy.toFixed(1)}px) rotate(${(ox * 0.09).toFixed(2)}deg)`;
        updateTether(ox, oy);
        if (Math.hypot(ox, oy) > 0.35 || Math.hypot(vx, vy) > 0.35) {
          springRaf = requestAnimationFrame(tick);
        } else {
          ox = 0;
          oy = 0;
          src.style.transform = "";
          updateTether(0, 0);
          springRaf = 0;
        }
      };
      springRaf = requestAnimationFrame(tick);
    });

    // Live cryptographic hash scramble animation when clicking Chạy lại ↻
    window.addEventListener("landing:receipt-run", () => {
      speedMult = 5.5;
      AudioEngine.thermalPrint();
      if (RM()) return;
      const lastRow = document.querySelector("#runs > div:last-child");
      const hashSpan = lastRow?.children[2];
      if (!hashSpan) return;
      const finalHash = "9f4c82a1e04b · REWORK";
      const hex = "0123456789abcdef";
      let frame = 0;
      const scramble = () => {
        frame += 1;
        if (frame >= 14) {
          hashSpan.textContent = finalHash;
          return;
        }
        const locked = Math.floor((frame / 14) * 12);
        let s = finalHash.slice(0, locked);
        for (let i = locked; i < 12; i += 1) s += hex[Math.floor(Math.random() * 16)];
        hashSpan.textContent = `${s} · REWORK`;
        requestAnimationFrame(scramble);
      };
      requestAnimationFrame(scramble);
    });
  }

  /* ================= 6. PROFILES: SEMANTIC CLASS ISOLATION + CAD BEZIER CURVATURE COMB ================= */
  function initProfilesOverdrive() {
    const ps = document.getElementById("profSvg");
    const swatches = document.getElementById("swatches");
    if (!ps) return;

    // 6A. Profile B: Hovering any of the 19 RGB swatches live-isolates that class inside #profSvg!
    if (swatches) {
      const highlightColor = (hex) => {
        const shapes = Array.from(ps.querySelectorAll("rect, circle, path"));
        const target = hex ? hex.toLowerCase() : "";
        shapes.forEach((el) => {
          if (el.closest("g")) return; // keep HUD overlay untouched
          const fill = (el.getAttribute("fill") || "").toLowerCase();
          if (!target) {
            el.style.opacity = "";
            el.style.filter = "";
          } else if (fill === target) {
            el.style.opacity = "1";
            el.style.filter = "drop-shadow(0 0 10px rgba(255,255,255,0.85))";
          } else {
            el.style.opacity = "0.14";
            el.style.filter = "";
          }
        });
      };

      swatches.addEventListener("pointerover", (e) => {
        const btn = e.target.closest("button");
        if (!btn) return;
        const bg = btn.style.backgroundColor || btn.style.background;
        // Convert computed rgb(r,g,b) back to #rrggbb to match SVG fills
        const m = bg.match(/\d+/g);
        const hex = m
          ? "#" +
            m
              .slice(0, 3)
              .map((n) => Number(n).toString(16).padStart(2, "0"))
              .join("")
          : bg;
        highlightColor(hex);
      });
      swatches.addEventListener("pointerleave", () => highlightColor(null));
    }

    // 6B. Profile C: Inject real-time CAD Curvature Comb normals along the draggable Bezier spline!
    function drawCurvatureComb() {
      const bzG = ps.querySelector("#bzG");
      if (!bzG) return;
      const pathEl = bzG.querySelector("path");
      if (!pathEl) return;
      const d = pathEl.getAttribute("d") || "";
      const nums = d.match(/-?\d+(\.\d+)?/g)?.map(Number);
      if (!nums || nums.length < 8) return;
      const [x0, y0, x1, y1, x2, y2, x3, y3] = nums;

      const combG = document.createElementNS("http://www.w3.org/2000/svg", "g");
      combG.setAttribute("class", "l-cad-comb");
      let combHtml = "";
      let totalLen = 0;
      let prev = null;
      let maxK = 0;
      const envPts = [];
      const steps = 28;

      for (let i = 0; i <= steps; i += 1) {
        const t = i / steps;
        const u = 1 - t;
        const px = u * u * u * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t * t * t * x3;
        const py = u * u * u * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t * t * t * y3;
        if (prev) totalLen += Math.hypot(px - prev[0], py - prev[1]);
        prev = [px, py];

        // First & second derivatives for real signed curvature kappa(t)
        const dx = 3 * u * u * (x1 - x0) + 6 * u * t * (x2 - x1) + 3 * t * t * (x3 - x2);
        const dy = 3 * u * u * (y1 - y0) + 6 * u * t * (y2 - y1) + 3 * t * t * (y3 - y2);
        const ddx = 6 * u * (x2 - 2 * x1 + x0) + 6 * t * (x3 - 2 * x2 + x1);
        const ddy = 6 * u * (y2 - 2 * y1 + y0) + 6 * t * (y3 - 2 * y2 + y1);
        const spd = Math.hypot(dx, dy) || 1;
        const kappa = (dx * ddy - dy * ddx) / Math.pow(spd, 3);
        maxK = Math.max(maxK, Math.abs(kappa));

        const nx = -dy / spd;
        const ny = dx / spd;
        const spike = clamp(kappa * 15000, -110, 110);
        const ex = px + nx * spike;
        const ey = py + ny * spike;
        envPts.push(`${ex.toFixed(1)},${ey.toFixed(1)}`);
        combHtml += `<line x1="${px.toFixed(1)}" y1="${py.toFixed(1)}" x2="${ex.toFixed(1)}" y2="${ey.toFixed(1)}" stroke="#38BDF8" stroke-width="1.6" opacity="0.72"/>`;
      }
      combHtml += `<polyline points="${envPts.join(" ")}" fill="none" stroke="#38BDF8" stroke-width="2" opacity="0.88"/>`;
      combG.innerHTML = combHtml;
      bzG.prepend(combG);

      const bzNote = document.getElementById("bzNote");
      if (bzNote) {
        bzNote.textContent = `tessellated · 15 điểm · L=${Math.round(totalLen)}px · κ=${(maxK * 1000).toFixed(2)}`;
      }
    }

    const mo = new MutationObserver(() => {
      if (ps.querySelector("#bzG") && !ps.querySelector(".l-cad-comb")) {
        drawCurvatureComb();
      }
    });
    mo.observe(ps, { childList: true });
    drawCurvatureComb();
  }

  /* ================= 7. GATE DETENTS + IRIS LOCK-ON PORTAL + AUDIO ================= */
  function initGateAndPortal(heroAstro, gateAstro) {
    const soundBtn = document.getElementById("lSoundBtn");
    if (soundBtn) {
      soundBtn.addEventListener("click", () => {
        const on = AudioEngine.toggle();
        soundBtn.setAttribute("aria-pressed", String(on));
        const label = soundBtn.querySelector(".l-snd-lbl");
        if (label) label.textContent = on ? "SFX ON" : "SFX";
      });
    }

    const wRange = document.getElementById("wRange");
    const thrMarker = document.querySelector(".l-rng .thr");
    if (wRange && wRange.parentElement) {
      let lastVal = Number(wRange.value);
      wRange.parentElement.addEventListener(
        "input",
        (ev) => {
          if (ev.target !== wRange) return;
          let val = Number(wRange.value);
          if (Math.abs(val - 10) <= 1 && Math.abs(lastVal - 10) > 1) {
            val = 10;
            wRange.value = "10";
            if (thrMarker) {
              thrMarker.classList.remove("snap");
              void thrMarker.offsetWidth;
              thrMarker.classList.add("snap");
            }
            AudioEngine.detent(true);
          } else if (Math.abs(val - lastVal) >= 3) {
            AudioEngine.detent(false);
          }
          lastVal = val;
        },
        true
      );
    }

    window.addEventListener("landing:ui-tick", () => AudioEngine.detent(false));
    window.addEventListener("landing:verdict", (e) => {
      const { source, state } = e.detail || {};
      if (!state) return;
      if (source === "hero" && heroAstro) heroAstro.setStateColor(state, true);
      if (source === "gate" && gateAstro) gateAstro.setStateColor(state, true);
    });

    // Cinematic Observatory Iris-Reticle Portal when clicking Mở bàn soi -> on /landing
    if (window.location.pathname === "/landing" && !RM()) {
      const portal = document.createElement("div");
      portal.className = "l-portal";
      portal.setAttribute("aria-hidden", "true");
      portal.innerHTML = `<div class="l-portal-ring"></div><div class="l-portal-hud">LOCKING OBSERVATORY BENCH · T022</div>`;
      document.body.appendChild(portal);

      document.querySelectorAll('a[data-enter-app]').forEach((link) => {
        link.addEventListener("click", (e) => {
          e.preventDefault();
          AudioEngine.portalWhoosh();
          portal.classList.add("go");
          window.setTimeout(() => {
            window.location.href = link.href;
          }, 380);
        });
      });
    }
  }

  /* ================= BOOT ================= */
  let booted = false;
  function bootOverdrive() {
    if (booted) return;
    if (!document.getElementById("landing-shell")) return;
    booted = true;

    const heroAstro = createAstroLayer(document.getElementById("top"), {
      centerBiasX: 0.66,
      centerBiasY: 0.48,
    });
    const gateAstro = createAstroLayer(document.getElementById("gate"), {
      centerBiasX: 0.72,
      centerBiasY: 0.5,
    });

    initOpticalLoupe();
    initSpecimensOverdrive();
    initInvariantsOverdrive();
    initProfilesOverdrive();
    initGateAndPortal(heroAstro, gateAstro);
  }

  window.addEventListener("landing:ready", bootOverdrive);
  if (document.body?.classList.contains("mode-landing")) {
    if (document.readyState === "loading") {
      window.addEventListener("DOMContentLoaded", () => {
        window.setTimeout(bootOverdrive, 40);
      });
    } else {
      window.setTimeout(bootOverdrive, 40);
    }
  }
})();
