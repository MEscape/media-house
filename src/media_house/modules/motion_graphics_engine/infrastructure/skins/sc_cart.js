/* sc_cart: a running basket total. Spec:
   {title?, from, to, count_from?, count_to?, add?: {name, price}, max?, beats?}
   A generic basket card: header (cart tile, title, item count), the added item row slides in
   from the outer edge, the total rolls from -> to on the beat (beats[0], else the impact) and the
   basket bar grows by the added share (previous share dim, added share in the accent).  `max`
   scales the bar to a limit (budget) and names it; without it the bar spans the new total.
   Amounts are numbers or German strings ("79,99 €"); shown as euro amounts. */
SKINS.sc_cart = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  /* local helper: s wrapped into at most two measured lines (breaks at spaces and after hyphens),
     the last line ellipsized; set with white-space: pre so nothing of a third line can show */
  const wrap2 = (s, size, fam, w) => {
    const toks = [], re = /(\s*)([^\s-]+-?|-)/g; let m;
    while ((m = re.exec(String(s)))) toks.push([m[1] ? " " : "", m[2]]);
    const L = [""];
    toks.forEach(([sp, tk]) => {
      const k = L.length - 1, t = L[k] ? L[k] + sp + tk : tk;
      if (!L[k] || UI.measure(t, size, fam) <= w) L[k] = t; else L.push(tk);
    });
    const out = L.slice(0, 2);
    if (L.length > 2) out[1] += " " + L.slice(2).join(" ");
    return out.map((ln) => { if (UI.measure(ln, size, fam) <= w) return ln; let x = ln; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; }).join("\n");
  };
  const has = (v) => v != null && String(v).trim() !== "";
  const num = (v) => { const p = has(v) ? UI.parse(v) : null; return p ? p.num : 0; };
  const from = num(S.from), to = num(S.to);
  const add = S.add && has(S.add.name) ? S.add : null;
  const addPrice = add && has(add.price) ? num(add.price) : Math.max(0, to - from);
  const hasCount = has(S.count_to);
  const cTo = hasCount ? Math.round(num(S.count_to)) : 0;
  const cFrom = has(S.count_from) ? Math.round(num(S.count_from)) : Math.max(0, cTo - (add ? 1 : 0));
  const max = num(S.max) > 0 ? num(S.max) : 0;
  const scale = Math.max(max, to, from) || 1;
  const W = 560, pad = 32, inner = W - pad * 2;
  const rowH = 88;
  const H = add ? 440 : 440 - rowH - 32;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);

  /* header: cart tile, title, item count */
  const head = UI.el({ left: "0px", top: "0px", width: W + "px", height: "88px" }, card);
  const tile = UI.el({ left: pad + "px", top: "24px", width: "40px", height: "40px", borderRadius: T.r.md + "px", background: T.raised, border: `1px solid ${T.line2}`, boxSizing: "border-box" }, head);
  UI.icon(tile, "cart", 7, 7, 24, T.ink, 2);
  let countW = 0, countEl = null, pill = null;
  if (hasCount) {
    const longest = Math.max(cFrom, cTo) + " Artikel";
    countW = Math.ceil(UI.measure(UI.fmt(Math.max(cFrom, cTo)) + " Artikel", 18, UI.F.bold)) + 32;
    pill = UI.el({ left: (W - pad - countW) + "px", top: "28px", width: countW + "px", height: "32px", borderRadius: "16px", background: T.raised, border: `1px solid ${T.line}`, boxSizing: "border-box" }, head);
    countEl = UI.text(pill, longest, { left: "0px", top: "0px", width: (countW - 2) + "px", height: "30px", lineHeight: "30px", textAlign: "center", fontSize: "18px", color: T.ink, fontVariantNumeric: "tabular-nums" });
  }
  const titleTxt = String(has(S.title) ? S.title : "Warenkorb").toUpperCase();
  const titleW = inner - 56 - (countW ? countW + 16 : 0);
  const titleSize = UI.fitSize(titleTxt, titleW, 20, 14, UI.F.bold, 0.14);
  const title = UI.label(head, titleTxt, pad + 56, 44 - titleSize * 0.58, { size: titleSize, color: T.ink2, w: titleW });
  Object.assign(title.style, { overflow: "hidden", textOverflow: "ellipsis" });
  const divider = UI.hairline(card, 0, 88, W, { color: T.line2 });

  /* the added item */
  let row = null, rowTile = null;
  let y = 112;
  if (add) {
    row = UI.el({ left: pad + "px", top: y + "px", width: inner + "px", height: rowH + "px", borderRadius: T.r.md + "px", background: T.raised, border: `1px solid ${T.line2}`, boxSizing: "border-box" }, card);
    rowTile = UI.el({ left: "16px", top: "15px", width: "56px", height: "56px", borderRadius: "8px", background: T.accent }, row);
    UI.icon(rowTile, "plus", 14, 14, 28, "#111", 2.4);
    const priceTxt = "+ " + UI.money(addPrice);
    const priceW = UI.measure(priceTxt, 26, UI.F.bold);
    UI.text(row, priceTxt, { left: (inner - 20 - priceW - 2) + "px", width: (priceW + 2) + "px", top: "28px", fontSize: "26px", color: T.ink, fontVariantNumeric: "tabular-nums" });
    const lab0 = UI.text(row, "HINZUGEFÜGT", { left: "88px", top: "17px", fontSize: "15px", letterSpacing: "0.14em", color: T.ink3 });
    const nameW = inner - 88 - 20 - priceW - 20;
    const nameSize = UI.fitSize(add.name, nameW, 26, 20, UI.F.bold);
    if (UI.measure(add.name, nameSize, UI.F.bold) <= nameW) {
      UI.text(row, add.name, { left: "88px", top: (40 + (26 - nameSize) * 0.6) + "px", fontSize: nameSize + "px", color: T.ink });
    } else {                                     // a long name wraps to two lines (clipped after that)
      lab0.style.top = "12px";
      UI.text(row, wrap2(add.name, 18, UI.F.bold, nameW), { left: "88px", top: "33px", width: nameW + "px", height: "44px", whiteSpace: "pre",
        fontSize: "18px", lineHeight: "22px", color: T.ink });
    }
    y += rowH + 32;
  }

  /* the total (a group: the arriving row pushes it down, the card grows with it) */
  const push = add ? rowH + 32 : 0;
  const tb = UI.el({ left: "0px", top: y + "px", width: W + "px", height: (H - y) + "px" }, card);
  y = 0;
  const sumLab = UI.label(tb, "Summe", pad, y, { size: 18, color: T.ink3 });
  y += 28;
  const widest = UI.money(Math.max(from, to));
  const size = UI.fitSize(widest, inner, 88, 44, UI.F.bold);
  const total = UI.text(tb, UI.money(from), { left: pad + "px", top: y + "px", fontSize: size + "px", lineHeight: (size * 1.05) + "px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
  y += Math.round(size * 1.05) + 16;
  const track = UI.el({ left: pad + "px", top: y + "px", width: inner + "px", height: "8px", borderRadius: "4px", background: T.line2, overflow: "hidden" }, tb);
  const prevW = inner * Math.min(1, from / scale), addW = Math.max(0, inner * Math.min(1, to / scale) - prevW);
  const prevSeg = UI.el({ left: "0px", top: "0px", width: prevW + "px", height: "8px", background: "rgba(255,255,255,.42)", transformOrigin: "0 50%" }, track);
  const addSeg = UI.el({ left: prevW + "px", top: "0px", width: addW + "px", height: "8px", background: T.accent, transformOrigin: "0 50%" }, track);
  y += 8 + 14;
  const foot = UI.el({ left: pad + "px", top: y + "px", width: inner + "px", height: "22px" }, tb);
  if (from > 0) UI.text(foot, "vorher " + UI.money(from), { left: "0px", top: "0px", fontSize: "16px", color: T.ink3, fontFamily: UI.F.regular, fontVariantNumeric: "tabular-nums" });
  if (max) UI.text(foot, "Limit " + UI.money(max), { left: "0px", width: inner + "px", textAlign: "right", top: "0px", fontSize: "16px", color: T.ink3, fontFamily: UI.F.regular, fontVariantNumeric: "tabular-nums" });

  /* choreography: card and header settle, the item slides in, the total rolls on the beat */
  const beat = UI.beats(1, t.imp, t.exitAt - 0.9)[0];
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  UI.enter(tl, tile, t.inAt + 0.08, "scale", { d: 0.5, from: 0.9 });
  UI.enter(tl, title, t.inAt + 0.12, "mask", { d: 0.5 });
  if (pill) UI.enter(tl, pill, t.inAt + 0.18, "rise", { d: 0.45, dy: 8 });
  tl.fromTo(divider, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.14);
  UI.stagger(tl, [sumLab, total, track, foot], [t.inAt + 0.18, t.inAt + 0.22, t.inAt + 0.26, t.inAt + 0.3], "rise", { d: 0.5, dy: 10 });
  tl.set([prevSeg, addSeg, divider], { scaleX: 0 }, 0);
  tl.fromTo(prevSeg, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt + 0.3);
  const rowAt = Math.max(t.inAt + 0.2, beat - 0.5);
  if (row) {
    card.style.height = (H - push) + "px";
    tl.set(tb, { y: -push }, 0);
    tl.to(card, { height: H, duration: 0.6, ease: "expo.out" }, rowAt);
    tl.to(tb, { y: 0, duration: 0.6, ease: "expo.out" }, rowAt);
    UI.enter(tl, row, rowAt + 0.06, "slide", { d: 0.6, dx: P.side === "left" ? -48 : 48 });
    UI.enter(tl, rowTile, rowAt + 0.1, "scale", { d: 0.5, from: 0.8 });
  }
  const rollAt = Math.max(rowAt + 0.25, beat - 0.05), rollD = Math.min(0.9, Math.max(0.4, t.exitAt - rollAt - 0.3));
  UI.roll(tl, total, from, to, rollAt, rollD, { dec: 2, grouped: true, suf: " €" });
  tl.fromTo(addSeg, { scaleX: 0 }, { scaleX: 1, duration: rollD, ease: "expo.out", immediateRender: false }, rollAt);
  if (countEl) UI.roll(tl, countEl, cFrom, cTo, rollAt, Math.min(0.4, rollD), { dec: 0, grouped: true, suf: " Artikel", ease: "power2.out" });
  UI.drift(tl, G, rollAt + 0.3, t.exitAt);
  UI.leave(tl, card);
};
