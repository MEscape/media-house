/* sc_order_confirmation: a generic order confirmation (invented neutral light UI, no shop name).
   Spec: {title, order?, items?: [{name, qty?, price?}], total?, note?, beats?}
   A check ring draws, the title lands, the item rows build on their beats, the total settles last.
   total: given, else the sum of qty x price when every item has a price.  More than six items:
   the last row reads "+ n weitere".  note: a delivery / pickup line with a truck icon. */
SKINS.sc_order_confirmation = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.3);
  const title = String(S.title == null ? "" : S.title).trim();
  const order = S.order != null ? String(S.order).trim() : "";
  const note = S.note != null ? String(S.note).trim() : "";
  const all = (Array.isArray(S.items) ? S.items : []).map((r) => (r && typeof r === "object" ? r : { name: r }))
    .filter((r) => r.name != null && String(r.name).trim()).map((r) => ({
      name: String(r.name).trim(), qty: Math.max(1, Math.round(Number(r.qty) || 1)),
      price: r.price != null && String(r.price).trim() !== "" ? UI.parse(r.price) : null }));
  const items = all.length > 6 ? all.slice(0, 5) : all;
  const more = all.length - items.length;
  let total = S.total != null && String(S.total).trim() !== "" ? UI.parse(S.total) : null;
  if (!total && all.length && all.every((r) => r.price)) total = { num: all.reduce((a, r) => a + r.qty * r.price.num, 0), dec: 2 };
  const fit1 = (s, size, fam, w) => { let x = String(s); while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; };

  const W = 560, pad = 32, rowH = 46, ck = 64;
  const tw = W - pad * 2 - ck - 20;
  const tSize = UI.fitSize(title, tw, 30, 22, UI.F.bold);
  let y = pad + ck + 24;
  const listY = y + 20, listH = items.length * rowH + (more ? rowH : 0);
  const hasList = items.length > 0;
  y = hasList ? listY + listH + 8 : y;
  const totY = y + 16, hasTot = !!total;
  y = hasTot ? totY + 48 : y;
  const noteY = y + (hasTot ? 12 : 16);
  const H = (note ? noteY + 30 : y) + pad - (hasTot || note ? 0 : 24);
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl, bg: L.card, line: "rgba(21,23,28,.06)" });

  /* check badge: a ring that draws, then the tick */
  const sv = K.svgBox(ck, ck, card, { left: pad + "px", top: pad + "px" });
  const disc = K.svg("circle", { cx: ck / 2, cy: ck / 2, r: ck / 2, fill: T.accent }, sv.svg);
  const C = Math.PI * (ck - 6);
  const ringP = K.svg("circle", { cx: ck / 2, cy: ck / 2, r: ck / 2 - 3, fill: "none", stroke: "#111", "stroke-width": 2, opacity: 0.18,
    "stroke-dasharray": C, "stroke-dashoffset": C, transform: `rotate(-90 ${ck / 2} ${ck / 2})` }, sv.svg);
  const tick = K.svg("path", { d: "M20 33l8 8 16-17", fill: "none", stroke: "#111", "stroke-width": 4, "stroke-linecap": "round", "stroke-linejoin": "round",
    "stroke-dasharray": 40, "stroke-dashoffset": 40 }, sv.svg);
  const tx = pad + ck + 20;
  const hasSub = !!order;
  const tEl = UI.text(card, fit1(title, tSize, UI.F.bold, tw), { left: tx + "px", top: (pad + (hasSub ? 2 : 14)) + "px", fontSize: tSize + "px", color: L.ink });
  const oEl = hasSub ? UI.text(card, fit1(order, 19, UI.F.regular, tw), { left: tx + "px", top: (pad + 40) + "px", fontSize: "19px", fontFamily: UI.F.regular,
    color: L.ink2, fontVariantNumeric: "tabular-nums" }) : null;
  const rule1 = hasList ? UI.el({ left: pad + "px", top: (listY - 12) + "px", width: (W - pad * 2) + "px", height: "1px", background: L.line, transformOrigin: "0 50%" }, card) : null;

  /* item rows: qty, name (ellipsis), price */
  const priceW = 130, qtyW = 46, nameW = W - pad * 2 - qtyW - priceW - 12;
  const rows = items.map((r, i) => {
    const g = UI.el({ left: pad + "px", top: (listY + i * rowH) + "px", width: (W - pad * 2) + "px", height: rowH + "px" }, card);
    UI.text(g, r.qty + "×", { left: "0px", top: "0px", lineHeight: rowH + "px", fontSize: "21px", color: L.ink2, fontVariantNumeric: "tabular-nums" });
    UI.text(g, fit1(r.name, 22, UI.F.regular, nameW), { left: qtyW + "px", top: "0px", lineHeight: rowH + "px", fontSize: "22px", fontFamily: UI.F.regular, color: L.ink });
    if (r.price) UI.text(g, UI.money(r.qty * r.price.num), { left: (W - pad * 2 - priceW) + "px", width: priceW + "px", textAlign: "right", top: "0px",
      lineHeight: rowH + "px", fontSize: "21px", color: L.ink, fontVariantNumeric: "tabular-nums" });
    return g;
  });
  if (more) rows.push(UI.text(card, "+ " + more + " weitere", { left: (pad + qtyW) + "px", top: (listY + items.length * rowH) + "px", lineHeight: rowH + "px",
    fontSize: "20px", fontFamily: UI.F.regular, color: L.ink3 }));
  let totEl = null, totRow = null, rule2 = null;
  if (hasTot) {
    rule2 = UI.el({ left: pad + "px", top: (totY - 8) + "px", width: (W - pad * 2) + "px", height: "1px", background: L.line, transformOrigin: "0 50%" }, card);
    totRow = UI.el({ left: pad + "px", top: totY + "px", width: (W - pad * 2) + "px", height: "48px" }, card);
    UI.text(totRow, "GESAMT", { left: "0px", top: "0px", lineHeight: "48px", fontSize: "18px", letterSpacing: "0.14em", color: L.ink2 });
    totEl = UI.text(totRow, UI.money(total.num), { left: "0px", width: (W - pad * 2) + "px", textAlign: "right", top: "0px", lineHeight: "48px",
      fontSize: "34px", color: L.ink, fontVariantNumeric: "tabular-nums" });
  }
  let noteEl = null;
  if (note) {
    noteEl = UI.el({ left: pad + "px", top: noteY + "px", width: (W - pad * 2) + "px", height: "30px" }, card);
    UI.icon(noteEl, "truck", 0, 2, 26, L.ink2, 2);
    UI.text(noteEl, fit1(note, 20, UI.F.regular, W - pad * 2 - 40), { left: "40px", top: "0px", lineHeight: "30px", fontSize: "20px", fontFamily: UI.F.regular, color: L.ink2 });
  }

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6, dy: 18 });
  tl.fromTo(sv.box, { scale: 0.6, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.45, ease: "back.out(1.3)", immediateRender: false }, t.inAt + 0.1);
  tl.set(sv.box, { opacity: 0 }, 0);
  tl.fromTo(ringP, { attr: { "stroke-dashoffset": C } }, { attr: { "stroke-dashoffset": 0 }, duration: 0.6, ease: "power2.inOut", immediateRender: false }, t.inAt + 0.2);
  tl.fromTo(tick, { attr: { "stroke-dashoffset": 40 } }, { attr: { "stroke-dashoffset": 0 }, duration: 0.35, ease: "power2.out", immediateRender: false }, Math.max(t.inAt + 0.4, t.imp - 0.2));
  UI.enter(tl, tEl, t.inAt + 0.18, "rise", { d: 0.5, dy: 10 });
  if (oEl) UI.enter(tl, oEl, t.inAt + 0.26, "rise", { d: 0.5, dy: 8 });
  if (rule1) tl.fromTo(rule1, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt + 0.3);
  const lastAt = t.exitAt - (hasTot ? 1.5 : 0.6);   // the total settles well before the exit
  const bt = UI.beats(rows.length, Math.min(t.imp + 0.1, lastAt), lastAt);
  rows.forEach((r, i) => UI.enter(tl, r, bt[i], "rise", { d: 0.45, dy: 8 }));
  const endRows = rows.length ? bt[bt.length - 1] + 0.25 : t.imp;
  if (rule2) tl.fromTo(rule2, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, endRows);
  if (totRow) {
    UI.enter(tl, totRow, endRows + 0.05, "rise", { d: 0.45, dy: 8 });
    UI.roll(tl, totEl, total.num * 0.8, total.num, endRows + 0.05, 0.7, { dec: 2, grouped: true, suf: " €" });
  }
  if (noteEl) UI.enter(tl, noteEl, endRows + 0.2, "rise", { d: 0.45, dy: 6 });
  UI.drift(tl, G, endRows + 0.6, t.exitAt);
  UI.leave(tl, card);
};
