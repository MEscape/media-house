/* sc_receipt: an itemised ticket that prints line by line and ends in the total. Spec:
   {title?, items: [{name, price, qty?}], total?: {label?, value?}, note?, beats?}
   A generic paper slip (never a real shop's receipt: no logo, no address, no tax data) feeds out
   of a dark slot; each item line prints on its beat (qty x name, price), then the total (sum of
   qty x price unless `total.value` is given) is set large.  Prices in euro, German format. */
SKINS.sc_receipt = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const its = (S.items || []).filter((b) => b && has(b.name) && has(b.price) && UI.parse(b.price)).slice(0, 10)
    .map((b) => ({ name: String(b.name), p: UI.parse(b.price).num, q: Math.max(1, Math.round(Number(b.qty) || 1)) }));
  if (!its.length) return;
  const n = its.length, tot = S.total || {};
  const sum = has(tot.value) && UI.parse(tot.value) ? UI.parse(tot.value).num : Math.round(its.reduce((a, b) => a + b.p * b.q, 0) * 100) / 100;
  const W = 500, pw = 452, px = (W - pw) / 2, ip = 30, iw = pw - ip * 2;
  const rowH = n <= 6 ? 44 : 36, fs = n <= 6 ? 20 : 18;
  const titleH = has(S.title) ? 52 : 0, totH = 72, noteH = has(S.note) ? 34 : 0, zz = 12;
  const head = 26 + titleH + 18, body = n * rowH, Hp = head + body + 20 + totH + noteH + 18 + zz;
  const H = 20 + Hp + 24;
  const R = UI.room(W, H), G = R.g;
  const root = UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px" }, G);

  /* paper inside a feed window under the slot */
  const win = UI.el({ left: px + "px", top: "16px", width: pw + "px", height: (Hp + 20) + "px", overflow: "hidden" }, root);
  const paper = UI.el({ left: "0px", top: "0px", width: pw + "px", height: Hp + "px", background: L.card,
    clipPath: (() => {                               // straight top, torn (zig-zag) bottom edge
      const k = Math.round(pw / 18), pts = ["0 0", `${pw}px 0`];
      for (let i = k; i >= 0; i--) pts.push(`${(pw * i / k).toFixed(1)}px ${i % 2 ? Hp - zz : Hp}px`);
      return `polygon(${pts.join(", ")})`;
    })() }, win);
  win.style.filter = "drop-shadow(0 14px 22px rgba(0,0,0,.38))";
  let y = 26;
  const lines = [];
  if (titleH) {
    const tt = String(S.title).toUpperCase(), ts = UI.fitSize(tt, iw, 22, 14, UI.F.bold, 0.14);
    UI.label(paper, tt, ip, y + 2, { size: ts, color: L.ink, w: iw, align: "center" });
    y += titleH;
  }
  const dash = (yy) => UI.el({ left: ip + "px", top: yy + "px", width: iw + "px", height: "0px", borderTop: `2px dashed ${L.line}` }, paper);
  dash(y); y += 18;
  const rows = its.map((b) => {
    const g = UI.el({ left: ip + "px", top: y + "px", width: iw + "px", height: rowH + "px" }, paper);
    const pTxt = UI.money(b.p * b.q), pW = UI.measure(pTxt, fs, UI.F.bold) + 4;
    UI.text(g, pTxt, { left: (iw - pW) + "px", width: pW + "px", textAlign: "right", top: ((rowH - fs * 1.15) / 2) + "px", fontSize: fs + "px", color: L.ink,
      fontVariantNumeric: "tabular-nums" });
    let x = 0;
    if (b.q > 1) {
      const qTxt = b.q + " ×", qW = UI.measure(qTxt, fs, UI.F.regular);
      UI.text(g, qTxt, { left: "0px", top: ((rowH - fs * 1.15) / 2) + "px", fontSize: fs + "px", fontFamily: UI.F.regular, color: L.ink2, fontVariantNumeric: "tabular-nums" });
      x = qW + 10;
    }
    const nw = iw - pW - x - 16, ns = fs;   // one size for every line; long names end in an ellipsis
    UI.text(g, b.name, { left: x + "px", top: ((rowH - ns * 1.15) / 2) + "px", width: nw + "px", fontSize: ns + "px", fontFamily: UI.F.regular, color: L.ink,
      overflow: "hidden", textOverflow: "ellipsis" });
    y += rowH;
    return g;
  });
  y += 10; dash(y); y += 10;
  const totG = UI.el({ left: ip + "px", top: y + "px", width: iw + "px", height: totH + "px" }, paper);
  const tv = UI.money(sum), tvs = UI.fitSize(tv, iw * 0.62, 38, 22, UI.F.bold), tvW = UI.measure(tv, tvs, UI.F.bold) * 1.08 + 4;   // tabular figures run wider than the canvas measure
  const tl2 = has(tot.label) ? String(tot.label) : "Summe";
  UI.label(totG, tl2, 0, (totH - 22) / 2, { size: UI.fitSize(tl2.toUpperCase(), iw - tvW - 16, 20, 13, UI.F.bold, 0.14), color: L.ink, w: iw - tvW - 16 });
  const tvEl = UI.text(totG, tv, { left: (iw - tvW) + "px", width: tvW + "px", textAlign: "right", top: ((totH - tvs * 1.15) / 2) + "px", fontSize: tvs + "px", color: L.ink,
    fontVariantNumeric: "tabular-nums" });
  const mark = UI.el({ left: (iw - tvW - 10) + "px", top: (totH / 2 + tvs * 0.5) + "px", width: (tvW + 10) + "px", height: "6px", borderRadius: "3px",
    background: T.accent, transformOrigin: "100% 50%" }, totG);
  y += totH;
  let noteEl = null;
  if (noteH) {
    const ns = UI.fitSize(String(S.note), iw, 16, 12, UI.F.regular);
    noteEl = UI.text(paper, S.note, { left: ip + "px", top: y + "px", width: iw + "px", textAlign: "center", fontSize: ns + "px", fontFamily: UI.F.regular, color: L.ink3,
      overflow: "hidden", textOverflow: "ellipsis" });
  }
  /* the slot (drawn over the paper's top edge) */
  const slot = UI.panel(root, 0, 0, W, 32, { r: 16, bg: T.surfaceSolid });
  UI.el({ left: (px - 4) + "px", top: "14px", width: (pw + 8) + "px", height: "4px", borderRadius: "2px", background: "#000" }, slot);

  /* choreography: the slot arrives, the paper feeds out line by line */
  UI.enter(tl, slot, t.inAt, "rise", { d: 0.5, dy: 12 });
  const feed = (vis, at, d) => tl.to(paper, { y: vis - Hp, duration: d || 0.35, ease: "power2.out" }, at);
  tl.set(paper, { y: -Hp }, 0);
  feed(head, t.inAt + 0.25, 0.45);
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.6, hasBeats ? 0 : t.imp - 0.1);
  const starts = UI.beats(n + 1, first, hasBeats ? t.exitAt - 0.8 : Math.min(t.exitAt - 0.8, first + 0.28 * n));
  rows.forEach((r, i) => {
    feed(head + (i + 1) * rowH, starts[i], 0.3);
    tl.fromTo(r, { opacity: 0 }, { opacity: 1, duration: 0.18, ease: "power1.out", immediateRender: false }, starts[i] + 0.04);
    tl.set(r, { opacity: 0 }, 0);
  });
  feed(Hp, starts[n], 0.5);
  UI.roll(tl, tvEl, 0, sum, starts[n] + 0.05, 0.7, { dec: 2, grouped: true, suf: " €" });
  tl.set(mark, { scaleX: 0 }, 0);
  tl.fromTo(mark, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, starts[n] + 0.6);
  if (noteEl) { tl.set(noteEl, { opacity: 0 }, 0); tl.to(noteEl, { opacity: 1, duration: 0.3 }, starts[n] + 0.3); }
  UI.leave(tl, root);
};
