/* sc_grid_sheet: items laid out on grid paper, full screen. Spec + 0..6 images:
   {items: [{label, value?}], title?, eyebrow?, note?, beats?}
   A light grid sheet (fine 32 px grid, a stronger line every 160 px) as the ground; the title
   sets top left; each item is a picture (white packshot backgrounds blend into the paper) with
   its label under it and the value on an accent highlighter stroke.  Items land one by one (on
   the beats).  Without pictures the items are set as large type columns.  note: a footnote. */
SKINS.sc_grid_sheet = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const imgs = P.images || [];
  let items = (Array.isArray(S.items) ? S.items : []).map((o) => (o && typeof o === "object" ? o : { label: String(o == null ? "" : o) }));
  while (items.length < imgs.length) items.push({ label: "" });
  items = items.slice(0, 6);
  const n = items.length;
  const root = UI.full().g;
  const g = UI.ground(tl, root, { exit: t.ex, light: true });
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.9,
    backgroundImage: `linear-gradient(${L.line} 1px, transparent 1px), linear-gradient(90deg, ${L.line} 1px, transparent 1px)`, backgroundSize: "32px 32px" }, g);
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.55,
    backgroundImage: `linear-gradient(${L.ink3} 1px, transparent 1px), linear-gradient(90deg, ${L.ink3} 1px, transparent 1px)`, backgroundSize: "160px 160px" }, g);
  const X = 160, head = [];
  let y = 120;
  if (has(S.eyebrow)) { head.push(UI.label(root, String(S.eyebrow), X, y, { size: 22, color: L.ink2 })); y += 40; }
  if (has(S.title)) {
    const tt = String(S.title).trim(), ts = UI.fitSize(tt, 1600, 60, 34, UI.F.bold);
    head.push(UI.text(root, ell(tt, ts, UI.F.bold, 1600), { left: X + "px", top: y + "px", fontSize: ts + "px", color: L.ink, letterSpacing: "-0.015em" }));
    y += Math.round(ts * 1.2);
  }
  const top = head.length ? y + 64 : 200, bottom = has(S.note) ? 900 : 960;
  /* pictures: one row; type only: up to 3 per row, so the type can stay large */
  const anyImg = imgs.length > 0, perRow = anyImg || n <= 3 ? Math.max(1, n) : Math.ceil(n / 2), nRows = Math.ceil(Math.max(1, n) / perRow);
  const colW = (1920 - X * 2) / perRow, cellH = (bottom - top) / nRows;
  /* one label size and one value size for all items (a row reads as one set); long ones ellipsize */
  const itemW = Math.min(colW - 48, 440);
  const LS = Math.max(24, Math.min(...items.map((it) => UI.fitSize(String(it.label || "").trim(), itemW, anyImg ? 32 : 44, 24, UI.F.bold))));
  const vMin = n > 4 ? 22 : 28, VS = Math.max(vMin, Math.min(...items.filter((it) => has(it.value)).map((it) => UI.fitSize(String(it.value).trim(), itemW - 24, anyImg ? 40 : 64, vMin, UI.F.bold)), 64));
  const blockH = Math.round(LS * 1.3) + 10 + Math.round(VS * 1.3);
  const els = items.map((it, i) => {
    const cx = X + colW * (i % perRow) + colW / 2, w = itemW, cy = top + cellH * Math.floor(i / perRow);
    const box = UI.el({ left: (cx - w / 2) + "px", top: cy + "px", width: w + "px", height: cellH + "px", mixBlendMode: "multiply" }, root);
    let picH = 0;
    if (anyImg) {
      picH = bottom - top - 150;
      if (imgs[i]) {
        const im = UI.el({ left: "0px", top: "0px", width: w + "px", height: picH + "px" }, box, "img");
        im.style.objectFit = "contain"; im.style.objectPosition = "50% 100%"; im.src = imgs[i];
      }
    }
    const lt = String(it.label || "").trim(), ls = LS;
    const ly = anyImg ? picH + 24 : Math.round((cellH - blockH) / 2);
    const lab = UI.text(box, ell(lt, ls, UI.F.bold, w), { left: "0px", top: ly + "px", width: w + "px", textAlign: "center", fontSize: ls + "px", color: L.ink });
    let val = null;
    if (has(it.value)) {
      const vt = String(it.value).trim(), vs = VS, vw = Math.min(w, UI.measure(vt, vs, UI.F.bold) + 24);
      val = UI.el({ left: ((w - vw) / 2) + "px", top: (ly + Math.round(ls * 1.3) + 10) + "px", width: vw + "px", height: Math.round(vs * 1.3) + "px" }, box);
      const stroke = UI.el({ left: "0px", top: Math.round(vs * 0.22) + "px", width: vw + "px", height: Math.round(vs * 0.95) + "px", background: T.accent, borderRadius: "4px", transformOrigin: "0 50%" }, val);
      UI.text(val, ell(vt, vs, UI.F.bold, w - 24), { left: "0px", top: "0px", width: vw + "px", textAlign: "center", fontSize: vs + "px", lineHeight: Math.round(vs * 1.3) + "px",
        color: L.ink, fontVariantNumeric: "tabular-nums" });
      val._stroke = stroke;
    }
    return { box, val };
  });
  let note = null;
  if (has(S.note)) {
    const nt = String(S.note).trim(), ns = UI.fitSize(nt, 1600, 22, 15, UI.F.regular);
    note = UI.text(root, ell(nt, ns, UI.F.regular, 1600), { left: X + "px", top: "960px", fontSize: ns + "px", fontFamily: UI.F.regular, color: L.ink2 });
  }
  /* choreography */
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.1 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  const auto = !(S.beats || []).length;
  const at = auto ? els.map((_, i) => Math.max(t.inAt + 0.3, t.imp - 0.2) + i * 0.16) : UI.beats(n, t.inAt + 0.3, t.exitAt - 0.6);
  els.forEach((e, i) => {
    UI.enter(tl, e.box, at[i], "rise", { d: 0.6, dy: 20 });
    if (e.val) { tl.set(e.val._stroke, { scaleX: 0 }, 0); tl.to(e.val._stroke, { scaleX: 1, duration: 0.45, ease: "power2.inOut" }, at[i] + 0.35); }
    UI.leave(tl, e.box);
  });
  if (note) { UI.enter(tl, note, t.inAt + 0.5, "rise", { d: 0.5, dy: 8 }); UI.leave(tl, note); }
  head.forEach((h) => UI.leave(tl, h));
};
