/* product_showcase: rank slam + product pop-out + name + price stamp + spec instruments.
   Layers (back to front): halftone field, giant outlined numeral, speed lines, comic burst
   (boiling outline), product cut-out (parallax float), PLATZ label (squash & stretch), name
   letters (irregular stagger), spec rows (rolling numbers, ink underline), price stamp, sparks. */
SKINS.product_showcase = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.5), S = T.imp;
  const hasSpecs = c.specs.length > 0, rank = c.rank, name = (c.headline || "").toUpperCase();
  const label = c.eyebrow || (rank ? c.rank_label + " " + rank : "");
  // two layouts: landscape 1920x1080, portrait (a Short) 1080x1920
  const L = P.portrait
    ? { W: 1080, H: 1920, cx: 540, cy: 640, sx: 90, st: 1110, sg: 180, sw: 900, nx: 150, ny: 40, nw: 780, nh: 860, nf: 900, ps: 0.9 }
    : { W: 1920, H: 1080, cx: P.full ? (hasSpecs ? 600 : 740) : (hasSpecs ? 560 : 760), cy: P.full ? 540 : 560, sx: 1060, st: 330, sg: 150, sw: 760, nx: hasSpecs ? 1400 : 1180, ny: hasSpecs ? 20 : 90, nw: hasSpecs ? 460 : 760, nh: hasSpecs ? 520 : 880, nf: hasSpecs ? 560 : 940, ps: 1 };
  const fit = K.fit(L.W, L.H, "left"), G = fit.g, cx = L.cx, cy = L.cy;

  // 0 ground (full-screen cards only): dark vignette + grid + drifting embers, the card's own frame
  let ground = null;
  if (P.full) {
    ground = K.div({ left: "0px", top: "0px", width: L.W + "px", height: L.H + "px", opacity: 0,
      background: `radial-gradient(ellipse at ${P.portrait ? "50% 36%" : "36% 50%"}, #2b2b33 0, #121216 55%, #08080a 100%)` }, G);
    K.div({ left: "0px", top: "0px", width: L.W + "px", height: L.H + "px", opacity: 0.16,
      backgroundImage: "linear-gradient(#ffffff 1px, transparent 1px), linear-gradient(90deg, #ffffff 1px, transparent 1px)", backgroundSize: "64px 64px" }, ground);
    tl.fromTo(ground, { opacity: 0 }, { opacity: P.portrait ? 1 : 0.94, duration: 0.25, ease: "power2.out", immediateRender: false }, Math.max(0, S - 0.3));
    tl.to(ground, { opacity: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
    const em = K.rng(P.seed + 99);
    for (let i = 0; i < 16; i++) {
      const sz = 5 + em() * 9, x = em() * L.W, y0 = L.H * (0.7 + em() * 0.4), dur = 2.6 + em() * 2;
      const e = K.div({ left: x + "px", top: y0 + "px", width: sz + "px", height: sz + "px", borderRadius: "50%", background: i % 3 ? C.fire : C.yellow, opacity: 0, boxShadow: "0 0 12px 3px rgba(255,140,30,.7)" }, ground);
      tl.fromTo(e, { y: 0, x: 0, opacity: 0 }, { y: -(L.H * 0.75), x: (em() - 0.5) * 120, opacity: 0.9, duration: dur, ease: "none", immediateRender: false, repeat: 1, repeatDelay: 0 }, S * 0.5 + em() * 1.2);
    }
  }
  // 1 halftone field
  const half = K.halftone(G, cx, cy, 1400, C.red, 34);
  // 2 giant outlined numeral behind everything
  let numWrap = null;
  if (rank) {
    numWrap = K.div({ left: L.nx + "px", top: L.ny + "px", width: L.nw + "px", height: L.nh + "px" }, G);
    const sv = K.svg("svg", { width: L.nw, height: L.nh, viewBox: `0 0 ${L.nw} ${L.nh}` }, numWrap);
    for (const [fill, op, stroke] of [["none", 1, C.white], [C.black, 0.35, "none"]])
      K.svg("text", { x: L.nw / 2, y: L.nh - 90, "text-anchor": "middle", "font-family": K.font("heavy"), "font-size": L.nf, fill, "fill-opacity": op,
        stroke, "stroke-width": 7, "paint-order": "stroke", "stroke-linejoin": "round" }, sv).textContent = String(rank);
  }
  // 3 speed lines
  const lines = K.div({ left: (cx - 960) + "px", top: (cy - 540) + "px", width: "1920px", height: "1080px" }, G);
  const lsvg = K.svg("svg", { width: 1920, height: 1080, viewBox: "-960 -540 1920 1080" }, lines);
  const lineEls = [];
  for (let i = 0; i < 34; i++) {
    const a = R() * Math.PI * 2, r0 = 330 + R() * 90, r1 = r0 + 260 + R() * 520, w = 3 + R() * 9;
    lineEls.push(K.svg("line", { x1: Math.cos(a) * r0, y1: Math.sin(a) * r0, x2: Math.cos(a) * r1, y2: Math.sin(a) * r1,
      stroke: i % 5 ? C.white : C.yellow, "stroke-width": w, "stroke-linecap": "round", opacity: 0 }, lsvg));
  }
  // 4 burst with boiling variants
  const big = P.full && !P.portrait, bs = P.portrait ? 0.78 : (big ? 1.12 : 1);
  const burst = K.div({ left: (cx - 420) + "px", top: (cy - 420) + "px", width: "840px", height: "840px" }, G);
  const bsv = K.svg("svg", { width: 840, height: 840, viewBox: "-420 -420 840 840" }, burst);
  const variants = [0, 1, 2].map((i) => { const rr = K.rng(P.seed * 31 + i * 977); return [K.burstPath(250, 400, 14, 0.18, rr), K.burstPath(205, 330, 14, 0.18, rr)]; });
  const bShadow = K.svg("path", { d: variants[0][0], fill: C.black, "fill-opacity": 0.45, transform: "translate(16 22)" }, bsv);
  const bOut = K.svg("path", { d: variants[0][0], fill: C.black, stroke: C.black, "stroke-width": 26, "stroke-linejoin": "round" }, bsv);
  const bRed = K.svg("path", { d: variants[0][0], fill: C.red }, bsv);
  const bIn = K.svg("path", { d: variants[0][1], fill: C.yellow, stroke: C.black, "stroke-width": 8, "stroke-linejoin": "round" }, bsv);
  // 5 product (pops out of the burst, parallax float)
  const pw = P.portrait ? 940 : (big ? 960 : 760), ph = Math.round(pw * 0.566);
  let prodWrap = null, prod = null, prodShadow = null;
  if (P.images.length) {
    prodWrap = K.div({ left: (cx - pw / 2) + "px", top: (cy - (big ? 190 : 150)) + "px", width: pw + "px", height: ph + "px" }, G);
    prodShadow = K.div({ left: (pw * 0.08) + "px", top: (ph * 0.79) + "px", width: (pw * 0.84) + "px", height: "60px", borderRadius: "50%", background: "rgba(0,0,0,.45)", filter: "blur(18px)" }, prodWrap);
    prod = document.createElement("img"); prod.src = P.images[0]; prod.className = "abs";
    Object.assign(prod.style, { width: pw + "px", height: ph + "px", objectFit: "contain",
      filter: "drop-shadow(5px 5px 0 #fff) drop-shadow(-5px -5px 0 #fff) drop-shadow(5px -5px 0 #fff) drop-shadow(-5px 5px 0 #fff) drop-shadow(0 22px 26px rgba(0,0,0,.55))" });
    prodWrap.appendChild(prod);
  }
  // 6 label ribbon + name
  let lab = null;
  if (label) {
    const lw = 660, fs = Math.min(150, Math.floor(1100 / Math.max(label.length, 7)));
    lab = K.div({ left: (cx - lw / 2) + "px", top: (cy - (big ? 520 : 470)) + "px", width: lw + "px", height: "190px" }, G);
    const ls = K.svg("svg", { width: lw, height: 190, viewBox: `0 0 ${lw} 190` }, lab);
    K.svg("rect", { x: 14, y: 22, width: lw - 20, height: 150, rx: 6, fill: C.black, "fill-opacity": 0.5 }, ls);
    K.svg("rect", { x: 0, y: 8, width: lw - 20, height: 150, rx: 6, fill: C.yellow, stroke: C.black, "stroke-width": 10, "stroke-linejoin": "round" }, ls);
    K.svg("text", { x: (lw - 20) / 2, y: 8 + 75 + fs * 0.36, "text-anchor": "middle", "font-family": K.font("display"), "font-size": fs, fill: C.black, "letter-spacing": 4 }, ls).textContent = label;
  }
  const nameBox = K.div({ left: (cx - 480) + "px", top: (cy + (P.portrait ? 330 : (big ? 340 : 290))) + "px", width: "960px", height: "130px" }, G);
  const nm = K.letters(nameBox, name, { fontFamily: K.font("heavy"), fontSize: (name.length > 14 ? 86 : 108) + "px", color: C.white, letterSpacing: "3px",
    webkitTextStroke: "9px " + C.black, paintOrder: "stroke fill", textShadow: "0 8px 0 rgba(0,0,0,.5)" });
  // 7 spec instruments
  const rows = [];
  if (hasSpecs) {
    const n = Math.min(c.specs.length, 4);
    for (let i = 0; i < n; i++) {
      const [lbl, value] = c.specs[i];
      const row = K.div({ left: L.sx + "px", top: (L.st + i * L.sg) + "px", width: (L.sw + 40) + "px", height: "130px" }, G);
      const lb = K.div({ left: "0px", top: "0px", fontFamily: K.font("body"), fontSize: "36px", letterSpacing: "5px", color: C.yellow, textTransform: "uppercase",
        webkitTextStroke: "6px " + C.black, paintOrder: "stroke fill", whiteSpace: "nowrap" }, row); lb.textContent = lbl;
      const val = K.div({ left: "0px", top: "38px", fontFamily: K.font("heavy"), fontSize: "96px", color: C.white, lineHeight: "96px",
        webkitTextStroke: "8px " + C.black, paintOrder: "stroke fill", whiteSpace: "nowrap", textShadow: "0 6px 0 rgba(0,0,0,.5)" }, row);
      const ul = K.div({ left: "0px", top: "128px", width: L.sw + "px", height: "10px", background: C.yellow, borderRadius: "5px", transformOrigin: "0 50%",
        boxShadow: "0 0 18px 2px " + C.yellow + "88" }, row);
      rows.push({ row, lb, val, ul, value, i });
    }
  }
  // 8 price stamp
  let price = null;
  if (c.price) {
    price = K.div({ left: (cx + (P.portrait ? 200 : (big ? 250 : 160))) + "px", top: (cy + (P.portrait ? 215 : (big ? 215 : 175))) + "px", width: "300px", height: "110px" }, G);
    const ps = K.svg("svg", { width: 300, height: 110, viewBox: "0 0 300 110" }, price);
    K.svg("rect", { x: 6, y: 6, width: 288, height: 98, rx: 10, fill: C.black, stroke: C.yellow, "stroke-width": 7 }, ps);
    K.svg("text", { x: 150, y: 80, "text-anchor": "middle", "font-family": K.font("body"), "font-size": 66, fill: C.yellow }, ps).textContent = c.price;
  }

  /* ---- timeline ---- */
  tl.fromTo(half, { opacity: 0, scale: 0.2 }, { opacity: 0.55, scale: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, S);
  K.alive(tl, half, { opacity: 0.35 }, S + 0.8, T.exitAt, 0.9);
  tl.to(half, { opacity: 0, scale: 1.25, duration: T.ex, ease: "power2.in" }, T.exitAt);
  tl.set(burst, { scale: 0, rotation: -12, transformOrigin: "50% 50%" }, 0);
  const a0 = Math.min(0.1, S);
  tl.to(burst, { scale: 0.7 * bs, duration: a0, ease: "power2.in" }, S - a0);
  tl.to(burst, { scale: 0.98 * bs, rotation: 2, duration: 0.2, ease: "power3.out" }, S);
  tl.to(burst, { scale: 0.85 * bs, duration: 0.45, ease: "elastic.out(1, 0.45)" }, S + 0.2);
  let i = 0;
  for (let t = S + 0.45; t < T.exitAt; t += 0.125, i++) {
    const v = variants[i % 3];
    tl.set([bShadow, bOut, bRed], { attr: { d: v[0] } }, t);
    tl.set(bIn, { attr: { d: v[1] } }, t);
    tl.set(burst, { rotation: 1.5 * Math.sin(i * 1.7), scale: (0.85 + 0.01 * Math.sin(i * 2.3)) * bs }, t);
  }
  tl.to(burst, { scale: 0.05, rotation: 140, duration: T.ex * 0.85, ease: "back.in(2.2)" }, T.exitAt + T.ex * 0.15);
  lineEls.forEach((l, k) => {
    const t = S + (k % 7) * 0.012;
    tl.fromTo(l, { opacity: 0, scale: 0.55, transformOrigin: "0px 0px" }, { opacity: 0.95, scale: 1, duration: 0.14, ease: "power3.out", immediateRender: false }, t);
    tl.to(l, { opacity: 0, duration: 0.25, ease: "power1.in" }, t + 0.14 + (k % 5) * 0.03);
  });
  if (numWrap) {
    tl.set(numWrap, { x: 420, y: 60, scale: 0.55, rotation: 7, opacity: 0, transformOrigin: "50% 60%" }, 0);
    tl.to(numWrap, { x: 0, y: 0, scale: 1, rotation: 0, opacity: 1, duration: 0.55, ease: "expo.out" }, S + 0.12);
    tl.to(numWrap, { x: -26, y: -14, rotation: -1.8, duration: Math.max(0.6, T.exitAt - S - 0.7), ease: "sine.inOut" }, S + 0.6);
    tl.to(numWrap, { y: -520, scale: 1.25, rotation: 8, opacity: 0, duration: T.ex, ease: "power3.in" }, T.exitAt + 0.02);
  }
  if (prodWrap) {
    tl.set(prodWrap, { scale: 0.1, y: 80, rotation: -14, opacity: 0, transformOrigin: "50% 60%" }, 0);
    tl.to(prodWrap, { scale: 1.12, y: -10, rotation: -5, opacity: 1, duration: 0.28, ease: "power3.out" }, S + 0.12);
    tl.to(prodWrap, { scale: 1, rotation: -4, duration: 0.5, ease: "elastic.out(1, 0.5)" }, S + 0.4);
    K.alive(tl, prod, { y: -14, rotation: 1.2 }, S + 0.8, T.exitAt, 0.9);
    K.alive(tl, prodShadow, { scaleX: 0.9, opacity: 0.8 }, S + 0.8, T.exitAt, 0.9);
    tl.to(prodWrap, { x: 900, rotation: 14, scale: 0.85, opacity: 0, duration: T.ex, ease: "power3.in" }, T.exitAt);
  }
  if (lab) {
    tl.set(lab, { scale: 2.6, rotation: -9, opacity: 0, transformOrigin: "50% 50%" }, 0);
    tl.to(lab, { scale: 0.92, scaleY: 0.76, rotation: -4, opacity: 1, duration: 0.2, ease: "power4.in" }, S + 0.18);
    tl.to(lab, { scaleX: 1, scaleY: 1, duration: 0.34, ease: "elastic.out(1, 0.4)" }, S + 0.38);
    K.alive(tl, lab, { y: -7, rotation: -3 }, S + 0.9, T.exitAt, 0.8);
    tl.to(lab, { x: -1100, scaleX: 1.7, scaleY: 0.8, duration: T.ex * 0.7, ease: "power3.in" }, T.exitAt);
    K.shake(tl, G, S + 0.38, 9, 4, 0.045);
  }
  nm.out.forEach((s, k) => {
    const t = S + 0.52 + k * 0.035 + (k % 3) * 0.012;
    tl.set(s, { y: -90, scale: 1.6, rotation: (k % 2 ? 1 : -1) * 14, opacity: 0 }, 0);
    tl.to(s, { y: 0, scale: 1, rotation: 0, opacity: 1, duration: 0.22, ease: "back.out(2.4)" }, t);
    K.alive(tl, s, { y: -5 }, t + 0.3, T.exitAt, 0.5 + (k % 4) * 0.08);
    tl.to(s, { y: 60, opacity: 0, rotation: (k % 2 ? -1 : 1) * 20, duration: 0.22, ease: "power2.in" }, T.exitAt + 0.02 + k * 0.018);
  });
  rows.forEach((r) => {
    const t = S + 0.7 + r.i * 0.13;
    tl.set(r.row, { x: 160, opacity: 0 }, 0);
    tl.set(r.ul, { scaleX: 0 }, 0);
    tl.to(r.row, { x: 0, opacity: 1, duration: 0.3, ease: "back.out(1.8)" }, t);
    tl.to(r.ul, { scaleX: 1, duration: 0.45, ease: "power3.out" }, t + 0.1);
    K.count(tl, r.val, r.value, t + 0.05, 0.7);
    K.alive(tl, r.ul, { opacity: 0.55 }, t + 0.6, T.exitAt, 0.7);
    tl.to(r.row, { x: 220, opacity: 0, duration: T.ex * 0.7, ease: "power2.in" }, T.exitAt + r.i * 0.04);
  });
  if (price) {
    const t = S + 0.9 + rows.length * 0.13;
    tl.set(price, { scale: 2.4, rotation: 10, opacity: 0, transformOrigin: "50% 50%" }, 0);
    tl.to(price, { scale: 1, rotation: -3, opacity: 1, duration: 0.18, ease: "power4.in" }, t);
    tl.to(price, { scale: 1.08, duration: 0.14, ease: "power2.out" }, t + 0.18);
    tl.to(price, { scale: 1, duration: 0.3, ease: "elastic.out(1, 0.5)" }, t + 0.32);
    K.alive(tl, price, { rotation: 1 }, t + 0.7, T.exitAt, 0.9);
    tl.to(price, { scale: 0, rotation: 30, duration: T.ex * 0.6, ease: "back.in(2)" }, T.exitAt);
  }
  K.sparks(tl, G, cx, cy, S + 0.38, 36, R, [C.yellow, C.fire, C.yellow]);
};
