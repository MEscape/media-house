/* Shared helpers of every skin. Deterministic: the only randomness is the seeded generator. */
const K = (() => {
  const NS = "http://www.w3.org/2000/svg";
  const stage = document.getElementById("stage");

  function rng(seed) {                                   // mulberry32
    let a = seed >>> 0;
    return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  }
  function div(css, parent) {
    const d = document.createElement("div"); d.className = "abs";
    Object.assign(d.style, css); (parent || stage).appendChild(d); return d;
  }
  function svg(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    parent.appendChild(e); return e;
  }
  function svgBox(w, h, parent, css) {                   // an absolutely placed svg of w x h
    const d = div(Object.assign({ width: w + "px", height: h + "px" }, css || {}), parent);
    return { box: d, svg: svg("svg", { width: w, height: h, viewBox: `0 0 ${w} ${h}` }, d) };
  }
  const font = (role) => `'${P.fontFamily[P.fonts[role]] || "sans-serif"}'`;

  /* Design box scaled into the planner's zone: the skin draws in dw x dh design pixels.
     align: "left" | "center" | "right" (inside the zone), vertical centred. */
  function fit(dw, dh, align) {
    /* a portrait part that is no full-screen card sits above the speaker's head, never over the face or the captions */
    const z = (P.h > P.w && !P.full) ? { left: P.w * 0.04, top: P.h * 0.04, width: P.w * 0.92, height: P.h * 0.16 } : P.zone;
    const s = Math.min(z.width / dw, z.height / dh);
    const w = dw * s, h = dh * s;
    const x = align === "right" ? z.left + z.width - w : align === "center" ? z.left + (z.width - w) / 2 : z.left;
    const y = z.top + (z.height - h) / 2;
    const g = div({ left: x + "px", top: y + "px", width: dw + "px", height: dh + "px",
      transformOrigin: "0 0", transform: `scale(${s})` });
    return { g, s, x, y, w, h };
  }

  /* comic burst path (alternating spikes) */
  function burstPath(r0, r1, n, jitter, rnd) {
    let d = "";
    for (let i = 0; i < n * 2; i++) {
      const a = (i / (n * 2)) * Math.PI * 2;
      const rr = (i % 2 ? r0 : r1) * (1 + (rnd() - 0.5) * jitter);
      d += (i ? "L" : "M") + (Math.cos(a) * rr).toFixed(1) + " " + (Math.sin(a) * rr).toFixed(1);
    }
    return d + "Z";
  }
  /* hand-drawn rounded rect path with slight wobble */
  function wobbleRect(w, h, r, amp, rnd) {
    const j = () => (rnd() - 0.5) * amp;
    return `M${r + j()} ${j()}L${w - r + j()} ${j()}Q${w + j()} ${j()} ${w + j()} ${r + j()}L${w + j()} ${h - r + j()}` +
      `Q${w + j()} ${h + j()} ${w - r + j()} ${h + j()}L${r + j()} ${h + j()}Q${j()} ${h + j()} ${j()} ${h - r + j()}` +
      `L${j()} ${r + j()}Q${j()} ${j()} ${r + j()} ${j()}Z`;
  }

  /* three-variant "boiling" of paths, switched at 8 fps; keeps the shape, moves the edge */
  function boil(tl, items, t0, t1, step) {
    let i = 0;
    for (let t = t0; t < t1; t += step, i++) {
      for (const it of items) tl.set(it.el, { attr: { d: it.variants[i % it.variants.length] } }, t);
    }
  }
  /* breathing: yoyo sine on any props, endless within [t0, t1] */
  function alive(tl, target, props, t0, t1, period) {
    const n = Math.max(1, Math.round((t1 - t0) / period));
    tl.to(target, Object.assign({ duration: (t1 - t0) / n, yoyo: true, repeat: n - 1, ease: "sine.inOut" }, props), t0);
  }
  /* decaying screen shake on a target */
  function shake(tl, target, t, amp, count, step) {
    for (let i = 0; i < count; i++) {
      const k = 1 - i / count, s = i % 2 ? 1 : -1;
      tl.to(target, { x: s * amp * k, y: -s * amp * 0.6 * k, duration: step, ease: "none" }, t + i * step);
    }
    tl.to(target, { x: 0, y: 0, duration: step, ease: "none" }, t + count * step);
  }
  /* sparks / embers: ballistic particles, seeded; graphic-layer accents only */
  function sparks(tl, parent, cx, cy, t0, n, rnd, colors, opts) {
    const o0 = Object.assign({ v: 380, vr: 600, life: 0.7, lr: 0.9, g: 900, a0: -0.05, a1: -0.95, size: 6, sr: 10 }, opts || {});
    for (let i = 0; i < n; i++) {
      const sz = o0.size + rnd() * o0.sr;
      const el = div({ left: (cx - sz / 2) + "px", top: (cy - sz / 2) + "px", width: sz + "px", height: sz + "px", borderRadius: "50%",
        background: colors[i % colors.length], boxShadow: "0 0 14px 3px rgba(255,160,40,.75)", opacity: 0 }, parent);
      const a = Math.PI * (o0.a0 + rnd() * (o0.a1 - o0.a0)), v = o0.v + rnd() * o0.vr, life = o0.life + rnd() * o0.lr;
      const st = { t: 0 };
      tl.set(el, { opacity: 1 }, t0);
      tl.fromTo(st, { t: 0 }, { t: life, duration: life, ease: "none", immediateRender: false, onUpdate: () => {
        const x = Math.cos(a) * v * st.t, y = Math.sin(a) * v * st.t + 0.5 * o0.g * st.t * st.t;
        gsap.set(el, { x: x, y: y, opacity: Math.max(0, 1 - st.t / life), scale: 1 - 0.6 * st.t / life });
      } }, t0);
    }
  }
  /* halftone dot field (radial mask), brand texture */
  function halftone(parent, cx, cy, size, color, dot) {
    return div({ left: (cx - size / 2) + "px", top: (cy - size / 2) + "px", width: size + "px", height: size + "px", borderRadius: "50%",
      background: `radial-gradient(circle, ${color} 0 28%, transparent 30%) 0 0 / ${dot || 34}px ${dot || 34}px`,
      WebkitMaskImage: "radial-gradient(circle, #000 0 40%, transparent 70%)", maskImage: "radial-gradient(circle, #000 0 40%, transparent 70%)", opacity: 0 }, parent);
  }
  /* clamp the exit start so every skin leaves before its last frame */
  function timing(minExit) {
    const d = P.duration, ex = Math.min(Math.max(minExit || 0.4, 0.25), d * 0.3);
    const imp = Math.min(Math.max(P.impact, 0.12), d * 0.45);
    return { d, ex, exitAt: d - ex, imp };
  }
  /* "text with a black outline", built as HTML spans (letters can be staggered) */
  function letters(parent, text, css, rnd) {
    const wrap = div({ display: "flex", justifyContent: "center", alignItems: "center", whiteSpace: "pre" }, parent);
    const out = [];
    for (const ch of text) {
      const s = document.createElement("span");
      Object.assign(s.style, Object.assign({ display: "inline-block", whiteSpace: "pre" }, css));
      s.textContent = ch; wrap.appendChild(s); out.push(s);
    }
    return { wrap, out };
  }
  /* number text -> {pre, num, dec, suf}: "1.208 g" -> 1208, "89,99 €" -> 89.99, "04:30" -> not a number */
  function parseNumber(text) {
    const t = String(text).trim();
    if (/\d{1,2}:\d{2}/.test(t) || /^\d{1,2}\.\d{1,2}\.(\d{2,4})?(\s|$|\u2013|-)/.test(t)) return null;   // times and dates are not counted
    const m = /^(\D*?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?\s*(.*)$/.exec(t);
    if (!m) return null;
    const whole = m[2].replace(/\./g, "");
    return { pre: m[1], num: parseFloat(whole + (m[3] ? "." + m[3] : "")), dec: m[3] ? m[3].length : 0, suf: m[4], grouped: /\./.test(m[2]) };
  }
  function fmtNumber(v, n) {
    const f = Math.abs(v).toFixed(n.dec).split(".");
    const whole = n.grouped ? f[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".") : f[0];
    return n.pre + (n.dec ? whole + "," + f[1] : whole) + (n.suf ? " " + n.suf : "");
  }
  /* rolling counter: el text goes 0 -> value at [t, t+dur]; non numbers are simply shown */
  function count(tl, el, text, t, dur, ease) {
    const n = parseNumber(text);
    if (!n) { el.textContent = text; return; }
    const o = { v: 0 };
    el.textContent = fmtNumber(0, n);
    tl.fromTo(o, { v: 0 }, { v: n.num, duration: dur, ease: ease || "power3.out", immediateRender: false,
      onUpdate: () => { el.textContent = fmtNumber(o.v, n); } }, t);
  }
  /* sticker plate: white sticker edge, black outline, hand-wobbled fill, hard shadow */
  function plate(parent, w, h, fill, rnd, o) {
    o = Object.assign({ r: 18, wob: 5, edge: 12, line: 8, shadow: 14 }, o || {});
    const pad = o.edge + 4, sv = svgBox(w + pad * 2, h + pad * 2, parent, { left: (-pad) + "px", top: (-pad) + "px" });
    const g = svg("g", { transform: `translate(${pad} ${pad})` }, sv.svg);
    const vs = [0, 1, 2].map(() => wobbleRect(w, h, o.r, o.wob, rnd));
    const sh = svg("path", { d: vs[0], fill: "#000", "fill-opacity": 0.45, transform: `translate(${o.shadow * 0.6} ${o.shadow})` }, g);
    const wh = svg("path", { d: vs[0], fill: "#fff", stroke: "#fff", "stroke-width": o.edge * 2, "stroke-linejoin": "round" }, g);
    const bk = svg("path", { d: vs[0], fill: "#0b0b0d", stroke: "#0b0b0d", "stroke-width": o.line * 2, "stroke-linejoin": "round" }, g);
    const fl = svg("path", { d: vs[0], fill: fill }, g);
    return { box: sv.box, all: [sh, wh, bk, fl], variants: vs, fill: fl };
  }
  /* marker stroke under/over a word: draws left to right (scaleX), slightly wavy */
  function marker(parent, x, y, w, h, color, rnd) {
    const m = div({ left: x + "px", top: y + "px", width: w + "px", height: h + "px", transformOrigin: "0 50%", opacity: 0.95 }, parent);
    const sv = svg("svg", { width: w, height: h, viewBox: `0 0 ${w} ${h}` }, m);
    const j = () => (rnd() - 0.5) * h * 0.35;
    svg("path", { d: `M2 ${h / 2 + j()} Q${w * 0.25} ${h * 0.2 + j()} ${w * 0.5} ${h / 2 + j()} T${w - 2} ${h / 2 + j()}`, fill: "none", stroke: color,
      "stroke-width": h * 0.7, "stroke-linecap": "round" }, sv);
    return m;
  }
  /* a full-screen card's own ground: dark vignette, grid, drifting embers (graphic-layer accents);
     fades in before the impact, out with the exit. Covers the whole canvas. */
  function ground(tl, S, T, o) {
    /* o.fire: the fireworks footage plays under the card: only a soft vignette that darkens the
       edges and keeps the middle readable, no grid, fewer embers */
    o = o || {};
    const C = P.colors, W = P.w, H = P.h, portrait = H > W, em = rng(P.seed + 99), fire = !!o.fire;
    const g = div({ left: "0px", top: "0px", width: W + "px", height: H + "px", opacity: 0,
      background: fire ? "radial-gradient(ellipse at 50% 50%, rgba(8,8,10,.25) 0, rgba(8,8,10,.55) 60%, rgba(8,8,10,.9) 100%)"
        : `radial-gradient(ellipse at ${portrait ? "50% 36%" : "50% 50%"}, #2b2b33 0, #121216 55%, #08080a 100%)` });
    if (!fire) div({ left: "0px", top: "0px", width: W + "px", height: H + "px", opacity: 0.16,
      backgroundImage: "linear-gradient(#ffffff 1px, transparent 1px), linear-gradient(90deg, #ffffff 1px, transparent 1px)", backgroundSize: "64px 64px" }, g);
    tl.fromTo(g, { opacity: 0 }, { opacity: fire ? 1 : (portrait ? 1 : 0.94), duration: 0.25, ease: "power2.out", immediateRender: false }, Math.max(0, S - 0.3));
    tl.to(g, { opacity: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
    for (let i = 0; i < (fire ? 6 : 16); i++) {
      const sz = 5 + em() * 9, x = em() * W, y0 = H * (0.7 + em() * 0.4), dur = 2.6 + em() * 2;
      const e = div({ left: x + "px", top: y0 + "px", width: sz + "px", height: sz + "px", borderRadius: "50%", background: i % 3 ? C.fire : C.yellow, opacity: 0, boxShadow: "0 0 12px 3px rgba(255,140,30,.7)" }, g);
      tl.fromTo(e, { y: 0, x: 0, opacity: 0 }, { y: -(H * 0.75), x: (em() - 0.5) * 120, opacity: 0.9, duration: dur, ease: "none", immediateRender: false, repeat: 1, repeatDelay: 0 }, S * 0.5 + em() * 1.2);
    }
    return g;
  }
  return { rng, ground, plate, marker, count, parseNumber, div, svg, svgBox, font, fit, burstPath, wobbleRect, boil, alive, shake, sparks, halftone, timing, letters, stage };
})();
