/* sc_checkout_scan: a generic checkout display; items register one by one.  Spec:
   {items: [{name, price}], label?, beats?}
   On each beat a scan line sweeps the scanner window across that item's code, the status light
   blinks, the item row lands in the receipt list (newest marked) and the total rolls on.
   More rows than the list holds: older rows scroll up.  label: the total's label (default "Summe"). */
SKINS.sc_checkout_scan = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const items = (Array.isArray(S.items) ? S.items : []).map((r) => (r && typeof r === "object" ? r : { name: r }))
    .filter((r) => r.name != null && String(r.name).trim()).slice(0, 12)
    .map((r) => ({ name: String(r.name).trim(), price: r.price != null && String(r.price).trim() !== "" ? UI.parse(r.price) : null }));
  const label = S.label != null && String(S.label).trim() ? String(S.label).trim() : "Summe";
  const fit1 = (s, size, fam, w) => { let x = String(s); while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; };

  const W = 560, pad = 28, scanH = 112, rowH = 50, vis = Math.min(Math.max(items.length, 1), 6);
  const listY = pad + scanH + 20, listH = vis * rowH;
  const totY = listY + listH + 16;
  const H = totY + 64 + pad;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl });

  /* scanner window: dark glass, the item's code, a sweeping line; a status light top right */
  const win = UI.el({ left: pad + "px", top: pad + "px", width: (W - pad * 2) + "px", height: scanH + "px", borderRadius: T.r.md + "px",
    background: "rgba(0,0,0,.35)", border: `1px solid ${T.line2}`, boxSizing: "border-box", overflow: "hidden" }, card);
  const ww = W - pad * 2 - 2;
  const codes = items.map((it, i) => {
    let h = 7;
    for (const ch of it.name) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    const rnd = K.rng(h), g = UI.el({ left: "0px", top: "0px", width: ww + "px", height: scanH + "px", opacity: 0 }, win);
    let x = 70;
    while (x < ww - 70) {
      const bw = 2 + Math.floor(rnd() * 3) * 2;
      UI.el({ left: x + "px", top: "22px", width: bw + "px", height: (scanH - 44) + "px", background: T.ink2 }, g);
      x += bw + 3 + Math.floor(rnd() * 4) * 2;
    }
    return g;
  });
  const sweep = UI.el({ left: "0px", top: "8px", width: "3px", height: (scanH - 18) + "px", background: T.accent, opacity: 0,
    boxShadow: `0 0 14px 2px ${T.accent}` }, win);
  const led = UI.el({ left: (W - pad - 18) + "px", top: (pad - 18) + "px", width: "10px", height: "10px", borderRadius: "50%", background: T.ink4 }, card);

  /* receipt list (clipped, scrolls) */
  const view = UI.el({ left: pad + "px", top: listY + "px", width: (W - pad * 2) + "px", height: listH + "px", overflow: "hidden" }, card);
  const list = UI.el({ left: "0px", top: "0px", width: (W - pad * 2) + "px", height: (items.length * rowH) + "px" }, view);
  const priceW = 140, nameW = W - pad * 2 - priceW - 16;
  const rows = items.map((it, i) => {
    const g = UI.el({ left: "0px", top: (i * rowH) + "px", width: (W - pad * 2) + "px", height: rowH + "px" }, list);
    const mark = UI.el({ left: "0px", top: "14px", width: "4px", height: (rowH - 28) + "px", borderRadius: "2px", background: T.accent, opacity: 0 }, g);
    const nm = UI.text(g, fit1(it.name, 22, UI.F.regular, nameW - 16), { left: "16px", top: "0px", lineHeight: rowH + "px", fontSize: "22px", fontFamily: UI.F.regular, color: T.ink2 });
    const pr = UI.text(g, it.price ? UI.money(it.price.num) : "", { left: (W - pad * 2 - priceW) + "px", width: priceW + "px", textAlign: "right", top: "0px",
      lineHeight: rowH + "px", fontSize: "22px", color: T.ink, fontVariantNumeric: "tabular-nums" });
    if (i) UI.el({ left: "16px", top: "0px", width: (W - pad * 2 - 16) + "px", height: "1px", background: T.line2 }, g);
    return { g, mark, nm, pr };
  });
  UI.hairline(card, pad, totY - 8, W - pad * 2);
  UI.label(card, label, pad, totY + 18, { size: 19, color: T.ink2 });
  const sums = []; items.reduce((a, it) => { const v = a + (it.price ? it.price.num : 0); sums.push(v); return v; }, 0);
  const tot = UI.text(card, UI.money(0), { left: (W - pad - 300) + "px", width: "300px", textAlign: "right", top: (totY + 2) + "px", lineHeight: "56px",
    fontSize: "44px", color: T.ink, fontVariantNumeric: "tabular-nums" });

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6, dy: 18 });
  const bt = UI.beats(items.length, t.inAt + 0.5, t.exitAt - 0.7);
  for (let i = 1; i < bt.length; i++) bt[i] = Math.max(bt[i], bt[i - 1] + 0.35);
  let shift = 0;
  rows.forEach((r, i) => {
    const at = bt[i], sw = 0.32;
    if (i > 0) tl.to(codes[i - 1], { opacity: 0, duration: 0.12 }, at - sw - 0.05);
    tl.fromTo(codes[i], { opacity: 0 }, { opacity: 1, duration: 0.12, immediateRender: false }, at - sw - 0.05);
    tl.fromTo(sweep, { opacity: 1, x: 40 }, { opacity: 1, x: ww - 40, duration: sw, ease: "power1.inOut", immediateRender: false }, at - sw);
    tl.set(sweep, { opacity: 0 }, at);
    tl.fromTo(led, { background: T.accent, scale: 1.3 }, { background: T.ink4, scale: 1, duration: 0.45, ease: "power2.out", immediateRender: false }, at);
    tl.to(codes[i], { opacity: 0.35, duration: 0.3 }, at + 0.05);
    const ns = Math.min(0, listH - (i + 1) * rowH);
    if (ns < shift) { tl.to(list, { y: ns, duration: 0.35, ease: "power3.out" }, at - 0.05); shift = ns; }
    UI.enter(tl, r.g, at, "rise", { d: 0.4, dy: 10 });
    tl.fromTo(r.mark, { opacity: 0 }, { opacity: 1, duration: 0.2, immediateRender: false }, at);
    tl.fromTo(r.nm, { color: T.ink2 }, { color: T.ink, duration: 0.2, immediateRender: false }, at);
    if (i + 1 < rows.length) { tl.to(r.mark, { opacity: 0, duration: 0.25 }, bt[i + 1]); tl.to(r.nm, { color: T.ink2, duration: 0.25 }, bt[i + 1]); }
    UI.roll(tl, tot, i ? sums[i - 1] : 0, sums[i], at + 0.05, 0.45, { dec: 2, grouped: true, suf: " €" });
  });
  tl.set(sweep, { opacity: 0 }, 0); tl.set(list, { y: 0 }, 0);
  tot.textContent = UI.money(0);
  tl.set({}, { onComplete: () => { tot.textContent = UI.money(0); } }, 0);
  UI.leave(tl, card);
};
