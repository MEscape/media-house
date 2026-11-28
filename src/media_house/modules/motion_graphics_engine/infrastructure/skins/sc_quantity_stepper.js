/* sc_quantity_stepper: a generic quantity selector (− value +) that steps to a number.
   Spec: {to, from?, label?, max?, note?, price?, beats?}
   The plus (or minus) key presses once per step, the value slides to the next number; with `price`
   a total runs along.  `max` caps the steps: on reaching it the plus key dims and `note` (e.g. a
   limit per customer) lands.  Long runs (more than 8 steps) count continuously instead. */
SKINS.sc_quantity_stepper = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.3);
  const int = (v, d) => { const x = Math.round(Number(UI.parse(v) ? UI.parse(v).num : NaN)); return isFinite(x) ? x : d; };
  const from = Math.max(0, int(S.from, 1));
  const max = S.max != null && String(S.max).trim() !== "" ? Math.max(0, int(S.max, 0)) : null;
  const want = Math.max(0, int(S.to, from));
  const to = max != null ? Math.min(want, max) : want;
  const capped = max != null && to === max && want >= max;
  const label = S.label != null ? String(S.label).trim() : "";
  const note = S.note != null ? String(S.note).trim() : "";
  const price = S.price != null && String(S.price).trim() !== "" ? UI.parse(S.price) : null;
  const wrap = (s, size, fam, w, maxL) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    const cut = out.length > maxL; out.length = Math.min(out.length, maxL);
    return out.map((l, i) => { let x = l + (cut && i === out.length - 1 ? "…" : "");
      while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; });
  };

  const W = 540, pad = 32, iw = W - pad * 2, kH = 84, kW = 84;
  const lLines = label ? wrap(label, 28, UI.F.bold, iw, 2) : [];
  let y = pad;
  const lY = y; y += lLines.length * 36 + (lLines.length ? 22 : 0);
  const sY = y; y += kH;
  const nY = y + 22; y = note ? nY + 30 : y;
  const H = y + pad;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl, bg: L.card, line: "rgba(21,23,28,.06)" });
  const lEls = lLines.map((l, i) => UI.text(card, l, { left: pad + "px", top: (lY + i * 36) + "px", lineHeight: "36px", fontSize: "28px", color: L.ink }));

  /* the stepper: one pill, two keys and the value window */
  const vW = Math.max(110, Math.ceil(UI.measure(String(Math.max(from, to, want)), 44, UI.F.bold)) + 40), pillW = kW * 2 + vW;
  const pill = UI.el({ left: pad + "px", top: sY + "px", width: pillW + "px", height: kH + "px", borderRadius: kH / 2 + "px", background: L.bg,
    border: `1px solid ${L.line}`, boxSizing: "border-box" }, card);
  const key = (x, plus) => {
    const k = UI.el({ left: x + "px", top: "6px", width: (kW - 12) + "px", height: (kH - 14) + "px", borderRadius: "50%", background: L.card,
      boxShadow: "0 2px 6px rgba(21,23,28,.12)" }, pill);
    UI.el({ left: ((kW - 12) / 2 - 13) + "px", top: ((kH - 14) / 2 - 1.5) + "px", width: "26px", height: "3px", borderRadius: "2px", background: L.ink }, k);
    if (plus) UI.el({ left: ((kW - 12) / 2 - 1.5) + "px", top: ((kH - 14) / 2 - 13) + "px", width: "3px", height: "26px", borderRadius: "2px", background: L.ink }, k);
    return k;
  };
  const minus = key(6, false), plus = key(pillW - kW + 4, true);
  const win = UI.el({ left: kW + "px", top: "0px", width: vW + "px", height: kH + "px", overflow: "hidden" }, pill);
  const mkVal = (s) => UI.text(win, s, { left: "0px", top: "0px", width: vW + "px", textAlign: "center", lineHeight: kH + "px", fontSize: "44px", color: L.ink, fontVariantNumeric: "tabular-nums" });
  const steps = Math.abs(to - from), dir = to >= from ? 1 : -1;
  /* one figure per value (a short run) so every step is a plain slide; a long run counts in one */
  const vEls = steps <= 8 ? Array.from({ length: steps + 1 }, (_, i) => mkVal(String(from + dir * i))) : [mkVal(String(from))];
  vEls.forEach((e, i) => { if (i) e.style.opacity = 0; });
  let sumEl = null;
  const sx = pad + pillW + 24, sw = W - pad - sx;
  if (price && sw > 120) {
    UI.text(card, "SUMME", { left: sx + "px", width: sw + "px", textAlign: "right", top: (sY + 6) + "px", fontSize: "16px", letterSpacing: "0.14em", color: L.ink2 });
    sumEl = UI.text(card, UI.money(from * price.num), { left: sx + "px", width: sw + "px", textAlign: "right", top: (sY + 30) + "px", lineHeight: "44px",
      fontSize: UI.fitSize(UI.money(Math.max(from, to) * price.num), sw, 34, 20, UI.F.bold) + "px", color: L.ink, fontVariantNumeric: "tabular-nums" });
  }
  let noteEl = null;
  if (note) {
    noteEl = UI.el({ left: pad + "px", top: nY + "px", width: iw + "px", height: "30px" }, card);
    UI.icon(noteEl, "info", 0, 3, 24, L.ink2, 2);
    UI.text(noteEl, wrap(note, 20, UI.F.regular, iw - 36, 1)[0], { left: "36px", top: "0px", lineHeight: "30px", fontSize: "20px", fontFamily: UI.F.regular, color: L.ink2 });
  }

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6, dy: 18 });
  lEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.1 + i * 0.06, "rise", { d: 0.5, dy: 8 }));
  UI.enter(tl, pill, t.inAt + 0.18, "rise", { d: 0.5, dy: 8 });
  const k = dir > 0 ? plus : minus;
  const first = Math.max(t.inAt + 0.6, t.imp), lastAt = t.exitAt - (note ? 1.0 : 0.6);
  let endAt = first;
  if (steps > 0 && steps <= 8) {
    const bt = UI.beats(steps, first, Math.min(lastAt, first + steps * 0.45));
    for (let i = 1; i < bt.length; i++) bt[i] = Math.max(bt[i], bt[i - 1] + 0.22);
    bt.forEach((at, i) => {
      const a = vEls[i], b = vEls[i + 1], v = from + dir * (i + 1);
      tl.to(k, { scale: 0.9, background: L.bg, duration: 0.07, ease: "power2.out" }, at - 0.07);
      tl.to(k, { scale: 1, background: L.card, duration: 0.18, ease: "power2.out" }, at);
      tl.fromTo(a, { y: 0, opacity: 1 }, { y: -dir * 60, opacity: 0, duration: 0.16, ease: "power2.in", immediateRender: false }, at);
      tl.fromTo(b, { y: dir * 60, opacity: 0 }, { y: 0, opacity: 1, duration: 0.32, ease: "expo.out", immediateRender: false }, at + 0.1);
      if (sumEl) UI.roll(tl, sumEl, (v - dir) * price.num, v * price.num, at + 0.04, 0.3, { dec: 2, grouped: true, suf: " €" });
    });
    endAt = bt[bt.length - 1];
    vEls.forEach((e, i) => tl.set(e, { y: 0, opacity: i ? 0 : 1 }, 0));
  } else if (steps > 8) {
    const d = Math.min(1.2, Math.max(0.5, lastAt - first));
    UI.roll(tl, vEls[0], from, to, first, d, { dec: 0, grouped: false });
    vEls[0].textContent = String(from);
    if (sumEl) UI.roll(tl, sumEl, from * price.num, to * price.num, first, d, { dec: 2, grouped: true, suf: " €" });
    endAt = first + d * 0.7;
  }
  if (sumEl) { sumEl.textContent = UI.money(from * price.num); tl.set({}, { onComplete: () => { sumEl.textContent = UI.money(from * price.num); } }, 0); }
  if (capped) {
    tl.to(plus, { opacity: 0.35, duration: 0.3, ease: "power2.out" }, endAt + 0.25);
    tl.to(pill, { borderColor: L.ink3, duration: 0.3 }, endAt + 0.25);
  }
  if (noteEl) UI.enter(tl, noteEl, endAt + 0.35, "rise", { d: 0.45, dy: 8 });
  UI.leave(tl, card);
};
