/* sc_case_file: a case-file sheet whose lines type themselves, key lines marked. Spec:
   {title, lines: [".."], tab?, highlight?: [line index], beats?}
   A paper sheet with a file tab (tab: short label, e.g. "Akte 07"), the title set bold over a
   rule, then up to 7 ruled lines that type in one after the other (on the beats when given) with
   a caret.  Lines listed in `highlight` (0-based) get an accent highlighter stroke after they are
   typed.  Long lines shrink, then ellipsize; no line wraps. */
SKINS.sc_case_file = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const ellT = (s, size, w) => { let x = String(s); if (UI.measure(x, size, UI.F.bold, 0.14) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, UI.F.bold, 0.14) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const lines = (Array.isArray(S.lines) ? S.lines : []).map((s) => String(s == null ? "" : s).trim()).filter(Boolean).slice(0, 7);
  const marks = new Set((Array.isArray(S.highlight) ? S.highlight : []).map(Number).filter((i) => isFinite(i)));
  const W = 580, pad = 36, inner = W - pad * 2, tabH = has(S.tab) ? 40 : 0;
  /* title: one line as large as fits (>= 30), else two balanced lines, the second ellipsized */
  const tText = String(S.title || "").trim();
  let ts = UI.fitSize(tText, inner, 38, 24, UI.F.bold), tLines = [tText];
  if (ts < 30 && tText.split(/\s+/).length > 1) {
    const ws = tText.split(/\s+/); let k = ws.length - 1;
    while (k > 1 && UI.measure(ws.slice(0, k).join(" "), 30, UI.F.bold) > inner) k--;
    ts = 30; tLines = [ws.slice(0, k).join(" "), ell(ws.slice(k).join(" "), 30, UI.F.bold, inner)];
  }
  tLines = tLines.map((l) => ell(l, ts, UI.F.bold, inner));
  const ls = Math.min(26, ...lines.map((l) => UI.fitSize(l, inner - 8, 26, 20, UI.F.regular)), 26);
  const rowH = Math.round(ls * 2.05), headH = 34 + Math.round(ts * 1.2) * tLines.length + 22;
  const sheetH = headH + Math.max(1, lines.length) * rowH + 28;
  const H = tabH + sheetH;
  const R = UI.room(W, H), G = R.g;

  const wrapEl = UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", filter: "drop-shadow(0 20px 36px rgba(0,0,0,.45)) drop-shadow(0 2px 5px rgba(0,0,0,.25))" }, G);
  let tab = null;
  if (tabH) {
    const tt = String(S.tab).trim().toUpperCase(), tsz = 17, tw = Math.min(W * 0.6, Math.ceil(UI.measure(tt, tsz, UI.F.bold, 0.14)) + 44);
    tab = UI.el({ left: "28px", top: "0px", width: tw + "px", height: (tabH + 12) + "px", background: L.bg, borderRadius: "10px 10px 0 0" }, wrapEl);
    UI.text(tab, ellT(tt, tsz, tw - 44), { left: "22px", top: "10px", fontSize: tsz + "px", letterSpacing: "0.14em", color: L.ink2 });
  }
  const sheet = UI.el({ left: "0px", top: tabH + "px", width: W + "px", height: sheetH + "px", background: L.bg, borderRadius: "4px 12px 12px 12px" }, wrapEl);
  const title = UI.text(sheet, tLines.join("\n"), { left: pad + "px", top: "30px", fontSize: ts + "px", lineHeight: Math.round(ts * 1.2) + "px", color: L.ink, letterSpacing: "-0.01em", whiteSpace: "pre" });
  const rule = UI.hairline(sheet, pad, headH - 8, inner, { color: L.ink, h: 2 });
  const rows = lines.map((l, i) => {
    const y = headH + i * rowH;
    const ln = UI.hairline(sheet, pad, y + rowH - 1, inner, { color: L.line });
    const s = ell(l, ls, UI.F.regular, inner - 8);
    const w = UI.measure(s, ls, UI.F.regular);
    const hl = marks.has(i) ? UI.el({ left: (pad - 6) + "px", top: (y + rowH * 0.22) + "px", width: (w + 12) + "px", height: Math.round(rowH * 0.6) + "px",
      background: T.accent, opacity: 0.8, mixBlendMode: "multiply", borderRadius: "3px", transformOrigin: "0 50%" }, sheet) : null;
    const el = UI.text(sheet, "", { left: pad + "px", top: (y + (rowH - ls * 1.3) / 2) + "px", fontSize: ls + "px", lineHeight: Math.round(ls * 1.3) + "px",
      fontFamily: UI.F.regular, color: L.ink });
    return { ln, s, w, y, el, hl };
  });

  /* choreography: sheet in, title, then each line typed (on its beat) */
  tl.set(wrapEl, { opacity: 0, y: 30, rotation: P.side === "left" ? 2.5 : -2.5 }, 0);
  tl.to(wrapEl, { opacity: 1, duration: 0.25, ease: "power2.out" }, t.inAt);
  tl.to(wrapEl, { y: 0, rotation: P.side === "left" ? 0.8 : -0.8, duration: 0.7, ease: "expo.out" }, t.inAt);
  UI.enter(tl, title, t.inAt + 0.2, "mask", { d: 0.55 });
  tl.set(rule, { scaleX: 0 }, 0); tl.to(rule, { scaleX: 1, duration: 0.6, ease: "expo.out" }, t.inAt + 0.25);
  rows.forEach((r, i) => { tl.set(r.ln, { scaleX: 0 }, 0); tl.to(r.ln, { scaleX: 1, duration: 0.5, ease: "expo.out" }, t.inAt + 0.3 + i * 0.05); });
  const n = rows.length;
  const auto = !(S.beats || []).length;
  const at = UI.beats(n, Math.max(t.imp, t.inAt + 0.5), t.exitAt - 1.5);
  const cps = 26;                                     // typing speed, characters per second
  rows.forEach((r, i) => {
    let d = Math.min(1.6, Math.max(0.3, r.s.length / cps));
    const next = i + 1 < n ? at[i + 1] : t.exitAt - 0.4;
    if (auto && i > 0) at[i] = Math.max(at[i], at[i - 1] + 0.1);
    d = Math.max(0.25, Math.min(d, next - at[i] - 0.1));
    UI.typeText(tl, r.el, r.s, at[i], at[i] + d);
    const c = UI.caret(tl, sheet, pad + Math.min(r.w, inner) + 4, r.y + (rowH - ls * 1.2) / 2, Math.round(ls * 1.2), L.ink, at[i] + d, Math.min(next, at[i] + d + 0.6));
    tl.set(c, { opacity: 0 }, 0);
    if (r.hl) { tl.set(r.hl, { scaleX: 0 }, 0); tl.to(r.hl, { scaleX: 1, duration: 0.45, ease: "power2.inOut" }, at[i] + d + 0.08); }
  });
  UI.leave(tl, wrapEl, { dy: -12 });
};
