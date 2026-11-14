/* sc_spec_card: a product data sheet. Spec:
   {title, eyebrow?, chip?, rows: [[label, value], ...], beats?}
   Eyebrow + chip on top, the product name set large with a short accent rule, then a spec table.
   Rows with an empty value collapse.  Rows build on their beats (beats[i]; without beats a short
   stagger from the impact); numeric values ("187 Schuss", "1.183 g") count up as they land. */
SKINS.sc_spec_card = (P, K, tl) => {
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
  const rows = (S.rows || []).map((r) => (Array.isArray(r) ? r : r && typeof r === "object" ? [r.label, r.value] : [])).filter((r) => has(r[0]) && has(r[1]))
    .map((r) => [String(r[0]), r[1]]);
  const W = 560, pad = 32, inner = W - pad * 2;
  const n = rows.length;
  const rowH = n <= 5 ? 56 : n <= 7 ? 52 : Math.max(40, Math.floor(416 / n));
  const fsL = rowH >= 52 ? 20 : 18, fsV = rowH >= 52 ? 24 : 20;

  /* title: one line as large as fits, else two lines */
  const title = String(S.title || "");
  let tSize = UI.fitSize(title, inner, 52, 34, UI.F.bold), tLines = 1;
  if (UI.measure(title, tSize, UI.F.bold) > inner) { tSize = 34; tLines = 2; }
  const topRow = has(S.eyebrow) || has(S.chip) ? 48 : 0;
  const titleY = 28 + topRow, titleH = Math.round(tSize * 1.12) * tLines;
  const ruleY = titleY + titleH + 14, tableY = ruleY + 3 + 24;
  const H = tableY + n * rowH + (n ? 16 : 0) + 12;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);

  let chip = null, chipW = 0;
  if (has(S.chip)) { chip = UI.chip(card, S.chip, 0, 24, { size: 16 }); chipW = chip._w; chip.style.left = (W - pad - chipW) + "px"; }
  let eb = null;
  if (has(S.eyebrow)) {
    const ebTxt = String(S.eyebrow).toUpperCase(), ebSize = UI.fitSize(ebTxt, inner - chipW - 16, 18, 13, UI.F.bold, 0.14);
    eb = UI.label(card, ebTxt, pad, 30 + (18 - ebSize) * 0.5, { size: ebSize, color: T.ink3, w: inner - chipW - 16 });
    Object.assign(eb.style, { overflow: "hidden", textOverflow: "ellipsis" });
  }
  const tEl = UI.text(card, tLines > 1 ? wrap2(title, tSize, UI.F.bold, inner) : title, { left: pad + "px", top: titleY + "px", fontSize: tSize + "px", lineHeight: Math.round(tSize * 1.12) + "px", letterSpacing: "-0.01em",
    width: inner + "px", whiteSpace: tLines > 1 ? "pre" : "nowrap", height: titleH + "px" });
  const rule = UI.el({ left: pad + "px", top: ruleY + "px", width: "56px", height: "3px", borderRadius: "2px", background: T.accent, transformOrigin: "0 50%" }, card);
  const ruleLong = UI.hairline(card, pad + 64, ruleY + 1, inner - 64, { color: T.line2 });

  const rowEls = rows.map((r, i) => {
    const g = UI.el({ left: "0px", top: (tableY + i * rowH) + "px", width: W + "px", height: rowH + "px" }, card);
    const v = typeof r[1] === "number" ? { num: r[1], dec: Number.isInteger(r[1]) ? 0 : (String(r[1]).split(".")[1] || "").length, pre: "", suf: "", grouped: Math.abs(r[1]) >= 1000 } : K.parseNumber(String(r[1]));
    const vTxt = typeof r[1] === "number" ? UI.fmt(v.num, v.dec, v.grouped) : String(r[1]);
    const vSize = UI.fitSize(vTxt, inner * 0.62, fsV, 14, UI.F.bold);
    const vW = UI.measure(vTxt, vSize, UI.F.bold);
    const value = UI.text(g, vTxt, { left: (W - pad - vW - 2) + "px", width: (vW + 2) + "px", textAlign: "right", top: (rowH / 2 - vSize * 0.62) + "px", fontSize: vSize + "px",
      color: T.ink, fontVariantNumeric: "tabular-nums" });
    const lW = inner - vW - 24;
    const lSize = UI.fitSize(r[0], lW, fsL, 13, UI.F.regular);
    const label = UI.text(g, r[0], { left: pad + "px", top: (rowH / 2 - lSize * 0.62) + "px", fontSize: lSize + "px", fontFamily: UI.F.regular, color: T.ink2,
      width: lW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    const line = i < n - 1 ? UI.hairline(g, pad, rowH - 1, inner, { color: T.line2 }) : null;
    return { g, value, label, line, v };
  });

  /* choreography: card, eyebrow wipe, name rises out of its mask, the rule draws, rows on beats */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (eb) UI.enter(tl, eb, t.inAt + 0.1, "mask", { d: 0.5 });
  if (chip) UI.enter(tl, chip, t.inAt + 0.16, "scale", { d: 0.45, from: 0.9 });
  UI.enter(tl, tEl, Math.max(t.inAt + 0.08, t.imp - 0.5), "maskUp", { d: 0.6 });
  tl.set([rule, ruleLong], { scaleX: 0 }, 0);
  tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, t.imp - 0.15);
  tl.fromTo(ruleLong, { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.imp - 0.08);
  const hasBeats = (S.beats || []).length > 0;
  const first = Math.max(t.inAt + 0.3, t.imp - 0.1);
  const starts = UI.beats(n, first, hasBeats ? t.exitAt - 0.7 : Math.min(t.exitAt - 0.7, first + 0.1 * (n - 1)));
  /* the table skeleton (labels, hairlines) builds with the card; each value lands on its beat */
  const skel = t.inAt + 0.25, sStep = Math.min(0.06, 0.4 / Math.max(1, n));
  rowEls.forEach((r, i) => {
    const at = Math.max(starts[i], skel + i * sStep + 0.1);
    UI.enter(tl, r.label, skel + i * sStep, "rise", { d: 0.45, dy: 8 });
    tl.set(r.label, { color: T.ink3 }, 0);
    tl.to(r.label, { color: T.ink2, duration: 0.3, ease: "power2.out" }, at);
    UI.enter(tl, r.value, at, "rise", { d: 0.45, dy: 8 });
    if (r.v && r.v.num > 0) UI.roll(tl, r.value, 0, r.v.num, at, 0.7, { dec: r.v.dec, grouped: r.v.grouped, pre: r.v.pre, suf: r.v.suf ? " " + r.v.suf : "" });
    if (r.line) { tl.set(r.line, { scaleX: 0 }, 0); tl.fromTo(r.line, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, skel + i * sStep + 0.04); }
  });
  UI.drift(tl, G, (n ? starts[n - 1] : t.imp) + 0.5, t.exitAt);
  UI.leave(tl, card);
};
