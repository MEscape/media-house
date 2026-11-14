/* sc_price_ladder: products as rungs of a price ladder. Spec:
   {rungs: [{name, price, current?}], current?, title?, beats?}
   Rungs are sorted by price (most expensive on top).  `current` names the lit rung: a name, a
   1-based position in the given `rungs` order, or `current: true` on a rung.  A rail with one
   node per rung; the accent marker climbs from the cheapest rung to the current one and lands on
   the beat (beats[0], else the impact); the current rung lights up, the others stay dim. */
SKINS.sc_price_ladder = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const num = (v) => { const p = has(v) ? UI.parse(v) : null; return p ? p.num : 0; };
  const given = (S.rungs || []).filter((r) => r && has(r.name)).map((r, i) => ({ name: String(r.name), price: num(r.price), hasPrice: has(r.price), i, flag: r.current === true }));
  if (!given.length) return;
  let ci = given.findIndex((r) => r.flag);
  if (ci < 0 && has(S.current)) {
    const c = String(S.current).trim();
    if (/^\d+$/.test(c)) { const k = Number(c); ci = k >= 1 && k <= given.length ? k - 1 : (k === 0 ? 0 : -1); }
    else ci = given.findIndex((r) => r.name.trim().toLowerCase() === c.toLowerCase());
  }
  const rungs = given.slice().sort((a, b) => (b.price - a.price) || (a.i - b.i));   // top = most expensive
  const cur = ci < 0 ? -1 : rungs.findIndex((r) => r.i === ci);
  const n = rungs.length;
  const W = 560, pad = 32, inner = W - pad * 2;
  const rowH = Math.max(44, Math.min(72, Math.floor(448 / n / 8) * 8));
  const nameMax = rowH >= 64 ? 24 : rowH >= 56 ? 22 : 20;
  const top = 88, H = top + n * rowH + 24;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);

  /* header: title and the price range */
  const priced = rungs.filter((r) => r.hasPrice);
  const range = priced.length > 1 ? UI.fmt(priced[priced.length - 1].price, 2, true) + " – " + UI.money(priced[0].price) : "";
  const rangeW = range ? UI.measure(range, 18, UI.F.regular) : 0;
  const titleTxt = String(has(S.title) ? S.title : "Preisstufen").toUpperCase();
  const tSize = UI.fitSize(titleTxt, inner - rangeW - 24, 20, 14, UI.F.bold, 0.14);
  const title = UI.label(card, titleTxt, pad, 44 - tSize * 0.58, { size: tSize, color: T.ink2, w: inner - rangeW - 24 });
  Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
  const rangeEl = range ? UI.text(card, range, { left: (W - pad - rangeW - 2) + "px", width: (rangeW + 2) + "px", top: "34px", fontSize: "18px", fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" }) : null;
  const divider = UI.hairline(card, 0, 72, W, { color: T.line2 });

  /* rail, nodes, rows */
  const railX = pad + 12, cy = (i) => top + i * rowH + rowH / 2;
  const rail = UI.el({ left: (railX - 1) + "px", top: cy(0) + "px", width: "2px", height: Math.max(1, cy(n - 1) - cy(0)) + "px", background: T.line, transformOrigin: "50% 100%" }, card);
  const band = cur >= 0 ? UI.el({ left: (pad - 12) + "px", top: (cy(cur) - rowH / 2 + 4) + "px", width: (inner + 24) + "px", height: (rowH - 8) + "px", borderRadius: T.r.md + "px",
    background: T.raised, border: `1px solid ${T.line2}`, boxSizing: "border-box" }, card) : null;
  const trail = cur >= 0 ? UI.el({ left: (railX - 1) + "px", top: cy(cur) + "px", width: "2px", height: Math.max(1, cy(n - 1) - cy(cur)) + "px", background: T.accent, transformOrigin: "50% 100%" }, card) : null;
  const priceSize = rowH >= 64 ? 24 : 22;
  const rows = rungs.map((r, i) => {
    const g = UI.el({ left: "0px", top: (cy(i) - rowH / 2) + "px", width: W + "px", height: rowH + "px" }, card);
    const node = UI.el({ left: (railX - 6) + "px", top: (rowH / 2 - 6) + "px", width: "12px", height: "12px", borderRadius: "50%", boxSizing: "border-box",
      background: T.surfaceSolid, border: `2px solid ${T.ink4}` }, g);
    const isCur = i === cur;
    const pTxt = r.hasPrice ? UI.money(r.price) : "";
    const pSize = isCur ? priceSize + 4 : priceSize;
    const pW = pTxt ? UI.measure(pTxt, pSize, UI.F.bold) : 0;
    const price = UI.text(g, pTxt, { left: (W - pad - pW - 2) + "px", width: (pW + 2) + "px", top: (rowH / 2 - pSize * 0.62) + "px", fontSize: pSize + "px",
      color: T.ink3, fontVariantNumeric: "tabular-nums" });
    const nx = pad + 40, nW = W - pad - pW - 24 - nx;
    const nSize = UI.fitSize(r.name, nW, isCur ? nameMax + 2 : nameMax, nameMax - 4, isCur ? UI.F.bold : UI.F.regular);
    const name = UI.text(g, r.name, { left: nx + "px", top: (rowH / 2 - nSize * 0.62) + "px", fontSize: nSize + "px", fontFamily: isCur ? UI.F.bold : UI.F.regular,
      color: T.ink3, width: nW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    return { g, node, name, price };
  });
  const marker = cur >= 0 ? UI.el({ left: (railX - 9) + "px", top: (cy(n - 1) - 9) + "px", width: "18px", height: "18px", borderRadius: "50%", background: T.accent,
    boxShadow: "0 0 0 6px rgba(244,222,25,.18), 0 4px 12px rgba(0,0,0,.4)" }, card) : null;

  /* choreography: rows build bottom-up along the rail, the marker climbs, the current rung lights */
  const beat = UI.beats(1, t.imp, t.exitAt - 0.8)[0];
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  UI.enter(tl, title, t.inAt + 0.1, "mask", { d: 0.5 });
  if (rangeEl) UI.enter(tl, rangeEl, t.inAt + 0.18, "rise", { d: 0.45, dy: 8 });
  tl.set([divider], { scaleX: 0 }, 0);
  tl.fromTo(divider, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.12);
  tl.set(rail, { scaleY: 0 }, 0);
  tl.fromTo(rail, { scaleY: 0 }, { scaleY: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt + 0.12);
  const step = Math.min(0.07, 0.5 / n);
  rows.forEach((r, i) => UI.enter(tl, r.g, t.inAt + 0.16 + (n - 1 - i) * step, "rise", { d: 0.5, dy: 10 }));
  if (cur >= 0) {
    const built = t.inAt + 0.16 + n * step + 0.1;
    const climb0 = Math.max(built, beat - 0.8), climbD = Math.max(0.3, beat - climb0);
    const dist = cy(n - 1) - cy(cur);
    UI.enter(tl, marker, climb0 - 0.2, "scale", { d: 0.4, from: 0.6 });
    tl.set(trail, { scaleY: 0 }, 0);
    if (dist > 0) {
      tl.to(marker, { y: -dist, duration: climbD, ease: "power3.inOut" }, climb0);
      tl.fromTo(trail, { scaleY: 0 }, { scaleY: 1, duration: climbD, ease: "power3.inOut", immediateRender: false }, climb0);
    }
    /* nodes the marker passes light up when it reaches them (inverse of the ease, by bisection) */
    const ease = gsap.parseEase("power3.inOut");
    const when = (f) => { let lo = 0, hi = 1; for (let k = 0; k < 24; k++) { const m = (lo + hi) / 2; if (ease(m) < f) lo = m; else hi = m; } return climb0 + climbD * lo; };
    for (let i = n - 1; i > cur; i--) {
      const f = dist > 0 ? (cy(n - 1) - cy(i)) / dist : 1;
      tl.to(rows[i].node, { borderColor: T.accent, duration: 0.2, ease: "power2.out" }, when(f));
      tl.to([rows[i].price], { color: T.ink2, duration: 0.3, ease: "power2.out" }, when(f));
    }
    const land = climb0 + climbD;
    UI.enter(tl, band, land - 0.08, "scale", { d: 0.5, from: 0.97 });
    tl.to(rows[cur].name, { color: T.ink, duration: 0.35, ease: "power2.out" }, land - 0.1);
    tl.to(rows[cur].price, { color: T.accent, duration: 0.35, ease: "power2.out" }, land - 0.1);
    tl.to(rows[cur].node, { opacity: 0, duration: 0.15 }, land - 0.15);
    UI.drift(tl, G, land + 0.3, t.exitAt);
  } else {
    UI.drift(tl, G, t.imp + 0.4, t.exitAt);
  }
  UI.leave(tl, card);
};
