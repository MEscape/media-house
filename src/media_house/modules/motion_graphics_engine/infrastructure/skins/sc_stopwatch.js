/* sc_stopwatch: a duration that runs up on a dial. Spec:
   {seconds, label, compare?: {label, seconds}, title?, beats?}
   A stopwatch dial (minute/second ticks, scale = a round span >= the longest time), the accent
   arc sweeps to `seconds` while the m:ss digits in the centre run up; `compare` races on a thinner
   inner ring and both are named in a legend.  The run lands on beats[0] (else at least 1.3 s after
   the entrance, never before the impact). */
SKINS.sc_stopwatch = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const secs = (v) => { if (typeof v === "number") return Math.max(0, v); const p = has(v) ? UI.parse(v) : null; return p ? Math.max(0, p.num) : 0; };
  const s1 = secs(S.seconds);
  const cmp = S.compare && has(S.compare.seconds) ? { label: String(S.compare.label || ""), s: secs(S.compare.seconds) } : null;
  const clock = (v) => {
    const x = Math.round(v), h = Math.floor(x / 3600), m = Math.floor((x % 3600) / 60), s = x % 60;
    return (h ? h + ":" + String(m).padStart(2, "0") : String(m)) + ":" + String(s).padStart(2, "0");
  };
  const longest = Math.max(s1, cmp ? cmp.s : 0, 1);
  const spans = [10, 15, 20, 30, 60, 120, 180, 240, 300, 600, 900, 1200, 1800, 3600, 7200, 10800, 21600, 43200, 86400];
  let full = spans.find((x) => x >= longest) || Math.ceil(longest / 86400) * 86400;
  const major = full <= 60 ? full / 4 : full <= 300 ? 60 : full <= 3600 ? full / 6 : 3600 * Math.max(1, Math.round(full / 3600 / 6));

  const W = 560, pad = 32, inner = W - pad * 2;
  const head = has(S.title) || has(S.label) ? 64 : 24;
  const R0 = 168, cx = W / 2, cy = head + 8 + R0;
  const legend = cmp ? 2 : 0;
  const H = cy + R0 + 24 + legend * 48 + (legend ? 8 : 0) + 8;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let titleEl = null;
  if (head > 24) {
    const tt = String(has(S.title) ? S.title : S.label).toUpperCase(), ts = UI.fitSize(tt, inner, 20, 14, UI.F.bold, 0.14);
    titleEl = UI.label(card, tt, pad, 32, { size: ts, color: T.ink2, w: inner });
    Object.assign(titleEl.style, { overflow: "hidden", textOverflow: "ellipsis" });
  }

  /* dial */
  const sv = K.svgBox(W, H, card, { left: "0px", top: "0px" });
  const dial = K.svg("g", {}, sv.svg);
  const face = K.svg("circle", { cx, cy, r: R0, fill: "rgba(255,255,255,.03)", stroke: T.line2, "stroke-width": 1 }, dial);
  const tickG = K.svg("g", {}, dial);
  const minorN = 60;
  for (let k = 0; k < minorN; k++) {
    const a = (k / minorN) * Math.PI * 2 - Math.PI / 2, isMaj = Math.abs(((k / minorN) * full) / major - Math.round(((k / minorN) * full) / major)) < 1e-6;
    const r1 = R0 - 10, r2 = R0 - (isMaj ? 24 : 16);
    K.svg("line", { x1: cx + Math.cos(a) * r1, y1: cy + Math.sin(a) * r1, x2: cx + Math.cos(a) * r2, y2: cy + Math.sin(a) * r2,
      stroke: isMaj ? "rgba(255,255,255,.55)" : "rgba(255,255,255,.2)", "stroke-width": isMaj ? 2 : 1.25, "stroke-linecap": "round" }, tickG);
  }
  const labG = K.svg("g", {}, dial);
  for (let v = major; v < full - 1e-6; v += major) {
    const a = (v / full) * Math.PI * 2 - Math.PI / 2, rr = R0 - 38;
    const tx = K.svg("text", { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr + 5, "text-anchor": "middle", fill: "rgba(255,255,255,.45)",
      "font-size": 14, "font-family": UI.F.regular.replace(/'/g, "") }, labG);
    tx.textContent = v % 3600 === 0 ? v / 3600 + " h" : v % 60 === 0 ? v / 60 + " min" : v < 60 ? UI.fmt(v, Number.isInteger(v) ? 0 : 1) + " s" : clock(v);
  }
  /* rings */
  const rA = R0 + 0.5 - 66, rB = rA - 15;
  const circ = (r) => 2 * Math.PI * r;
  const ring = (r, w, color) => K.svg("circle", { cx, cy, r, fill: "none", stroke: color, "stroke-width": w, "stroke-linecap": "round",
    "stroke-dasharray": circ(r), "stroke-dashoffset": circ(r), transform: `rotate(-90 ${cx} ${cy})` }, dial);
  K.svg("circle", { cx, cy, r: rA, fill: "none", stroke: "rgba(255,255,255,.08)", "stroke-width": 10 }, dial);
  const arcA = ring(rA, 10, T.accent);
  let arcB = null;
  if (cmp) { K.svg("circle", { cx, cy, r: rB, fill: "none", stroke: "rgba(255,255,255,.06)", "stroke-width": 5 }, dial); arcB = ring(rB, 5, "rgba(255,255,255,.62)"); }
  const headDot = K.svg("circle", { cx, cy: cy - rA, r: 9, fill: T.accent, stroke: "#111", "stroke-width": 0, transform: `rotate(0 ${cx} ${cy})` }, dial);
  /* centre: digits */
  const dSize = UI.fitSize(clock(longest) + "0", rB * 1.5, 64, 32, UI.F.bold);
  const digits = UI.text(card, clock(0), { left: (cx - 150) + "px", width: "300px", textAlign: "center", top: (cy - dSize * 0.62) + "px", fontSize: dSize + "px",
    fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
  const unitTxt = longest >= 3600 ? "STD : MIN : SEK" : "MIN : SEK";
  const unitEl = UI.text(card, unitTxt, { left: (cx - 100) + "px", width: "200px", textAlign: "center", top: (cy + dSize * 0.56) + "px", fontSize: "13px", letterSpacing: "0.16em", color: T.ink3 });

  /* legend */
  const leg = [];
  if (cmp) {
    const items = [{ label: String(S.label || ""), s: s1, color: T.accent, main: true }, { label: cmp.label, s: cmp.s, color: "rgba(255,255,255,.62)", main: false }];
    items.forEach((it, i) => {
      const g = UI.el({ left: "0px", top: (cy + R0 + 24 + i * 48) + "px", width: W + "px", height: "40px" }, card);
      UI.el({ left: pad + "px", top: "17px", width: "20px", height: it.main ? "6px" : "4px", borderRadius: "3px", background: it.color }, g);
      const vTxt = clock(it.s), vW = UI.measure(vTxt, 22, UI.F.bold);
      const val = UI.text(g, clock(0), { left: (W - pad - vW - 2) + "px", width: (vW + 2) + "px", textAlign: "right", top: "6px", fontSize: "22px", color: it.main ? T.accent : T.ink2, fontVariantNumeric: "tabular-nums" });
      const lW = inner - 36 - vW - 16, ls = UI.fitSize(it.label, lW, 22, 15, it.main ? UI.F.bold : UI.F.regular);
      UI.text(g, it.label, { left: (pad + 36) + "px", top: (20 - ls * 0.62) + "px", fontSize: ls + "px", fontFamily: it.main ? UI.F.bold : UI.F.regular, color: it.main ? T.ink : T.ink2,
        width: lW + "px", overflow: "hidden", textOverflow: "ellipsis" });
      leg.push({ g, val, s: it.s });
    });
  }

  /* choreography: the dial builds, then both hands run and land */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (titleEl) UI.enter(tl, titleEl, t.inAt + 0.1, "mask", { d: 0.5 });
  UI.enter(tl, face, t.inAt + 0.05, "scale", { d: 0.7, from: 0.92 });
  tl.set(face, { transformOrigin: "50% 50%" }, 0);
  UI.enter(tl, tickG, t.inAt + 0.12, "rise", { d: 0.6, dy: 0 });
  UI.enter(tl, labG, t.inAt + 0.2, "rise", { d: 0.6, dy: 0 });
  UI.enter(tl, digits, t.inAt + 0.15, "rise", { d: 0.5, dy: 8 });
  UI.enter(tl, unitEl, t.inAt + 0.22, "rise", { d: 0.5, dy: 6 });
  leg.forEach((l, i) => UI.enter(tl, l.g, t.inAt + 0.25 + i * 0.08, "rise", { d: 0.5, dy: 8 }));
  const run0 = t.inAt + 0.35;
  const land = Math.max(UI.beats(1, Math.max(t.imp, run0 + 1.3), t.exitAt - 0.6)[0], run0 + 0.5);
  /* one clock drives everything: each ring and readout stops at its own time (an honest race) */
  const runD = land - run0;
  UI.enter(tl, headDot, run0, "rise", { d: 0.25, dy: 0 });
  const st = { v: 0 };
  const paint = (v) => {
    const a = Math.min(v, s1) / full;
    arcA.setAttribute("stroke-dashoffset", circ(rA) * (1 - Math.min(1, a)));
    headDot.setAttribute("transform", `rotate(${360 * Math.min(1, a)} ${cx} ${cy})`);
    if (arcB) arcB.setAttribute("stroke-dashoffset", circ(rB) * (1 - Math.min(1, Math.min(v, cmp.s) / full)));
    digits.textContent = clock(Math.min(v, s1));
    leg.forEach((l) => { l.val.textContent = clock(Math.min(v, l.s)); });
  };
  tl.fromTo(st, { v: 0 }, { v: longest, duration: runD, ease: "power2.inOut", immediateRender: false, onUpdate: () => paint(st.v) }, run0);
  UI.drift(tl, G, land + 0.2, t.exitAt);
  UI.leave(tl, card);
};
